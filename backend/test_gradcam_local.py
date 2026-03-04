import torch
import segmentation_models_pytorch as smp
import numpy as np
import cv2
import logging
import base64
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Mock Grad-CAM and Services to test logic
class MockGradCAM:
    def __init__(self, model):
        self.model = model
        self.gradients = None
        self.activations = None
        self.hooks = []
        
        # Try to find a layer
        encoder = model.encoder
        target = None
        for name in ['_conv_head', 'conv_head']:
            if hasattr(encoder, name):
                target = getattr(encoder, name)
                break
        
        if target:
            self.hooks.append(target.register_forward_hook(self._save_act))
            self.hooks.append(target.register_full_backward_hook(self._save_grad))
            logger.info(f"Hooked into {target.__class__.__name__}")
        else:
            logger.error("No target layer found")

    def _save_act(self, m, i, o): self.activations = o.detach()
    def _save_grad(self, m, gi, go): self.gradients = go[0].detach()

    def generate(self, x):
        self.model.eval()
        x.requires_grad_(True)
        out = self.model(x)
        score = out.sigmoid().sum()
        self.model.zero_grad()
        score.backward()
        
        if self.gradients is None: return None
        weights = self.gradients.mean(dim=(2,3), keepdim=True)
        cam = (weights * self.activations).sum(dim=1, keepdim=True)
        cam = torch.nn.functional.relu(cam)
        cam = cam.squeeze().cpu().numpy()
        if cam.max() > 0: cam = cam / cam.max()
        return (cam * 255).astype(np.uint8)

def test_pipeline():
    try:
        model = smp.UnetPlusPlus(encoder_name='efficientnet-b4', classes=1)
        # Load dummy weights or just run randomly
        logger.info("Model initialized")
        
        dummy_img = np.zeros((320, 320, 3), dtype=np.uint8)
        cv2.circle(dummy_img, (160, 160), 50, (255, 255, 255), -1)
        
        # Simple preprocess
        x = cv2.resize(dummy_img, (320, 320))
        x = x.transpose(2, 0, 1) / 255.0
        x = torch.from_numpy(x).float().unsqueeze(0)
        
        gcam = MockGradCAM(model)
        heatmap = gcam.generate(x)
        
        if heatmap is not None:
            logger.info(f"Heatmap generated! Shape: {heatmap.shape}, Max: {heatmap.max()}")
            _, buffer = cv2.imencode('.jpg', heatmap)
            b64 = base64.b64encode(buffer).decode('utf-8')
            logger.info(f"Base64 length: {len(b64)}")
        else:
            logger.error("Heatmap generation failed")
            
    except Exception as e:
        logger.exception(f"Test failed: {e}")

if __name__ == "__main__":
    test_pipeline()
