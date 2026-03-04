import torch
import segmentation_models_pytorch as smp
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def inspect_model():
    try:
        model = smp.UnetPlusPlus(
            encoder_name='efficientnet-b4',
            encoder_weights=None,
            in_channels=3,
            classes=1,
            activation=None,
        )
        
        encoder = model.encoder
        print(f"Encoder type: {type(encoder)}")
        
        # Check for _blocks
        if hasattr(encoder, '_blocks'):
            print(f"Has _blocks: {len(encoder._blocks)}")
        else:
            print("Does not have _blocks")
            
        # List children
        print("\nEncoder Children:")
        for name, child in encoder.named_children():
            print(f"  {name}: {type(child)}")
            
        # Check for blocks (timm style)
        if hasattr(encoder, 'blocks'):
            print(f"\nHas blocks (timm style): {len(encoder.blocks)}")
            last_block = encoder.blocks[-1]
            print(f"  Last block type: {type(last_block)}")
            
        # Check for features (torchvision style)
        if hasattr(encoder, 'features'):
            print(f"\nHas features (torchvision style): {len(encoder.features)}")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    inspect_model()
