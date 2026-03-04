"""
Wound Segmentation Model v2 - Production Training (GPU)
=======================================================
Key improvements over v1:
  1. GT mask cleaning (morphological smoothing of noisy labels)
  2. Tversky + Focal + Dice combined loss (handles small wounds better)
  3. Stronger augmentation (affine, elastic, color jitter, cutout, blur)
  4. ResNet34 backbone (proven effective, now fast with GPU)
  5. Cosine annealing LR with warm restarts
  6. 50 epochs with gradient accumulation (effective batch=16)
  7. Image size 256x256 for more spatial detail
"""

import os
import cv2
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
import segmentation_models_pytorch as smp
from tqdm import tqdm
import time
import json
import random
import math


# ============================================================
# CONFIGURATION
# ============================================================
class Config:
    BASE_PATH = r'c:\Users\gowth\Desktop\wound-healing-system\uploads\dataset'
    IMG_DIR = os.path.join(BASE_PATH, 'wound_main')
    MASK_DIR = os.path.join(BASE_PATH, 'wound_mask')
    MODEL_SAVE_DIR = r'c:\Users\gowth\Desktop\wound-healing-system\backend\app\models'
    MODEL_NAME = 'wound_segmentation_model.pth'

    IMG_SIZE = 256
    MASK_THRESHOLD = 127

    ENCODER_NAME = 'resnet34'
    ENCODER_WEIGHTS = 'imagenet'

    BATCH_SIZE = 8
    ACCUM_STEPS = 2
    EPOCHS = 50
    LEARNING_RATE = 3e-4
    WEIGHT_DECAY = 1e-4

    TRAIN_RATIO = 0.8
    VAL_RATIO = 0.1
    TEST_RATIO = 0.1

    EARLY_STOPPING_PATIENCE = 15

    DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
    NUM_WORKERS = 2 if torch.cuda.is_available() else 0
    SEED = 42


# ============================================================
# GT MASK CLEANING
# ============================================================
def clean_mask(mask):
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
    return mask


# ============================================================
# AUGMENTATION
# ============================================================
def augment_v2(image, mask):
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

    if random.random() > 0.5:
        angle = random.uniform(-20, 20)
        scale = random.uniform(0.85, 1.15)
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, scale)
        image = cv2.warpAffine(image, M, (w, h), borderMode=cv2.BORDER_REFLECT)
        mask = cv2.warpAffine(mask, M, (w, h), borderMode=cv2.BORDER_REFLECT)

    if random.random() > 0.6:
        dx = cv2.GaussianBlur(np.random.randn(h, w).astype(np.float32) * 10, (17, 17), 0)
        dy = cv2.GaussianBlur(np.random.randn(h, w).astype(np.float32) * 10, (17, 17), 0)
        x, y = np.meshgrid(np.arange(w), np.arange(h))
        image = cv2.remap(image, (x + dx).astype(np.float32), (y + dy).astype(np.float32),
                          cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        mask = cv2.remap(mask, (x + dx).astype(np.float32), (y + dy).astype(np.float32),
                         cv2.INTER_NEAREST, borderMode=cv2.BORDER_REFLECT)

    if random.random() > 0.4:
        image = np.clip(image.astype(np.float32) + random.uniform(-30, 30), 0, 255).astype(np.uint8)

    if random.random() > 0.4:
        alpha = random.uniform(0.7, 1.3)
        mean = image.mean()
        image = np.clip((image.astype(np.float32) - mean) * alpha + mean, 0, 255).astype(np.uint8)

    if random.random() > 0.5:
        hsv = cv2.cvtColor(image, cv2.COLOR_RGB2HSV).astype(np.float32)
        hsv[:, :, 1] *= random.uniform(0.7, 1.3)
        hsv[:, :, 0] += random.uniform(-10, 10)
        hsv = np.clip(hsv, 0, 255).astype(np.uint8)
        image = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)

    if random.random() > 0.7:
        image = cv2.GaussianBlur(image, (random.choice([3, 5]), random.choice([3, 5])), 0)

    if random.random() > 0.7:
        cx, cy = random.randint(0, w - 1), random.randint(0, h - 1)
        cw, ch = random.randint(10, w // 4), random.randint(10, h // 4)
        x1, y1 = max(0, cx - cw // 2), max(0, cy - ch // 2)
        x2, y2 = min(w, cx + cw // 2), min(h, cy + ch // 2)
        image[y1:y2, x1:x2] = random.randint(0, 255)

    return image, mask


# ============================================================
# DATASET
# ============================================================
class WoundDatasetV2(Dataset):
    MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    def __init__(self, img_dir, mask_dir, image_list, augment=False, clean_gt=True):
        self.img_dir = img_dir
        self.mask_dir = mask_dir
        self.images = image_list
        self.augment = augment
        self.clean_gt = clean_gt

    def __len__(self):
        return len(self.images)

    def __getitem__(self, idx):
        img_name = self.images[idx]
        mask_name = img_name.replace("wound_main", "wound_mask")

        image = cv2.imread(os.path.join(self.img_dir, img_name))
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        image = cv2.resize(image, (Config.IMG_SIZE, Config.IMG_SIZE))

        mask = cv2.imread(os.path.join(self.mask_dir, mask_name), cv2.IMREAD_GRAYSCALE)
        mask = cv2.resize(mask, (Config.IMG_SIZE, Config.IMG_SIZE))
        mask = (mask > Config.MASK_THRESHOLD).astype(np.uint8) * 255

        if self.clean_gt:
            mask = clean_mask(mask)

        mask = (mask > 127).astype(np.float32)

        if self.augment:
            image, mask = augment_v2(image, mask)
            mask = (mask > 0.5).astype(np.float32)

        image = image.astype(np.float32) / 255.0
        image = (image - self.MEAN) / self.STD

        image = torch.from_numpy(image.transpose(2, 0, 1)).float()
        mask = torch.from_numpy(mask).unsqueeze(0).float()

        return image, mask


# ============================================================
# LOSS
# ============================================================
class FocalTverskyLoss(nn.Module):
    def __init__(self, alpha=0.7, beta=0.3, gamma=0.75, smooth=1e-6):
        super().__init__()
        self.alpha = alpha
        self.beta = beta
        self.gamma = gamma
        self.smooth = smooth

    def forward(self, pred, target):
        pred = torch.sigmoid(pred)
        p = pred.view(-1)
        t = target.view(-1)
        TP = (p * t).sum()
        FP = ((1 - t) * p).sum()
        FN = (t * (1 - p)).sum()
        tversky = (TP + self.smooth) / (TP + self.alpha * FN + self.beta * FP + self.smooth)
        return (1 - tversky) ** self.gamma


class CombinedLossV2(nn.Module):
    def __init__(self):
        super().__init__()
        self.focal_tversky = FocalTverskyLoss(alpha=0.7, beta=0.3, gamma=0.75)
        self.bce = nn.BCEWithLogitsLoss()
        self.dice = smp.losses.DiceLoss(mode='binary', from_logits=True)

    def forward(self, pred, target):
        return self.focal_tversky(pred, target) + 0.5 * self.bce(pred, target) + self.dice(pred, target)


# ============================================================
# METRICS
# ============================================================
def dice_coeff(pred, target, threshold=0.5):
    pred = (torch.sigmoid(pred) > threshold).float()
    inter = (pred * target).sum()
    return (2.0 * inter + 1e-7) / (pred.sum() + target.sum() + 1e-7)

def iou_score(pred, target, threshold=0.5):
    pred = (torch.sigmoid(pred) > threshold).float()
    inter = (pred * target).sum()
    union = pred.sum() + target.sum() - inter
    return (inter + 1e-7) / (union + 1e-7)

def pixel_acc(pred, target, threshold=0.5):
    pred = (torch.sigmoid(pred) > threshold).float()
    return (pred == target).float().sum() / target.numel()


# ============================================================
# TRAIN / VALIDATE
# ============================================================
def train_one_epoch(model, loader, optimizer, loss_fn, device, accum):
    model.train()
    tot_loss, tot_dice, tot_iou = 0, 0, 0
    optimizer.zero_grad()

    for step, (imgs, masks) in enumerate(tqdm(loader, desc="  Train", leave=False)):
        imgs, masks = imgs.to(device), masks.to(device)
        out = model(imgs)
        loss = loss_fn(out, masks) / accum
        loss.backward()

        if (step + 1) % accum == 0 or (step + 1) == len(loader):
            optimizer.step()
            optimizer.zero_grad()

        tot_loss += loss.item() * accum
        tot_dice += dice_coeff(out, masks).item()
        tot_iou += iou_score(out, masks).item()

    n = len(loader)
    return tot_loss / n, tot_dice / n, tot_iou / n


@torch.no_grad()
def validate(model, loader, loss_fn, device):
    model.eval()
    tot_loss, tot_dice, tot_iou, tot_acc = 0, 0, 0, 0

    for imgs, masks in tqdm(loader, desc="  Valid", leave=False):
        imgs, masks = imgs.to(device), masks.to(device)
        out = model(imgs)
        tot_loss += loss_fn(out, masks).item()
        tot_dice += dice_coeff(out, masks).item()
        tot_iou += iou_score(out, masks).item()
        tot_acc += pixel_acc(out, masks).item()

    n = len(loader)
    return tot_loss / n, tot_dice / n, tot_iou / n, tot_acc / n


# ============================================================
# MAIN
# ============================================================
def main():
    print("=" * 60)
    print("  WOUND SEGMENTATION v2 - GPU TRAINING")
    print("=" * 60)
    print(f"  Device:        {Config.DEVICE}")
    if Config.DEVICE == 'cuda':
        print(f"  GPU:           {torch.cuda.get_device_name(0)}")
        print(f"  VRAM:          {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
    print(f"  Image Size:    {Config.IMG_SIZE}x{Config.IMG_SIZE}")
    print(f"  Encoder:       {Config.ENCODER_NAME}")
    print(f"  Eff. Batch:    {Config.BATCH_SIZE * Config.ACCUM_STEPS}")
    print(f"  Epochs:        {Config.EPOCHS}")
    print(f"  LR:            {Config.LEARNING_RATE}")
    print("=" * 60)

    torch.manual_seed(Config.SEED)
    np.random.seed(Config.SEED)
    random.seed(Config.SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(Config.SEED)
        torch.backends.cudnn.benchmark = True

    # Dataset
    all_images = sorted([f for f in os.listdir(Config.IMG_DIR) if f.endswith('.jpg')])
    all_masks_set = set(os.listdir(Config.MASK_DIR))
    valid_images = [img for img in all_images
                    if img.replace("wound_main", "wound_mask") in all_masks_set]

    print(f"\n  Valid pairs: {len(valid_images)}")

    random.shuffle(valid_images)
    n = len(valid_images)
    n_train = int(n * Config.TRAIN_RATIO)
    n_val = int(n * Config.VAL_RATIO)

    train_imgs = valid_images[:n_train]
    val_imgs = valid_images[n_train:n_train + n_val]
    test_imgs = valid_images[n_train + n_val:]
    print(f"  Split: {len(train_imgs)}/{len(val_imgs)}/{len(test_imgs)}")

    train_ds = WoundDatasetV2(Config.IMG_DIR, Config.MASK_DIR, train_imgs, augment=True)
    val_ds = WoundDatasetV2(Config.IMG_DIR, Config.MASK_DIR, val_imgs, augment=False)
    test_ds = WoundDatasetV2(Config.IMG_DIR, Config.MASK_DIR, test_imgs, augment=False)

    train_loader = DataLoader(train_ds, Config.BATCH_SIZE, shuffle=True,
                              num_workers=Config.NUM_WORKERS, pin_memory=True)
    val_loader = DataLoader(val_ds, Config.BATCH_SIZE, shuffle=False,
                            num_workers=Config.NUM_WORKERS, pin_memory=True)
    test_loader = DataLoader(test_ds, Config.BATCH_SIZE, shuffle=False,
                             num_workers=Config.NUM_WORKERS, pin_memory=True)

    # Model
    model = smp.Unet(
        encoder_name=Config.ENCODER_NAME,
        encoder_weights=Config.ENCODER_WEIGHTS,
        in_channels=3, classes=1, activation=None,
    ).to(Config.DEVICE)

    print(f"  Params: {sum(p.numel() for p in model.parameters()):,}")

    # Loss, Optimizer, Scheduler
    loss_fn = CombinedLossV2()
    optimizer = torch.optim.AdamW(model.parameters(), lr=Config.LEARNING_RATE,
                                  weight_decay=Config.WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingWarmRestarts(
        optimizer, T_0=10, T_mult=2, eta_min=1e-6)

    # Training loop
    os.makedirs(Config.MODEL_SAVE_DIR, exist_ok=True)
    model_path = os.path.join(Config.MODEL_SAVE_DIR, Config.MODEL_NAME)

    best_val_dice = 0
    no_improve = 0
    history = []

    print(f"\n{'='*60}")
    print("  TRAINING START")
    print(f"{'='*60}\n")

    t_start = time.time()

    for epoch in range(1, Config.EPOCHS + 1):
        t0 = time.time()
        lr = optimizer.param_groups[0]['lr']

        tr_loss, tr_dice, tr_iou = train_one_epoch(
            model, train_loader, optimizer, loss_fn, Config.DEVICE, Config.ACCUM_STEPS)
        vl_loss, vl_dice, vl_iou, vl_acc = validate(
            model, val_loader, loss_fn, Config.DEVICE)

        scheduler.step(epoch)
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
                'epoch': epoch,
                'model_state_dict': model.state_dict(),
                'val_dice': vl_dice, 'val_iou': vl_iou,
                'config': {
                    'encoder_name': Config.ENCODER_NAME,
                    'img_size': Config.IMG_SIZE,
                    'version': 'v2',
                }
            }, model_path)
            saved = " *SAVED*"
        else:
            no_improve += 1

        print(f"Ep {epoch:02d}/{Config.EPOCHS} ({dt:.0f}s) LR:{lr:.2e} | "
              f"TrL:{tr_loss:.4f} TrD:{tr_dice:.4f} | "
              f"VlL:{vl_loss:.4f} VlD:{vl_dice:.4f} VlIoU:{vl_iou:.4f}{saved}")

        if no_improve >= Config.EARLY_STOPPING_PATIENCE:
            print(f"\n  Early stopping at epoch {epoch}.")
            break

    total_time = time.time() - t_start

    # Test
    print(f"\n{'='*60}")
    print("  TEST EVALUATION")
    print(f"{'='*60}")

    ckpt = torch.load(model_path, map_location=Config.DEVICE, weights_only=False)
    model.load_state_dict(ckpt['model_state_dict'])

    te_loss, te_dice, te_iou, te_acc = validate(model, test_loader, loss_fn, Config.DEVICE)

    print(f"  Dice:     {te_dice:.4f}  ({te_dice*100:.1f}%)")
    print(f"  IoU:      {te_iou:.4f}  ({te_iou*100:.1f}%)")
    print(f"  Accuracy: {te_acc:.4f}  ({te_acc*100:.1f}%)")
    print(f"  Time:     {total_time/60:.1f} min")
    print(f"  Model:    {model_path}")

    # Save history
    hist_path = os.path.join(Config.MODEL_SAVE_DIR, 'training_history_v2.json')
    with open(hist_path, 'w') as f:
        json.dump({
            'version': 'v2', 'history': history,
            'test': {'dice': te_dice, 'iou': te_iou, 'accuracy': te_acc},
            'best_val_dice': best_val_dice,
            'training_time_min': round(total_time / 60, 1),
        }, f, indent=2)

    print(f"\n{'='*60}")
    print("  DONE!")
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
