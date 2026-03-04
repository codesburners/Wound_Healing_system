"""
Grad-CAM Explainability Service
================================
Generates heatmaps showing which image regions influenced
the AI segmentation model's decisions.
"""

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from typing import Optional, Tuple
import base64
import logging

logger = logging.getLogger(__name__)


class GradCAM:
    """
    Gradient-weighted Class Activation Mapping for U-Net++.
    Hooks into the encoder's final block to capture activations
    and gradients, then produces a heatmap showing which regions
    drove the segmentation decision.
    """

    def __init__(self, model, target_layer=None):
        self.model = model
        self.gradients = None
        self.activations = None
        self.hooks = []

        # For U-Net++ with EfficientNet encoder, target the last encoder block
        if target_layer is None:
            target_layer = self._find_target_layer()

        if target_layer is not None:
            self.hooks.append(
                target_layer.register_forward_hook(self._save_activation)
            )
            self.hooks.append(
                target_layer.register_full_backward_hook(self._save_gradient)
            )
            logger.info(f"Grad-CAM hooked into: {target_layer.__class__.__name__}")
        else:
            logger.warning("Could not find target layer for Grad-CAM")

    def _find_target_layer(self):
        """Find the best layer for Grad-CAM features (prefers encoder for visual context)."""
        try:
            # For EfficientNet-B4 encoder in smp, the features are in the encoder
            if hasattr(self.model, 'encoder'):
                encoder = self.model.encoder
                
                # Preferred: Final stage features
                if hasattr(encoder, 'blocks'):
                    # EfficientNet has 'blocks', target the last one
                    logger.info("Grad-CAM: Targeting encoder.blocks[-1]")
                    return encoder.blocks[-1]
                
                # EfficientNet-B4 specifically
                if hasattr(encoder, '_blocks'):
                    logger.info("Grad-CAM: Targeting encoder._blocks[-1]")
                    return encoder._blocks[-1]

            # Decoder fallback (good for segmentation boundaries)
            if hasattr(self.model, 'decoder'):
                logger.info("Grad-CAM: Targeting decoder.blocks[-1]")
                return self.model.decoder.blocks[-1]

            # Last resort: segmentation_head
            if hasattr(self.model, 'segmentation_head'):
                logger.info("Grad-CAM: Targeting segmentation_head")
                return self.model.segmentation_head
            
            # Fallback: find any layer with Conv2d
            for module in reversed(list(self.model.modules())):
                if isinstance(module, torch.nn.Conv2d):
                    logger.info(f"Grad-CAM: Fallback targeting {module.__class__.__name__}")
                    return module
        except Exception as e:
            logger.warning(f"Target layer search failed: {e}")
        return None

    def _save_activation(self, module, input, output):
        self.activations = output.detach()

    def _save_gradient(self, module, grad_input, grad_output):
        self.gradients = grad_output[0].detach()

    def generate(self, input_tensor: torch.Tensor) -> Optional[np.ndarray]:
        """
        Generate Grad-CAM heatmap for the given input tensor.

        Args:
            input_tensor: Preprocessed image tensor [1, 3, H, W]

        Returns:
            Heatmap as numpy array [H, W] with values 0-255, or None on failure
        """
        if not self.hooks:
            return None

        try:
            self.model.eval()
            input_tensor.requires_grad_(True)

            # Forward pass
            output = self.model(input_tensor)

            # Use the mean of positive predictions as target
            target = output.sigmoid()
            target_score = target[target > 0.5].sum()

            if target_score.item() == 0:
                # No wound detected, use full output
                target_score = target.sum()

            # Backward pass
            self.model.zero_grad()
            target_score.backward(retain_graph=True)

            if self.gradients is None or self.activations is None:
                logger.warning("Grad-CAM: No gradients/activations captured")
                return None

            # Compute weights: global average pool of gradients
            weights = self.gradients.mean(dim=(2, 3), keepdim=True)  # [1, C, 1, 1]

            # Weighted combination of activation maps
            cam = (weights * self.activations).sum(dim=1, keepdim=True)  # [1, 1, H, W]
            cam = F.relu(cam)  # Only positive contributions

            # Normalize
            cam = cam.squeeze().cpu().numpy()
            if cam.max() > 0:
                cam = cam / cam.max()

            # Resize to input image size
            h, w = input_tensor.shape[2], input_tensor.shape[3]
            cam = cv2.resize(cam, (w, h))
            cam = (cam * 255).astype(np.uint8)

            return cam

        except Exception as e:
            logger.warning(f"Grad-CAM generation failed: {e}")
            return None

    def cleanup(self):
        """Remove hooks."""
        for hook in self.hooks:
            hook.remove()
        self.hooks = []


def create_heatmap_overlay(
    image_rgb: np.ndarray,
    heatmap: np.ndarray,
    alpha: float = 0.4,
    colormap: int = cv2.COLORMAP_JET,
) -> np.ndarray:
    """
    Overlay Grad-CAM heatmap on the original image.

    Returns:
        Blended RGB image with heatmap overlay
    """
    # Resize heatmap to match image
    h, w = image_rgb.shape[:2]
    heatmap_resized = cv2.resize(heatmap, (w, h))

    # Apply colormap (returns BGR)
    colored = cv2.applyColorMap(heatmap_resized, colormap)
    colored_rgb = cv2.cvtColor(colored, cv2.COLOR_BGR2RGB)

    # Blend
    overlay = cv2.addWeighted(image_rgb, 1 - alpha, colored_rgb, alpha, 0)
    return overlay


def heatmap_to_base64(heatmap_overlay: np.ndarray) -> str:
    """Encode heatmap overlay as base64 JPEG."""
    bgr = cv2.cvtColor(heatmap_overlay, cv2.COLOR_RGB2BGR)
    _, buffer = cv2.imencode('.jpg', bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return base64.b64encode(buffer).decode('utf-8')
