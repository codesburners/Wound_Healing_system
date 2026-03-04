"""
Wound Segmentation Model Training Script
=========================================
Trains a U-Net model with ResNet34 backbone for wound segmentation.
Uses only OpenCV + PyTorch (no albumentations dependency).
"""

import os
import sys
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
import segmentation_models_pytorch as smp
from tqdm import tqdm
import time
import json
import random


# ============================================================
# CONFIGURATION - Tuning Parameters
# ============================================================
class Config:
    # Paths
    BASE_PATH = r'c:\Users\gowth\Desktop\wound-healing-system\uploads\dataset'
    IMG_DIR = os.path.join(BASE_PATH, 'wound_main')
    MASK_DIR = os.path.join(BASE_PATH, 'wound_mask')
    MODEL_SAVE_DIR = r'c:\Users\gowth\Desktop\wound-healing-system\backend\app\models'
    MODEL_NAME = 'wound_segmentation_model.pth'

    # Image
    IMG_SIZE = 224
    MASK_THRESHOLD = 127  # Binarization threshold

    # Model
    ENCODER_NAME = 'resnet34'
    ENCODER_WEIGHTS = 'imagenet'

    # Training
    BATCH_SIZE = 8
    EPOCHS = 25
    LEARNING_RATE = 1e-4
    WEIGHT_DECAY = 1e-5

    # LR Scheduler
    LR_PATIENCE = 5
    LR_FACTOR = 0.5
    LR_MIN = 1e-7

    # Data Split
    TRAIN_RATIO = 0.8
    VAL_RATIO = 0.1
    TEST_RATIO = 0.1

    # Early Stopping
    EARLY_STOPPING_PATIENCE = 10

    # Device
    DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
    NUM_WORKERS = 0
    SEED = 42


# ============================================================
# DATA AUGMENTATION (pure OpenCV + numpy)
# ============================================================
def augment_image_and_mask(image, mask):
    """Apply random augmentations to both image and mask consistently."""
    # Random horizontal flip
    if random.random() > 0.5:
        image = cv2.flip(image, 1)
        mask = cv2.flip(mask, 1)

    # Random vertical flip
    if random.random() > 0.5:
        image = cv2.flip(image, 0)
        mask = cv2.flip(mask, 0)

    # Random rotation (0, 90, 180, 270)
    k = random.randint(0, 3)
    if k > 0:
        image = np.rot90(image, k).copy()
        mask = np.rot90(mask, k).copy()

    # Random brightness/contrast (image only)
    if random.random() > 0.5:
        alpha = 1.0 + random.uniform(-0.2, 0.2)  # contrast
        beta = random.uniform(-25, 25)             # brightness
        image = np.clip(alpha * image + beta, 0, 255).astype(np.uint8)

    return image, mask


# ============================================================
# DATASET
# ============================================================
class WoundDataset(Dataset):
    # ImageNet normalization
    MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    def __init__(self, img_dir, mask_dir, image_list, augment=False):
        self.img_dir = img_dir
        self.mask_dir = mask_dir
        self.images = image_list
        self.augment = augment

    def __len__(self):
        return len(self.images)

    def __getitem__(self, idx):
        img_name = self.images[idx]
        mask_name = img_name.replace("wound_main", "wound_mask")

        # Load image (BGR -> RGB)
        image = cv2.imread(os.path.join(self.img_dir, img_name))
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        image = cv2.resize(image, (Config.IMG_SIZE, Config.IMG_SIZE))

        # Load mask (grayscale) and binarize
        mask = cv2.imread(os.path.join(self.mask_dir, mask_name), cv2.IMREAD_GRAYSCALE)
        mask = cv2.resize(mask, (Config.IMG_SIZE, Config.IMG_SIZE))
        mask = (mask > Config.MASK_THRESHOLD).astype(np.float32)

        # Augment
        if self.augment:
            image, mask = augment_image_and_mask(image, mask)

        # Normalize image: [0,255] -> [0,1] -> normalize
        image = image.astype(np.float32) / 255.0
        image = (image - self.MEAN) / self.STD

        # Convert to tensors: (H, W, C) -> (C, H, W)
        image = torch.from_numpy(image.transpose(2, 0, 1)).float()
        mask = torch.from_numpy(mask).unsqueeze(0).float()

        return image, mask


# ============================================================
# METRICS
# ============================================================
def dice_coefficient(pred, target, threshold=0.5):
    pred = (torch.sigmoid(pred) > threshold).float()
    intersection = (pred * target).sum()
    return (2.0 * intersection + 1e-7) / (pred.sum() + target.sum() + 1e-7)


def iou_score(pred, target, threshold=0.5):
    pred = (torch.sigmoid(pred) > threshold).float()
    intersection = (pred * target).sum()
    union = pred.sum() + target.sum() - intersection
    return (intersection + 1e-7) / (union + 1e-7)


def pixel_accuracy(pred, target, threshold=0.5):
    pred = (torch.sigmoid(pred) > threshold).float()
    correct = (pred == target).float().sum()
    return correct / target.numel()


# ============================================================
# TRAINING & VALIDATION
# ============================================================
def train_one_epoch(model, loader, optimizer, loss_fn, device):
    model.train()
    total_loss, total_dice, total_iou = 0, 0, 0

    pbar = tqdm(loader, desc="  Train", leave=False)
    for images, masks in pbar:
        images, masks = images.to(device), masks.to(device)
        outputs = model(images)
        loss = loss_fn(outputs, masks)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        total_loss += loss.item()
        total_dice += dice_coefficient(outputs, masks).item()
        total_iou += iou_score(outputs, masks).item()
        pbar.set_postfix(loss=f"{loss.item():.4f}")

    n = len(loader)
    return total_loss / n, total_dice / n, total_iou / n


@torch.no_grad()
def validate(model, loader, loss_fn, device):
    model.eval()
    total_loss, total_dice, total_iou, total_acc = 0, 0, 0, 0

    for images, masks in tqdm(loader, desc="  Valid", leave=False):
        images, masks = images.to(device), masks.to(device)
        outputs = model(images)
        loss = loss_fn(outputs, masks)

        total_loss += loss.item()
        total_dice += dice_coefficient(outputs, masks).item()
        total_iou += iou_score(outputs, masks).item()
        total_acc += pixel_accuracy(outputs, masks).item()

    n = len(loader)
    return total_loss / n, total_dice / n, total_iou / n, total_acc / n


# ============================================================
# MAIN
# ============================================================
def main():
    print("=" * 60)
    print("  WOUND SEGMENTATION MODEL TRAINING")
    print("=" * 60)
    print(f"  Device:        {Config.DEVICE}")
    print(f"  Image Size:    {Config.IMG_SIZE}x{Config.IMG_SIZE}")
    print(f"  Encoder:       {Config.ENCODER_NAME}")
    print(f"  Batch Size:    {Config.BATCH_SIZE}")
    print(f"  Epochs:        {Config.EPOCHS}")
    print(f"  Learning Rate: {Config.LEARNING_RATE}")
    print("=" * 60)

    # Seed
    torch.manual_seed(Config.SEED)
    np.random.seed(Config.SEED)
    random.seed(Config.SEED)

    # --- Validate dataset ---
    all_images = sorted([f for f in os.listdir(Config.IMG_DIR) if f.endswith('.jpg')])
    all_masks_set = set(os.listdir(Config.MASK_DIR))

    valid_images = [img for img in all_images
                    if img.replace("wound_main", "wound_mask") in all_masks_set]

    print(f"\n  Total images:  {len(all_images)}")
    print(f"  Valid pairs:   {len(valid_images)}")

    if not valid_images:
        print("ERROR: No valid image-mask pairs!")
        return

    # --- Split ---
    random.shuffle(valid_images)
    n = len(valid_images)
    n_train = int(n * Config.TRAIN_RATIO)
    n_val = int(n * Config.VAL_RATIO)

    train_imgs = valid_images[:n_train]
    val_imgs = valid_images[n_train:n_train + n_val]
    test_imgs = valid_images[n_train + n_val:]

    print(f"  Train/Val/Test: {len(train_imgs)}/{len(val_imgs)}/{len(test_imgs)}")

    # --- Dataloaders ---
    train_ds = WoundDataset(Config.IMG_DIR, Config.MASK_DIR, train_imgs, augment=True)
    val_ds = WoundDataset(Config.IMG_DIR, Config.MASK_DIR, val_imgs, augment=False)
    test_ds = WoundDataset(Config.IMG_DIR, Config.MASK_DIR, test_imgs, augment=False)

    train_loader = DataLoader(train_ds, batch_size=Config.BATCH_SIZE, shuffle=True, num_workers=Config.NUM_WORKERS)
    val_loader = DataLoader(val_ds, batch_size=Config.BATCH_SIZE, shuffle=False, num_workers=Config.NUM_WORKERS)
    test_loader = DataLoader(test_ds, batch_size=Config.BATCH_SIZE, shuffle=False, num_workers=Config.NUM_WORKERS)

    # --- Model ---
    model = smp.Unet(
        encoder_name=Config.ENCODER_NAME,
        encoder_weights=Config.ENCODER_WEIGHTS,
        in_channels=3,
        classes=1,
        activation=None,
    ).to(Config.DEVICE)

    params = sum(p.numel() for p in model.parameters())
    print(f"  Parameters:    {params:,}")

    # --- Loss & Optimizer ---
    dice_loss = smp.losses.DiceLoss(mode='binary', from_logits=True)
    bce_loss = nn.BCEWithLogitsLoss()
    combined_loss = lambda p, t: dice_loss(p, t) + bce_loss(p, t)

    optimizer = torch.optim.Adam(model.parameters(), lr=Config.LEARNING_RATE, weight_decay=Config.WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode='min', patience=Config.LR_PATIENCE,
        factor=Config.LR_FACTOR, min_lr=Config.LR_MIN
    )

    # --- Train ---
    os.makedirs(Config.MODEL_SAVE_DIR, exist_ok=True)
    model_path = os.path.join(Config.MODEL_SAVE_DIR, Config.MODEL_NAME)

    best_val_dice = 0
    no_improve = 0
    history = []

    print(f"\n{'='*60}")
    print("  STARTING TRAINING")
    print(f"{'='*60}\n")

    start = time.time()

    for epoch in range(1, Config.EPOCHS + 1):
        t0 = time.time()
        lr = optimizer.param_groups[0]['lr']

        tr_loss, tr_dice, tr_iou = train_one_epoch(model, train_loader, optimizer, combined_loss, Config.DEVICE)
        vl_loss, vl_dice, vl_iou, vl_acc = validate(model, val_loader, combined_loss, Config.DEVICE)

        scheduler.step(vl_loss)
        dt = time.time() - t0

        history.append({
            'epoch': epoch, 'lr': lr,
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
                'val_dice': vl_dice,
                'val_iou': vl_iou,
                'config': {
                    'encoder_name': Config.ENCODER_NAME,
                    'img_size': Config.IMG_SIZE,
                }
            }, model_path)
            saved = " *SAVED*"
        else:
            no_improve += 1

        print(f"Epoch {epoch:02d}/{Config.EPOCHS} ({dt:.0f}s) | "
              f"TrLoss:{tr_loss:.4f} TrDice:{tr_dice:.4f} | "
              f"VlLoss:{vl_loss:.4f} VlDice:{vl_dice:.4f} VlIoU:{vl_iou:.4f} VlAcc:{vl_acc:.4f}{saved}")

        if no_improve >= Config.EARLY_STOPPING_PATIENCE:
            print(f"\n  Early stopping at epoch {epoch}.")
            break

    total_time = time.time() - start

    # --- Test ---
    print(f"\n{'='*60}")
    print("  TEST EVALUATION")
    print(f"{'='*60}")

    ckpt = torch.load(model_path, map_location=Config.DEVICE, weights_only=False)
    model.load_state_dict(ckpt['model_state_dict'])

    te_loss, te_dice, te_iou, te_acc = validate(model, test_loader, combined_loss, Config.DEVICE)

    print(f"  Test Dice:     {te_dice:.4f}  ({te_dice*100:.1f}%)")
    print(f"  Test IoU:      {te_iou:.4f}  ({te_iou*100:.1f}%)")
    print(f"  Test Accuracy: {te_acc:.4f}  ({te_acc*100:.1f}%)")
    print(f"  Total Time:    {total_time/60:.1f} min")
    print(f"  Model saved:   {model_path}")

    # Save history
    hist_path = os.path.join(Config.MODEL_SAVE_DIR, 'training_history.json')
    result = {
        'history': history,
        'test': {'dice': te_dice, 'iou': te_iou, 'accuracy': te_acc},
        'best_val_dice': best_val_dice,
        'training_time_min': round(total_time / 60, 1),
    }
    with open(hist_path, 'w') as f:
        json.dump(result, f, indent=2)

    print(f"\n{'='*60}")
    print("  DONE!")
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
