"""
AI Wound Segmentation Service
==============================
Loads the trained U-Net++ / EfficientNet-B4 model and provides
wound segmentation inference with TTA and post-processing.
"""

import cv2
import numpy as np
import torch
import segmentation_models_pytorch as smp
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
import logging
import base64

logger = logging.getLogger(__name__)

# Model configuration (must match training)
MODEL_CONFIG = {
    'arch': 'unetplusplus',
    'encoder_name': 'efficientnet-b4',
    'img_size': 320,
    'mean': np.array([0.485, 0.456, 0.406], dtype=np.float32),
    'std': np.array([0.229, 0.224, 0.225], dtype=np.float32),
}

MODEL_PATH = Path(__file__).parent.parent / 'models' / 'wound_segmentation_model.pth'


class WoundSegmentationService:
    """Singleton service for wound segmentation inference."""

    _instance = None
    _model = None
    _device = None

    @classmethod
    def get_instance(cls) -> 'WoundSegmentationService':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self._model = None
        self._loaded = False

    def _load_model(self):
        """Load model lazily on first use."""
        if self._loaded:
            return

        if not MODEL_PATH.exists():
            logger.error(f"Model not found at {MODEL_PATH}")
            raise FileNotFoundError(f"Segmentation model not found: {MODEL_PATH}")

        logger.info(f"Loading wound segmentation model from {MODEL_PATH}")

        # Build model architecture
        self._model = smp.UnetPlusPlus(
            encoder_name=MODEL_CONFIG['encoder_name'],
            encoder_weights=None,  # We load our own weights
            in_channels=3,
            classes=1,
            activation=None,
        )

        # Load checkpoint
        checkpoint = torch.load(str(MODEL_PATH), map_location=self._device, weights_only=False)
        self._model.load_state_dict(checkpoint['model_state_dict'])
        self._model.to(self._device)
        self._model.eval()

        self._loaded = True
        logger.info(f"Model loaded successfully on {self._device}")

    def _preprocess(self, image: np.ndarray) -> torch.Tensor:
        """Preprocess image for model input."""
        img = cv2.resize(image, (MODEL_CONFIG['img_size'], MODEL_CONFIG['img_size']))
        img = img.astype(np.float32) / 255.0
        img = (img - MODEL_CONFIG['mean']) / MODEL_CONFIG['std']
        tensor = torch.from_numpy(img.transpose(2, 0, 1)).unsqueeze(0).float()
        return tensor

    def _postprocess(self, mask: np.ndarray, original_size: Tuple[int, int]) -> np.ndarray:
        """Post-process predicted mask: resize, threshold, clean."""
        # Resize to original image size
        h, w = original_size
        mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR)

        # Threshold
        mask_bin = (mask > 0.5).astype(np.uint8) * 255

        # Morphological cleaning
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask_bin = cv2.morphologyEx(mask_bin, cv2.MORPH_CLOSE, kernel, iterations=2)
        mask_bin = cv2.morphologyEx(mask_bin, cv2.MORPH_OPEN, kernel, iterations=1)

        # Remove small noise (<100 pixels)
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask_bin, connectivity=8)
        for i in range(1, num_labels):
            if stats[i, cv2.CC_STAT_AREA] < 100:
                mask_bin[labels == i] = 0

        return mask_bin

    @torch.no_grad()
    def _predict_single(self, tensor: torch.Tensor) -> np.ndarray:
        """Run single forward pass."""
        out = self._model(tensor.to(self._device))
        return torch.sigmoid(out).cpu().numpy()[0, 0]

    @torch.no_grad()
    def _predict_tta(self, tensor: torch.Tensor) -> np.ndarray:
        """Run 4-orientation TTA for better accuracy."""
        preds = []
        for k in range(4):
            img_rot = torch.rot90(tensor, k, [2, 3])
            out = torch.sigmoid(self._model(img_rot.to(self._device)))
            out = torch.rot90(out, -k, [2, 3])
            preds.append(out.cpu().numpy()[0, 0])

        return np.mean(preds, axis=0)

    def segment(self, image: np.ndarray, use_tta: bool = True) -> Dict[str, Any]:
        """
        Segment wound in image.

        Args:
            image: RGB numpy array (H, W, 3)
            use_tta: Whether to use test-time augmentation

        Returns:
            Dictionary with:
                - mask: binary mask (H, W) uint8 [0, 255]
                - contours: list of wound boundary contours
                - wound_area_pixels: total wound area in pixels
                - wound_percentage: wound area as % of image
                - confidence: average prediction confidence
                - has_wound: whether wound was detected
        """
        self._load_model()

        original_h, original_w = image.shape[:2]

        # Preprocess
        tensor = self._preprocess(image)

        # Predict
        if use_tta:
            raw_mask = self._predict_tta(tensor)
        else:
            raw_mask = self._predict_single(tensor)

        # Confidence (average activation in predicted region)
        confidence = float(raw_mask[raw_mask > 0.3].mean()) if (raw_mask > 0.3).any() else 0.0

        # Post-process
        mask = self._postprocess(raw_mask, (original_h, original_w))

        # Extract contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contour_list = [c.squeeze().tolist() for c in contours if len(c) >= 3]

        # Calculate area
        wound_pixels = int(mask.sum() / 255)
        total_pixels = original_h * original_w
        wound_percentage = (wound_pixels / total_pixels) * 100

        return {
            'mask': mask,
            'contours': contour_list,
            'wound_area_pixels': wound_pixels,
            'wound_percentage': round(wound_percentage, 2),
            'confidence': round(confidence, 4),
            'has_wound': wound_pixels > 50,
        }

    def segment_from_path(self, image_path: str, use_tta: bool = True) -> Dict[str, Any]:
        """Segment wound from image file path."""
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"Could not read image: {image_path}")
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        return self.segment(image, use_tta)

    def create_overlay(self, image: np.ndarray, mask: np.ndarray,
                       color: Tuple[int, int, int] = (0, 255, 0),
                       alpha: float = 0.4) -> np.ndarray:
        """Create visualization overlay of segmentation on original image."""
        overlay = image.copy()
        wound_region = mask > 0

        # Fill wound region with color
        overlay[wound_region] = (
            np.array(color) * alpha + overlay[wound_region] * (1 - alpha)
        ).astype(np.uint8)

        # Draw contour border
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(overlay, contours, -1, color, 2)

        return overlay

    def mask_to_base64(self, mask: np.ndarray) -> str:
        """Convert mask to base64 PNG for API response."""
        _, buffer = cv2.imencode('.png', mask)
        return base64.b64encode(buffer).decode('utf-8')

    def overlay_to_base64(self, overlay: np.ndarray) -> str:
        """Convert overlay image to base64 JPEG for API response."""
        overlay_bgr = cv2.cvtColor(overlay, cv2.COLOR_RGB2BGR)
        _, buffer = cv2.imencode('.jpg', overlay_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
        return base64.b64encode(buffer).decode('utf-8')
