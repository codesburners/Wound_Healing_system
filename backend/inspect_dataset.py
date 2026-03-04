import cv2
import os
import numpy as np
import sys

base_path = r'c:\Users\gowth\Desktop\wound-healing-system\uploads\dataset'
img_dir = os.path.join(base_path, 'wound_main')
mask_dir = os.path.join(base_path, 'wound_mask')

print(f"Python version: {sys.version}")
print(f"Base path exists: {os.path.exists(base_path)}")
print(f"Image dir exists: {os.path.exists(img_dir)}")
print(f"Mask dir exists: {os.path.exists(mask_dir)}")

if os.path.exists(img_dir):
    print(f"Image dir files (first 5): {os.listdir(img_dir)[:5]}")

def inspect_sample(idx):
    img_name = f"wound_main-{idx:04d}.jpg"
    mask_name = f"wound_mask-{idx:04d}.jpg"
    img_path = os.path.join(img_dir, img_name)
    mask_path = os.path.join(mask_dir, mask_name)
    
    print(f"\nChecking Index {idx}:")
    print(f"  Image path: {img_path} (exists: {os.path.exists(img_path)})")
    print(f"  Mask path: {mask_path} (exists: {os.path.exists(mask_path)})")

    if not os.path.exists(img_path) or not os.path.exists(mask_path):
        return

    img = cv2.imread(img_path)
    mask = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
    
    if img is None:
        print(f"  Failed to read image {img_path}")
        return
    if mask is None:
        print(f"  Failed to read mask {mask_path}")
        return

    print(f"  Image - Shape: {img.shape}, Range: [{img.min()}, {img.max()}]")
    print(f"  Mask  - Shape: {mask.shape}, Range: [{mask.min()}, {mask.max()}]")
    
    unique = np.unique(mask)
    print(f"  Mask Unique Values: {unique}")

for i in range(1, 6):
    inspect_sample(i)
