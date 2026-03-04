"""
Wound Segmentation - Model Enhancement (No Retraining)
======================================================
Boosts accuracy of the existing trained model using:
  1. Optimal threshold search (finds best threshold on validation set)
  2. Morphological post-processing (fills holes, removes noise)
  3. Test-Time Augmentation (TTA) - averages flipped predictions
  4. Combined pipeline: TTA + optimal threshold + post-processing

Compares all strategies against the baseline.
"""

import os
import cv2
import numpy as np
import torch
import segmentation_models_pytorch as smp
import random
import json
import time

# ============================================================
# CONFIG (matches training)
# ============================================================
BASE_PATH = r'c:\Users\gowth\Desktop\wound-healing-system\uploads\dataset'
IMG_DIR = os.path.join(BASE_PATH, 'wound_main')
MASK_DIR = os.path.join(BASE_PATH, 'wound_mask')
MODEL_PATH = r'c:\Users\gowth\Desktop\wound-healing-system\backend\app\models\wound_segmentation_model.pth'
OUTPUT_DIR = r'c:\Users\gowth\Desktop\wound-healing-system\backend\enhanced_results_v2'

IMG_SIZE = 256
MASK_THRESHOLD = 127
ENCODER_NAME = 'resnet34'
SEED = 42
DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'

MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


# ============================================================
# HELPERS
# ============================================================
def preprocess(image_bgr):
    """Preprocess image for model input."""
    img = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    img = cv2.resize(img, (IMG_SIZE, IMG_SIZE))
    img = img.astype(np.float32) / 255.0
    img = (img - MEAN) / STD
    return torch.from_numpy(img.transpose(2, 0, 1)).unsqueeze(0).float()


def get_raw_prediction(model, tensor, device):
    """Get raw sigmoid probability map."""
    with torch.no_grad():
        output = model(tensor.to(device))
        return torch.sigmoid(output).squeeze().cpu().numpy()


def compute_metrics(pred, gt):
    """Compute Dice, IoU, accuracy."""
    pred = pred.astype(np.float32)
    gt = gt.astype(np.float32)
    intersection = (pred * gt).sum()
    dice = (2 * intersection + 1e-7) / (pred.sum() + gt.sum() + 1e-7)
    union = pred.sum() + gt.sum() - intersection
    iou = (intersection + 1e-7) / (union + 1e-7)
    acc = (pred == gt).sum() / gt.size
    return float(dice), float(iou), float(acc)


# ============================================================
# ENHANCEMENT 1: MORPHOLOGICAL POST-PROCESSING
# ============================================================
def postprocess_mask(binary_mask):
    """Clean up prediction with morphological operations."""
    mask = binary_mask.astype(np.uint8)

    # Close small holes inside wound region
    kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel_close, iterations=2)

    # Open to remove small noise blobs
    kernel_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel_open, iterations=1)

    # Remove small connected components (keep only largest)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if num_labels > 1:
        # Find largest component (skip background label 0)
        largest_label = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        mask = (labels == largest_label).astype(np.uint8)

    return mask


# ============================================================
# ENHANCEMENT 2: TEST-TIME AUGMENTATION (TTA)
# ============================================================
def predict_with_tta(model, image_bgr, device):
    """Average predictions from original + flipped versions."""
    tensor = preprocess(image_bgr)
    
    # Original
    prob = get_raw_prediction(model, tensor, device)
    
    # Horizontal flip
    tensor_h = torch.flip(tensor, [3])
    prob_h = get_raw_prediction(model, tensor_h, device)
    prob_h = np.fliplr(prob_h)
    
    # Vertical flip
    tensor_v = torch.flip(tensor, [2])
    prob_v = get_raw_prediction(model, tensor_v, device)
    prob_v = np.flipud(prob_v)
    
    # Both flips
    tensor_hv = torch.flip(tensor, [2, 3])
    prob_hv = get_raw_prediction(model, tensor_hv, device)
    prob_hv = np.flipud(np.fliplr(prob_hv))

    # Average all 4
    avg_prob = (prob + prob_h + prob_v + prob_hv) / 4.0
    return avg_prob


# ============================================================
# MAIN
# ============================================================
def main():
    print("=" * 60)
    print("  MODEL ENHANCEMENT (No Retraining)")
    print("=" * 60)

    random.seed(SEED)
    np.random.seed(SEED)

    # Load model
    print("  Loading model...")
    model = smp.Unet(encoder_name=ENCODER_NAME, encoder_weights=None,
                     in_channels=3, classes=1, activation=None).to(DEVICE)
    ckpt = torch.load(MODEL_PATH, map_location=DEVICE, weights_only=False)
    model.load_state_dict(ckpt['model_state_dict'])
    model.eval()
    print(f"  Model loaded (epoch {ckpt.get('epoch','?')}, val_dice {ckpt.get('val_dice',0):.4f})")

    # Dataset split (same seed = same split)
    all_images = sorted([f for f in os.listdir(IMG_DIR) if f.endswith('.jpg')])
    all_masks_set = set(os.listdir(MASK_DIR))
    valid_images = [img for img in all_images
                    if img.replace("wound_main", "wound_mask") in all_masks_set]
    random.shuffle(valid_images)
    n = len(valid_images)
    n_train = int(n * 0.8)
    n_val = int(n * 0.1)
    val_imgs = valid_images[n_train:n_train + n_val]
    test_imgs = valid_images[n_train + n_val:]

    print(f"  Validation: {len(val_imgs)}, Test: {len(test_imgs)}")

    # ----------------------------------------------------------
    # STEP 1: Collect raw probabilities on validation set
    # ----------------------------------------------------------
    print(f"\n  Step 1: Computing raw predictions on validation set...")
    val_probs = []
    val_gts = []

    for img_name in val_imgs:
        mask_name = img_name.replace("wound_main", "wound_mask")
        image = cv2.imread(os.path.join(IMG_DIR, img_name))
        mask = cv2.imread(os.path.join(MASK_DIR, mask_name), cv2.IMREAD_GRAYSCALE)
        if image is None or mask is None:
            continue

        mask_resized = cv2.resize(mask, (IMG_SIZE, IMG_SIZE))
        gt = (mask_resized > MASK_THRESHOLD).astype(np.uint8)

        tensor = preprocess(image)
        prob = get_raw_prediction(model, tensor, DEVICE)

        val_probs.append(prob)
        val_gts.append(gt)

    print(f"    Got {len(val_probs)} validation predictions")

    # ----------------------------------------------------------
    # STEP 2: Find optimal threshold
    # ----------------------------------------------------------
    print(f"\n  Step 2: Searching for optimal threshold...")
    best_thresh = 0.5
    best_dice = 0

    for thresh in np.arange(0.20, 0.80, 0.02):
        dices = []
        for prob, gt in zip(val_probs, val_gts):
            pred = (prob > thresh).astype(np.uint8)
            d, _, _ = compute_metrics(pred, gt)
            dices.append(d)
        avg = np.mean(dices)
        if avg > best_dice:
            best_dice = avg
            best_thresh = thresh

    print(f"    Optimal threshold: {best_thresh:.2f} (val Dice: {best_dice:.4f})")

    # ----------------------------------------------------------
    # STEP 3: Find optimal threshold WITH post-processing
    # ----------------------------------------------------------
    print(f"\n  Step 3: Searching threshold + post-processing...")
    best_thresh_pp = 0.5
    best_dice_pp = 0

    for thresh in np.arange(0.20, 0.80, 0.02):
        dices = []
        for prob, gt in zip(val_probs, val_gts):
            pred = (prob > thresh).astype(np.uint8)
            pred = postprocess_mask(pred)
            d, _, _ = compute_metrics(pred, gt)
            dices.append(d)
        avg = np.mean(dices)
        if avg > best_dice_pp:
            best_dice_pp = avg
            best_thresh_pp = thresh

    print(f"    Optimal threshold+PP: {best_thresh_pp:.2f} (val Dice: {best_dice_pp:.4f})")

    # ----------------------------------------------------------
    # STEP 4: TTA on validation to find threshold
    # ----------------------------------------------------------
    print(f"\n  Step 4: TTA predictions on validation set...")
    val_tta_probs = []
    for i, img_name in enumerate(val_imgs):
        image = cv2.imread(os.path.join(IMG_DIR, img_name))
        if image is None:
            val_tta_probs.append(val_probs[i] if i < len(val_probs) else None)
            continue
        tta_prob = predict_with_tta(model, image, DEVICE)
        val_tta_probs.append(tta_prob)
        if (i + 1) % 50 == 0:
            print(f"      {i+1}/{len(val_imgs)}")

    best_thresh_tta = 0.5
    best_dice_tta = 0
    for thresh in np.arange(0.20, 0.80, 0.02):
        dices = []
        for prob, gt in zip(val_tta_probs, val_gts):
            if prob is None:
                continue
            pred = (prob > thresh).astype(np.uint8)
            pred = postprocess_mask(pred)
            d, _, _ = compute_metrics(pred, gt)
            dices.append(d)
        avg = np.mean(dices)
        if avg > best_dice_tta:
            best_dice_tta = avg
            best_thresh_tta = thresh

    print(f"    Optimal TTA+PP threshold: {best_thresh_tta:.2f} (val Dice: {best_dice_tta:.4f})")

    # ----------------------------------------------------------
    # STEP 5: Evaluate ALL strategies on TEST set
    # ----------------------------------------------------------
    print(f"\n{'='*60}")
    print(f"  Step 5: Evaluating on TEST SET ({len(test_imgs)} images)")
    print(f"{'='*60}")

    strategies = {
        'Baseline (0.5)':          {'dice': [], 'iou': [], 'acc': []},
        'Optimal Threshold':       {'dice': [], 'iou': [], 'acc': []},
        'Threshold + PostProc':    {'dice': [], 'iou': [], 'acc': []},
        'TTA + Thresh + PostProc': {'dice': [], 'iou': [], 'acc': []},
    }

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    num_visuals = 15

    for i, img_name in enumerate(test_imgs):
        mask_name = img_name.replace("wound_main", "wound_mask")
        image = cv2.imread(os.path.join(IMG_DIR, img_name))
        mask = cv2.imread(os.path.join(MASK_DIR, mask_name), cv2.IMREAD_GRAYSCALE)
        if image is None or mask is None:
            continue

        mask_resized = cv2.resize(mask, (IMG_SIZE, IMG_SIZE))
        gt = (mask_resized > MASK_THRESHOLD).astype(np.uint8)

        # Raw prediction
        tensor = preprocess(image)
        prob = get_raw_prediction(model, tensor, DEVICE)

        # TTA prediction
        tta_prob = predict_with_tta(model, image, DEVICE)

        # Strategy 1: Baseline
        pred_base = (prob > 0.5).astype(np.uint8)
        d, io, a = compute_metrics(pred_base, gt)
        strategies['Baseline (0.5)']['dice'].append(d)
        strategies['Baseline (0.5)']['iou'].append(io)
        strategies['Baseline (0.5)']['acc'].append(a)

        # Strategy 2: Optimal threshold
        pred_opt = (prob > best_thresh).astype(np.uint8)
        d, io, a = compute_metrics(pred_opt, gt)
        strategies['Optimal Threshold']['dice'].append(d)
        strategies['Optimal Threshold']['iou'].append(io)
        strategies['Optimal Threshold']['acc'].append(a)

        # Strategy 3: Threshold + post-processing
        pred_pp = postprocess_mask((prob > best_thresh_pp).astype(np.uint8))
        d, io, a = compute_metrics(pred_pp, gt)
        strategies['Threshold + PostProc']['dice'].append(d)
        strategies['Threshold + PostProc']['iou'].append(io)
        strategies['Threshold + PostProc']['acc'].append(a)

        # Strategy 4: TTA + threshold + post-processing (BEST)
        pred_full = postprocess_mask((tta_prob > best_thresh_tta).astype(np.uint8))
        d_full, io_full, a_full = compute_metrics(pred_full, gt)
        strategies['TTA + Thresh + PostProc']['dice'].append(d_full)
        strategies['TTA + Thresh + PostProc']['iou'].append(io_full)
        strategies['TTA + Thresh + PostProc']['acc'].append(a_full)

        # Save visual comparisons for first N
        if i < num_visuals:
            h, w = IMG_SIZE, IMG_SIZE
            orig = cv2.resize(image, (w, h))
            gap = np.ones((h, 3, 3), dtype=np.uint8) * 200

            gt_vis = cv2.cvtColor(gt * 255, cv2.COLOR_GRAY2BGR)
            base_vis = cv2.cvtColor(pred_base * 255, cv2.COLOR_GRAY2BGR)
            full_vis = cv2.cvtColor(pred_full * 255, cv2.COLOR_GRAY2BGR)

            # Color overlay on original
            overlay = orig.copy()
            overlay[pred_full == 1] = (overlay[pred_full == 1] * 0.5 + np.array([0, 255, 0]) * 0.5).astype(np.uint8)
            contours, _ = cv2.findContours(pred_full, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(overlay, contours, -1, (0, 255, 0), 2)

            row = np.hstack([orig, gap, gt_vis, gap, base_vis, gap, full_vis, gap, overlay])

            # Labels
            bar = np.zeros((40, row.shape[1], 3), dtype=np.uint8)
            font = cv2.FONT_HERSHEY_SIMPLEX
            labels = ["Original", "Ground Truth", f"Baseline(D:{strategies['Baseline (0.5)']['dice'][-1]:.2f})",
                       f"Enhanced(D:{d_full:.2f})", "Overlay"]
            col_w = w + 3
            for j, lab in enumerate(labels):
                cv2.putText(bar, lab, (j * col_w + 5, 15), font, 0.38, (255, 255, 255), 1)

            improvement = d_full - strategies['Baseline (0.5)']['dice'][-1]
            color = (0, 255, 0) if improvement > 0 else (0, 0, 255)
            cv2.putText(bar, f"Improvement: {improvement:+.3f}", (10, 33), font, 0.35, color, 1)

            final = np.vstack([bar, row])
            cv2.imwrite(os.path.join(OUTPUT_DIR, f"compare_{i+1:03d}_{img_name}"), final)

        if (i + 1) % 50 == 0:
            print(f"    Processed {i+1}/{len(test_imgs)}")

    print(f"    Processed {len(test_imgs)}/{len(test_imgs)}")

    # ----------------------------------------------------------
    # RESULTS COMPARISON
    # ----------------------------------------------------------
    print(f"\n{'='*60}")
    print("  RESULTS COMPARISON")
    print(f"{'='*60}")
    print(f"  {'Strategy':<30} {'Dice':>8} {'IoU':>8} {'Acc':>8}")
    print(f"  {'-'*56}")

    results_summary = {}
    for name, data in strategies.items():
        avg_d = np.mean(data['dice'])
        avg_i = np.mean(data['iou'])
        avg_a = np.mean(data['acc'])
        improvement = avg_d - np.mean(strategies['Baseline (0.5)']['dice'])
        arrow = f" (+{improvement*100:.1f}%)" if improvement > 0 else ""
        print(f"  {name:<30} {avg_d*100:>7.1f}% {avg_i*100:>7.1f}% {avg_a*100:>7.1f}%{arrow}")
        results_summary[name] = {'dice': round(avg_d, 4), 'iou': round(avg_i, 4), 'acc': round(avg_a, 4)}

    # Save config for production use
    best_config = {
        'optimal_threshold': round(float(best_thresh_tta), 2),
        'use_tta': True,
        'use_postprocessing': True,
        'postprocessing': {
            'morph_close_kernel': 7,
            'morph_close_iterations': 2,
            'morph_open_kernel': 5,
            'morph_open_iterations': 1,
            'keep_largest_component': True,
        },
        'results': results_summary,
    }
    config_path = os.path.join(OUTPUT_DIR, 'enhancement_config.json')
    with open(config_path, 'w') as f:
        json.dump(best_config, f, indent=2)

    print(f"\n  Enhancement config saved: {config_path}")
    print(f"  Visual comparisons saved: {OUTPUT_DIR}")
    print(f"\n{'='*60}")
    print("  DONE!")
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
