"""
Wound Segmentation Model - Visual Evaluation Script
====================================================
Loads the trained model and runs inference on test images.
Generates side-by-side comparison images:
  [Original Image] | [Ground Truth Mask] | [Predicted Mask] | [Overlay]

Also prints per-image and aggregate metrics (Dice, IoU, Accuracy).
"""

import os
import sys
import cv2
import numpy as np
import torch
import segmentation_models_pytorch as smp
import random
import json

# ============================================================
# CONFIGURATION (must match training config)
# ============================================================
BASE_PATH = r'c:\Users\gowth\Desktop\wound-healing-system\uploads\dataset'
IMG_DIR = os.path.join(BASE_PATH, 'wound_main')
MASK_DIR = os.path.join(BASE_PATH, 'wound_mask')
MODEL_PATH = r'c:\Users\gowth\Desktop\wound-healing-system\backend\app\models\wound_segmentation_model.pth'
OUTPUT_DIR = r'c:\Users\gowth\Desktop\wound-healing-system\backend\evaluation_results'

IMG_SIZE = 224
MASK_THRESHOLD = 127
ENCODER_NAME = 'resnet34'
SEED = 42
DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'

# ImageNet normalization (must match training)
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

NUM_VISUAL_SAMPLES = 20  # Number of side-by-side images to save


# ============================================================
# METRICS (per-image)
# ============================================================
def compute_metrics(pred_mask, gt_mask):
    """Compute Dice, IoU, and pixel accuracy for binary masks."""
    pred = pred_mask.astype(np.float32)
    gt = gt_mask.astype(np.float32)
    
    intersection = (pred * gt).sum()
    dice = (2.0 * intersection + 1e-7) / (pred.sum() + gt.sum() + 1e-7)
    
    union = pred.sum() + gt.sum() - intersection
    iou = (intersection + 1e-7) / (union + 1e-7)
    
    accuracy = (pred == gt).sum() / gt.size
    
    # Precision and recall
    precision = (intersection + 1e-7) / (pred.sum() + 1e-7)
    recall = (intersection + 1e-7) / (gt.sum() + 1e-7)
    
    return {
        'dice': float(dice),
        'iou': float(iou),
        'accuracy': float(accuracy),
        'precision': float(precision),
        'recall': float(recall),
    }


# ============================================================
# INFERENCE
# ============================================================
def predict(model, image_bgr, device):
    """Run inference on a single BGR image. Returns binary mask (0/1)."""
    # Preprocess (same as training)
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    image_resized = cv2.resize(image_rgb, (IMG_SIZE, IMG_SIZE))
    
    image_norm = image_resized.astype(np.float32) / 255.0
    image_norm = (image_norm - MEAN) / STD
    
    # To tensor: (H, W, C) -> (1, C, H, W)
    tensor = torch.from_numpy(image_norm.transpose(2, 0, 1)).unsqueeze(0).float().to(device)
    
    # Inference
    with torch.no_grad():
        output = model(tensor)
        prob = torch.sigmoid(output).squeeze().cpu().numpy()
    
    # Binarize
    binary_mask = (prob > 0.5).astype(np.uint8)
    return binary_mask, prob


def create_overlay(image, mask, color=(0, 255, 0), alpha=0.4):
    """Create an overlay of the mask on the image."""
    overlay = image.copy()
    overlay[mask == 1] = (
        overlay[mask == 1] * (1 - alpha) + np.array(color) * alpha
    ).astype(np.uint8)
    # Draw contour
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(overlay, contours, -1, color, 2)
    return overlay


def create_comparison_image(original, gt_mask, pred_mask, pred_prob, metrics, img_name):
    """Create a side-by-side comparison: Original | GT | Prediction | Overlay."""
    h, w = IMG_SIZE, IMG_SIZE
    
    # Resize original to match
    orig_resized = cv2.resize(original, (w, h))
    orig_rgb = cv2.cvtColor(orig_resized, cv2.COLOR_BGR2RGB)
    
    # Convert masks to 3-channel for visualization
    gt_vis = np.stack([gt_mask * 255] * 3, axis=-1).astype(np.uint8)
    pred_vis = np.stack([pred_mask * 255] * 3, axis=-1).astype(np.uint8)
    
    # Color-coded difference: Green = correct, Red = false positive, Blue = false negative
    diff = np.zeros((h, w, 3), dtype=np.uint8)
    diff[(pred_mask == 1) & (gt_mask == 1)] = [0, 255, 0]   # True positive (green)
    diff[(pred_mask == 1) & (gt_mask == 0)] = [0, 0, 255]    # False positive (red)
    diff[(pred_mask == 0) & (gt_mask == 1)] = [255, 0, 0]    # False negative (blue)
    
    # Overlay prediction on original
    overlay = create_overlay(orig_resized, pred_mask, color=(0, 255, 0))
    overlay_rgb = cv2.cvtColor(overlay, cv2.COLOR_BGR2RGB)
    
    # Stack horizontally
    panel_gap = 5
    gap = np.ones((h, panel_gap, 3), dtype=np.uint8) * 200
    
    comparison = np.hstack([orig_rgb, gap, gt_vis, gap, pred_vis, gap, diff, gap, overlay_rgb])
    
    # Add labels and metrics at the top
    label_h = 60
    label_bar = np.ones((label_h, comparison.shape[1], 3), dtype=np.uint8) * 40
    
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 0.45
    color_white = (255, 255, 255)
    color_yellow = (0, 255, 255)
    
    # Column labels
    col_w = w + panel_gap
    labels = ["Original", "Ground Truth", "Prediction", "Difference", "Overlay"]
    for i, label in enumerate(labels):
        x = i * col_w + 10
        cv2.putText(label_bar, label, (x, 18), font, font_scale, color_white, 1)
    
    # Metrics line
    metrics_text = (f"Dice: {metrics['dice']:.3f}  |  IoU: {metrics['iou']:.3f}  |  "
                    f"Acc: {metrics['accuracy']:.3f}  |  Prec: {metrics['precision']:.3f}  |  "
                    f"Recall: {metrics['recall']:.3f}")
    cv2.putText(label_bar, metrics_text, (10, 38), font, 0.4, color_yellow, 1)
    
    # Image name
    cv2.putText(label_bar, img_name, (10, 55), font, 0.35, (180, 180, 180), 1)
    
    result = np.vstack([label_bar, comparison])
    return result


# ============================================================
# MAIN
# ============================================================
def main():
    print("=" * 60)
    print("  WOUND SEGMENTATION - VISUAL EVALUATION")
    print("=" * 60)
    print(f"  Device:     {DEVICE}")
    print(f"  Model:      {MODEL_PATH}")
    print(f"  Output:     {OUTPUT_DIR}")
    print("=" * 60)
    
    # Seed for reproducible test split
    random.seed(SEED)
    np.random.seed(SEED)
    
    # --- Load model ---
    print("\n  Loading model...")
    if not os.path.exists(MODEL_PATH):
        print(f"ERROR: Model not found at {MODEL_PATH}")
        return
    
    model = smp.Unet(
        encoder_name=ENCODER_NAME,
        encoder_weights=None,  # Don't download pretrained, we load our own
        in_channels=3,
        classes=1,
        activation=None,
    ).to(DEVICE)
    
    ckpt = torch.load(MODEL_PATH, map_location=DEVICE, weights_only=False)
    model.load_state_dict(ckpt['model_state_dict'])
    model.eval()
    
    print(f"  Model loaded (trained epoch: {ckpt.get('epoch', '?')}, "
          f"val_dice: {ckpt.get('val_dice', 0):.4f})")
    
    # --- Get test set (same split as training) ---
    all_images = sorted([f for f in os.listdir(IMG_DIR) if f.endswith('.jpg')])
    all_masks_set = set(os.listdir(MASK_DIR))
    valid_images = [img for img in all_images
                    if img.replace("wound_main", "wound_mask") in all_masks_set]
    
    random.shuffle(valid_images)
    n = len(valid_images)
    n_train = int(n * 0.8)
    n_val = int(n * 0.1)
    test_imgs = valid_images[n_train + n_val:]
    
    print(f"  Total valid pairs: {len(valid_images)}")
    print(f"  Test set size:     {len(test_imgs)}")
    
    # --- Evaluate ---
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    all_metrics = []
    
    # Select samples for visual output
    visual_indices = list(range(min(NUM_VISUAL_SAMPLES, len(test_imgs))))
    
    print(f"\n  Evaluating {len(test_imgs)} test images...\n")
    
    for i, img_name in enumerate(test_imgs):
        mask_name = img_name.replace("wound_main", "wound_mask")
        
        # Load
        image = cv2.imread(os.path.join(IMG_DIR, img_name))
        mask = cv2.imread(os.path.join(MASK_DIR, mask_name), cv2.IMREAD_GRAYSCALE)
        
        if image is None or mask is None:
            continue
        
        # Prepare ground truth (same as training)
        mask_resized = cv2.resize(mask, (IMG_SIZE, IMG_SIZE))
        gt_binary = (mask_resized > MASK_THRESHOLD).astype(np.uint8)
        
        # Predict
        pred_binary, pred_prob = predict(model, image, DEVICE)
        
        # Metrics
        metrics = compute_metrics(pred_binary, gt_binary)
        metrics['image'] = img_name
        all_metrics.append(metrics)
        
        # Save visual comparison for selected samples
        if i in visual_indices:
            comparison = create_comparison_image(
                image, gt_binary, pred_binary, pred_prob, metrics, img_name
            )
            save_path = os.path.join(OUTPUT_DIR, f"eval_{i+1:03d}_{img_name}")
            # Convert RGB to BGR for saving
            cv2.imwrite(save_path, cv2.cvtColor(comparison, cv2.COLOR_RGB2BGR))
        
        # Progress
        if (i + 1) % 50 == 0 or i == len(test_imgs) - 1:
            print(f"    Processed {i+1}/{len(test_imgs)}")
    
    # --- Aggregate metrics ---
    if all_metrics:
        avg_dice = np.mean([m['dice'] for m in all_metrics])
        avg_iou = np.mean([m['iou'] for m in all_metrics])
        avg_acc = np.mean([m['accuracy'] for m in all_metrics])
        avg_prec = np.mean([m['precision'] for m in all_metrics])
        avg_recall = np.mean([m['recall'] for m in all_metrics])
        
        # Best and worst
        sorted_by_dice = sorted(all_metrics, key=lambda x: x['dice'])
        worst_5 = sorted_by_dice[:5]
        best_5 = sorted_by_dice[-5:]
        
        print(f"\n{'='*60}")
        print("  EVALUATION RESULTS")
        print(f"{'='*60}")
        print(f"  Images evaluated: {len(all_metrics)}")
        print(f"  Avg Dice:         {avg_dice:.4f}  ({avg_dice*100:.1f}%)")
        print(f"  Avg IoU:          {avg_iou:.4f}  ({avg_iou*100:.1f}%)")
        print(f"  Avg Accuracy:     {avg_acc:.4f}  ({avg_acc*100:.1f}%)")
        print(f"  Avg Precision:    {avg_prec:.4f}  ({avg_prec*100:.1f}%)")
        print(f"  Avg Recall:       {avg_recall:.4f}  ({avg_recall*100:.1f}%)")
        
        print(f"\n  --- Top 5 Best (by Dice) ---")
        for m in reversed(best_5):
            print(f"    {m['image']}: Dice={m['dice']:.3f} IoU={m['iou']:.3f}")
        
        print(f"\n  --- Top 5 Worst (by Dice) ---")
        for m in worst_5:
            print(f"    {m['image']}: Dice={m['dice']:.3f} IoU={m['iou']:.3f}")
        
        # Save detailed results
        results = {
            'aggregate': {
                'dice': round(avg_dice, 4),
                'iou': round(avg_iou, 4),
                'accuracy': round(avg_acc, 4),
                'precision': round(avg_prec, 4),
                'recall': round(avg_recall, 4),
                'num_images': len(all_metrics),
            },
            'per_image': all_metrics,
            'best_5': best_5,
            'worst_5': worst_5,
        }
        
        results_path = os.path.join(OUTPUT_DIR, 'evaluation_results.json')
        with open(results_path, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"\n  Results saved: {results_path}")
    
    # Save visual samples of worst cases too
    print(f"\n  Saving worst-case visualizations...")
    for rank, m in enumerate(worst_5):
        img_name = m['image']
        mask_name = img_name.replace("wound_main", "wound_mask")
        image = cv2.imread(os.path.join(IMG_DIR, img_name))
        mask = cv2.imread(os.path.join(MASK_DIR, mask_name), cv2.IMREAD_GRAYSCALE)
        mask_resized = cv2.resize(mask, (IMG_SIZE, IMG_SIZE))
        gt_binary = (mask_resized > MASK_THRESHOLD).astype(np.uint8)
        pred_binary, pred_prob = predict(model, image, DEVICE)
        comparison = create_comparison_image(image, gt_binary, pred_binary, pred_prob, m, img_name)
        save_path = os.path.join(OUTPUT_DIR, f"worst_{rank+1}_{img_name}")
        cv2.imwrite(save_path, cv2.cvtColor(comparison, cv2.COLOR_RGB2BGR))
    
    print(f"\n  Visual results saved to: {OUTPUT_DIR}")
    print(f"\n{'='*60}")
    print("  EVALUATION COMPLETE!")
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
