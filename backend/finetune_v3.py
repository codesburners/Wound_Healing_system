"""
Wound Segmentation v3 Fine-Tuning
==================================
Loads the v3 checkpoint and fine-tunes with:
  - Very low, steady LR (no warm restarts)
  - ReduceLROnPlateau (only decrease LR when stuck)
  - 40 extra epochs with patience 15
  - Same dataset/loss as v3
"""

import os
import cv2
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler
import segmentation_models_pytorch as smp
from tqdm import tqdm
import time
import json
import random


# ============================================================
# CONFIGURATION
# ============================================================
class Config:
    WOUND_IMG_DIR = r'C:\Users\gowth\Desktop\wound-healing-system\dataset\Wound Image Dataset\wound_main'
    WOUND_MASK_DIR = r'C:\Users\gowth\Desktop\wound-healing-system\dataset\Wound Image Dataset\wound_mask'
    NORMAL_IMG_DIR = r'C:\Users\gowth\Desktop\wound-healing-system\dataset\Wound Image Dataset\Nomal'

    MODEL_SAVE_DIR = r'c:\Users\gowth\Desktop\wound-healing-system\backend\app\models'
    MODEL_NAME = 'wound_segmentation_model.pth'

    IMG_SIZE = 320
    MASK_THRESHOLD = 127

    ENCODER_NAME = 'efficientnet-b4'
    ENCODER_WEIGHTS = 'imagenet'
    ARCH = 'unetplusplus'

    # Fine-tuning params
    BATCH_SIZE = 2
    ACCUM_STEPS = 8
    EPOCHS = 40
    LEARNING_RATE = 2e-5  # 10x lower than v3 initial
    WEIGHT_DECAY = 1e-5   # lighter regularization
    LABEL_SMOOTHING = 0.02  # less smoothing for fine-tuning

    TRAIN_RATIO = 0.8
    VAL_RATIO = 0.1
    TEST_RATIO = 0.1

    EARLY_STOPPING_PATIENCE = 15

    DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
    NUM_WORKERS = 2 if torch.cuda.is_available() else 0
    SEED = 42


# ============================================================
# REUSE: Mask refinement, augmentation, dataset, losses from v3
# ============================================================
def refine_mask(mask_raw):
    mask_smooth = cv2.bilateralFilter(mask_raw, 9, 75, 75)
    _, mask_bin = cv2.threshold(mask_smooth, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask_bin = cv2.morphologyEx(mask_bin, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask_bin = cv2.morphologyEx(mask_bin, cv2.MORPH_OPEN, kernel, iterations=1)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask_bin, connectivity=8)
    for i in range(1, num_labels):
        if stats[i, cv2.CC_STAT_AREA] < 50:
            mask_bin[labels == i] = 0
    mask_inv = cv2.bitwise_not(mask_bin)
    num_labels_inv, labels_inv, stats_inv, _ = cv2.connectedComponentsWithStats(mask_inv, connectivity=8)
    for i in range(1, num_labels_inv):
        if stats_inv[i, cv2.CC_STAT_AREA] < 100:
            mask_bin[labels_inv == i] = 255
    return mask_bin


def augment_finetune(image, mask):
    """Lighter augmentation for fine-tuning - avoid disrupting learned features."""
    h, w = image.shape[:2]

    if random.random() > 0.5:
        image = cv2.flip(image, 1)
        mask = cv2.flip(mask, 1)
    if random.random() > 0.5:
        image = cv2.flip(image, 0)
        mask = cv2.flip(mask, 0)

    k = random.randint(0, 3)
    if k > 0:
        image = np.rot90(image, k).copy()
        mask = np.rot90(mask, k).copy()

    # Gentle affine
    if random.random() > 0.5:
        angle = random.uniform(-15, 15)
        scale = random.uniform(0.9, 1.1)
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, scale)
        image = cv2.warpAffine(image, M, (w, h), borderMode=cv2.BORDER_REFLECT_101)
        mask = cv2.warpAffine(mask, M, (w, h), borderMode=cv2.BORDER_REFLECT_101)

    # Gentle brightness/contrast
    if random.random() > 0.5:
        alpha_c = random.uniform(0.85, 1.15)
        beta_c = random.uniform(-15, 15)
        image = np.clip(image.astype(np.float32) * alpha_c + beta_c, 0, 255).astype(np.uint8)

    # Gentle color jitter
    if random.random() > 0.6:
        hsv = cv2.cvtColor(image, cv2.COLOR_RGB2HSV).astype(np.float32)
        hsv[:, :, 0] = (hsv[:, :, 0] + random.uniform(-8, 8)) % 180
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * random.uniform(0.85, 1.15), 0, 255)
        image = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)

    return image, mask


class WoundDatasetFT(Dataset):
    MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    def __init__(self, entries, augment=False, label_smooth=0.0):
        self.entries = entries
        self.augment = augment
        self.label_smooth = label_smooth

    def __len__(self):
        return len(self.entries)

    def __getitem__(self, idx):
        img_path, mask_path, is_wound = self.entries[idx]
        image = cv2.imread(img_path)
        if image is None:
            image = np.zeros((Config.IMG_SIZE, Config.IMG_SIZE, 3), dtype=np.uint8)
            mask = np.zeros((Config.IMG_SIZE, Config.IMG_SIZE), dtype=np.float32)
        else:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            image = cv2.resize(image, (Config.IMG_SIZE, Config.IMG_SIZE))
            if is_wound and mask_path:
                mask_raw = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
                if mask_raw is not None:
                    mask_raw = cv2.resize(mask_raw, (Config.IMG_SIZE, Config.IMG_SIZE))
                    mask_clean = refine_mask(mask_raw)
                    mask = (mask_clean > 127).astype(np.float32)
                else:
                    mask = np.zeros((Config.IMG_SIZE, Config.IMG_SIZE), dtype=np.float32)
            else:
                mask = np.zeros((Config.IMG_SIZE, Config.IMG_SIZE), dtype=np.float32)

        if self.augment:
            image, mask = augment_finetune(image, mask)
            mask = (mask > 0.5).astype(np.float32)

        if self.label_smooth > 0:
            mask = mask * (1 - self.label_smooth) + (1 - mask) * self.label_smooth

        image = image.astype(np.float32) / 255.0
        image = (image - self.MEAN) / self.STD
        image = torch.from_numpy(image.transpose(2, 0, 1)).float()
        mask = torch.from_numpy(mask).unsqueeze(0).float()
        return image, mask


# ============================================================
# LOSSES (same as v3)
# ============================================================
class FocalTverskyLoss(nn.Module):
    def __init__(self, alpha=0.7, beta=0.3, gamma=0.75, smooth=1e-6):
        super().__init__()
        self.alpha, self.beta, self.gamma, self.smooth = alpha, beta, gamma, smooth

    def forward(self, pred, target):
        pred = torch.sigmoid(pred)
        p, t = pred.view(-1), target.view(-1)
        TP = (p * t).sum()
        FP = ((1 - t) * p).sum()
        FN = (t * (1 - p)).sum()
        tversky = (TP + self.smooth) / (TP + self.alpha * FN + self.beta * FP + self.smooth)
        return (1 - tversky) ** self.gamma


class BoundaryLoss(nn.Module):
    def __init__(self, kernel_size=5):
        super().__init__()
        self.kernel_size = kernel_size

    def forward(self, pred, target):
        target_np = target.detach()
        weight = torch.ones_like(target)
        for i in range(target.shape[0]):
            t = target_np[i, 0].cpu().numpy()
            if t.max() > 0:
                kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (self.kernel_size, self.kernel_size))
                dilated = cv2.dilate(t, kernel, iterations=1)
                eroded = cv2.erode(t, kernel, iterations=1)
                boundary = dilated - eroded
                weight[i, 0] = torch.from_numpy(1.0 + boundary * 3.0).to(target.device)
        return nn.functional.binary_cross_entropy_with_logits(pred, target, weight=weight)


class CombinedLossV3(nn.Module):
    def __init__(self):
        super().__init__()
        self.focal_tversky = FocalTverskyLoss()
        self.dice = smp.losses.DiceLoss(mode='binary', from_logits=True)
        self.boundary = BoundaryLoss()

    def forward(self, pred, target):
        return self.focal_tversky(pred, target) + self.dice(pred, target) + 0.3 * self.boundary(pred, target)


# ============================================================
# TTA
# ============================================================
def tta_predict(model, image, device):
    model.eval()
    preds = []
    with torch.no_grad():
        for k in range(4):
            img_rot = torch.rot90(image, k, [2, 3])
            out = torch.sigmoid(model(img_rot.to(device)))
            out = torch.rot90(out, -k, [2, 3])
            preds.append(out.cpu())
            img_flip = torch.flip(img_rot, [3])
            out_f = torch.sigmoid(model(img_flip.to(device)))
            out_f = torch.flip(out_f, [3])
            out_f = torch.rot90(out_f, -k, [2, 3])
            preds.append(out_f.cpu())
    return torch.stack(preds).mean(0)


# ============================================================
# TRAIN / VALIDATE
# ============================================================
def train_one_epoch(model, loader, optimizer, loss_fn, device, accum, scaler):
    model.train()
    tot_loss, tot_dice = 0, 0
    optimizer.zero_grad()

    for step, (imgs, masks) in enumerate(tqdm(loader, desc="  Train", leave=False)):
        imgs, masks = imgs.to(device), masks.to(device)
        with torch.amp.autocast('cuda', enabled=(device == 'cuda')):
            out = model(imgs)
            loss = loss_fn(out, masks) / accum
        scaler.scale(loss).backward()

        if (step + 1) % accum == 0 or (step + 1) == len(loader):
            scaler.step(optimizer)
            scaler.update()
            optimizer.zero_grad()

        tot_loss += loss.item() * accum
        with torch.no_grad():
            pred = (torch.sigmoid(out) > 0.5).float()
            inter = (pred * masks).sum()
            denom = pred.sum() + masks.sum()
            tot_dice += (2.0 * inter / (denom + 1e-7)).item() if denom > 0 else 1.0

    n = len(loader)
    return tot_loss / n, tot_dice / n


@torch.no_grad()
def validate(model, loader, loss_fn, device, use_tta=False):
    model.eval()
    tot_loss, tot_dice, tot_iou, tot_acc = 0, 0, 0, 0

    for imgs, masks in tqdm(loader, desc="  Valid", leave=False):
        imgs, masks = imgs.to(device), masks.to(device)
        with torch.amp.autocast('cuda', enabled=(device == 'cuda')):
            out = model(imgs)
            tot_loss += loss_fn(out, masks).item()

        if use_tta:
            pred = tta_predict(model, imgs, device)
            pred_bin = (pred > 0.5).float().to(device)
        else:
            pred_bin = (torch.sigmoid(out) > 0.5).float()

        inter = (pred_bin * masks).sum()
        denom = pred_bin.sum() + masks.sum()
        tot_dice += (2.0 * inter / (denom + 1e-7)).item() if denom > 0 else 1.0
        union = pred_bin.sum() + masks.sum() - inter
        tot_iou += (inter / (union + 1e-7)).item() if union > 0 else 1.0
        tot_acc += (pred_bin == masks).float().sum().item() / masks.numel()

    n = len(loader)
    return tot_loss / n, tot_dice / n, tot_iou / n, tot_acc / n


# ============================================================
# MAIN
# ============================================================
def main():
    print("=" * 60)
    print("  FINE-TUNING v3 MODEL")
    print("=" * 60)
    print(f"  Device:    {Config.DEVICE}")
    if Config.DEVICE == 'cuda':
        print(f"  GPU:       {torch.cuda.get_device_name(0)}")
    print(f"  LR:        {Config.LEARNING_RATE} (10x lower)")
    print(f"  Epochs:    {Config.EPOCHS}")
    print(f"  Strategy:  ReduceLROnPlateau (no warm restarts)")
    print("=" * 60)

    torch.manual_seed(Config.SEED)
    np.random.seed(Config.SEED)
    random.seed(Config.SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(Config.SEED)
        torch.backends.cudnn.benchmark = True

    # Dataset (same split as v3 - same seed)
    wound_images = sorted([f for f in os.listdir(Config.WOUND_IMG_DIR) if f.lower().endswith('.jpg')])
    mask_set = set(os.listdir(Config.WOUND_MASK_DIR))
    wound_entries = []
    for img_name in wound_images:
        mask_name = img_name.replace("wound_main", "wound_mask")
        if mask_name in mask_set:
            wound_entries.append((os.path.join(Config.WOUND_IMG_DIR, img_name),
                                  os.path.join(Config.WOUND_MASK_DIR, mask_name), True))

    normal_images = sorted([f for f in os.listdir(Config.NORMAL_IMG_DIR) if f.lower().endswith('.jpg')])
    normal_entries = [(os.path.join(Config.NORMAL_IMG_DIR, n), None, False) for n in normal_images]

    all_entries = wound_entries + normal_entries
    random.shuffle(all_entries)

    n = len(all_entries)
    n_train = int(n * Config.TRAIN_RATIO)
    n_val = int(n * Config.VAL_RATIO)
    train_entries = all_entries[:n_train]
    val_entries = all_entries[n_train:n_train + n_val]
    test_entries = all_entries[n_train + n_val:]

    print(f"  Train: {len(train_entries)}  Val: {len(val_entries)}  Test: {len(test_entries)}")

    # Balanced sampler
    n_wound = sum(1 for _, _, w in train_entries if w)
    n_normal = len(train_entries) - n_wound
    w_wound = len(train_entries) / (2 * max(n_wound, 1))
    w_normal = len(train_entries) / (2 * max(n_normal, 1))
    weights = [w_wound if w else w_normal for _, _, w in train_entries]
    sampler = WeightedRandomSampler(weights, len(train_entries), replacement=True)

    train_ds = WoundDatasetFT(train_entries, augment=True, label_smooth=Config.LABEL_SMOOTHING)
    val_ds = WoundDatasetFT(val_entries, augment=False)
    test_ds = WoundDatasetFT(test_entries, augment=False)

    train_loader = DataLoader(train_ds, Config.BATCH_SIZE, sampler=sampler,
                              num_workers=Config.NUM_WORKERS, pin_memory=True, drop_last=True)
    val_loader = DataLoader(val_ds, Config.BATCH_SIZE, shuffle=False,
                            num_workers=Config.NUM_WORKERS, pin_memory=True)
    test_loader = DataLoader(test_ds, Config.BATCH_SIZE, shuffle=False,
                             num_workers=Config.NUM_WORKERS, pin_memory=True)

    # Load v3 checkpoint
    model_path = os.path.join(Config.MODEL_SAVE_DIR, Config.MODEL_NAME)
    model = smp.UnetPlusPlus(encoder_name=Config.ENCODER_NAME, encoder_weights=None,
                              in_channels=3, classes=1, activation=None).to(Config.DEVICE)

    ckpt = torch.load(model_path, map_location=Config.DEVICE, weights_only=False)
    model.load_state_dict(ckpt['model_state_dict'])
    print(f"  Loaded checkpoint: epoch {ckpt['epoch']}, val_dice {ckpt['val_dice']:.4f}")

    # Eval baseline before fine-tuning
    loss_fn = CombinedLossV3()
    _, base_dice, base_iou, base_acc = validate(model, val_loader, loss_fn, Config.DEVICE)
    print(f"  Baseline val: Dice={base_dice:.4f} IoU={base_iou:.4f} Acc={base_acc:.4f}")

    # Optimizer: steady low LR with ReduceLROnPlateau
    optimizer = torch.optim.AdamW(model.parameters(), lr=Config.LEARNING_RATE,
                                  weight_decay=Config.WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode='max', patience=5, factor=0.5, min_lr=1e-7)
    scaler = torch.amp.GradScaler('cuda', enabled=(Config.DEVICE == 'cuda'))

    best_val_dice = base_dice
    no_improve = 0
    history = []

    print(f"\n{'='*60}")
    print("  FINE-TUNING START")
    print(f"{'='*60}\n")

    t_start = time.time()

    for epoch in range(1, Config.EPOCHS + 1):
        t0 = time.time()
        lr = optimizer.param_groups[0]['lr']

        tr_loss, tr_dice = train_one_epoch(
            model, train_loader, optimizer, loss_fn, Config.DEVICE, Config.ACCUM_STEPS, scaler)
        vl_loss, vl_dice, vl_iou, vl_acc = validate(
            model, val_loader, loss_fn, Config.DEVICE)

        scheduler.step(vl_dice)
        dt = time.time() - t0

        history.append({
            'epoch': epoch, 'lr': round(lr, 8),
            'train_loss': round(tr_loss, 4), 'train_dice': round(tr_dice, 4),
            'val_loss': round(vl_loss, 4), 'val_dice': round(vl_dice, 4),
            'val_iou': round(vl_iou, 4), 'val_acc': round(vl_acc, 4)
        })

        saved = ""
        if vl_dice > best_val_dice:
            best_val_dice = vl_dice
            no_improve = 0
            torch.save({
                'epoch': ckpt['epoch'] + epoch,
                'model_state_dict': model.state_dict(),
                'val_dice': vl_dice, 'val_iou': vl_iou,
                'config': {
                    'arch': Config.ARCH,
                    'encoder_name': Config.ENCODER_NAME,
                    'img_size': Config.IMG_SIZE,
                    'version': 'v3-ft',
                }
            }, model_path)
            saved = " *SAVED*"
        else:
            no_improve += 1

        print(f"FT {epoch:02d}/{Config.EPOCHS} ({dt:.0f}s) LR:{lr:.2e} | "
              f"TrL:{tr_loss:.4f} TrD:{tr_dice:.4f} | "
              f"VlD:{vl_dice:.4f} VlIoU:{vl_iou:.4f} VlAcc:{vl_acc:.4f}{saved}")

        if no_improve >= Config.EARLY_STOPPING_PATIENCE:
            print(f"\n  Early stopping at FT epoch {epoch}.")
            break

    total_time = time.time() - t_start

    # Test
    print(f"\n{'='*60}")
    print("  TEST EVALUATION")
    print(f"{'='*60}")

    ckpt_best = torch.load(model_path, map_location=Config.DEVICE, weights_only=False)
    model.load_state_dict(ckpt_best['model_state_dict'])

    te_loss, te_dice, te_iou, te_acc = validate(model, test_loader, loss_fn, Config.DEVICE)
    print(f"  [No TTA]  Dice:{te_dice:.4f} IoU:{te_iou:.4f} Acc:{te_acc:.4f}")

    _, te_dice_tta, te_iou_tta, te_acc_tta = validate(model, test_loader, loss_fn, Config.DEVICE, use_tta=True)
    print(f"  [TTA]     Dice:{te_dice_tta:.4f} IoU:{te_iou_tta:.4f} Acc:{te_acc_tta:.4f}")

    print(f"\n  Time:     {total_time/60:.1f} min")
    print(f"  Model:    {model_path}")

    hist_path = os.path.join(Config.MODEL_SAVE_DIR, 'training_history_v3ft.json')
    with open(hist_path, 'w') as f:
        json.dump({
            'version': 'v3-ft', 'history': history,
            'test_no_tta': {'dice': te_dice, 'iou': te_iou, 'accuracy': te_acc},
            'test_tta': {'dice': te_dice_tta, 'iou': te_iou_tta, 'accuracy': te_acc_tta},
            'best_val_dice': best_val_dice,
            'training_time_min': round(total_time / 60, 1),
        }, f, indent=2)

    print(f"\n{'='*60}")
    print("  DONE!")
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
