"""
Image upload and processing API endpoints
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.image_processing import ImageProcessor
from app.schemas import ImageUploadResponse, MarkerDetectionResult
import os
import uuid
import logging
from datetime import datetime
from pathlib import Path

router = APIRouter()
logger = logging.getLogger(__name__)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


@router.post("/upload")
async def upload_image(
    file: UploadFile = File(...),
    auto_segment: bool = True,
    db: Session = Depends(get_db)
):
    """
    Upload a wound image for processing.

    If auto_segment=True (default), automatically runs AI segmentation
    and returns wound detection results alongside the upload response.
    """
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image (PNG/JPEG)")

    # Generate unique filename
    file_ext = Path(file.filename).suffix if file.filename else ".jpg"
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    file_path = UPLOAD_DIR / unique_filename

    # Save file
    try:
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")

    # Process image for marker detection
    try:
        processing_result = ImageProcessor.process_image_for_measurement(str(file_path))
    except Exception as e:
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=500, detail=f"Image processing failed: {str(e)}")

    # Build response
    response = {
        "image_id": 0,
        "filename": unique_filename,
        "image_url": f"/uploads/{unique_filename}",
        "uploaded_at": datetime.now().isoformat(),
        "marker_detected": processing_result.get("marker_detected", False),
        "pixel_to_mm_ratio": processing_result.get("pixel_to_mm_ratio"),
    }

    # Auto-segment with AI
    if auto_segment:
        try:
            from app.services.ai_service import WoundSegmentationService
            service = WoundSegmentationService.get_instance()
            seg_result = service.segment_from_path(str(file_path), use_tta=True)

            import cv2
            image_rgb = cv2.cvtColor(cv2.imread(str(file_path)), cv2.COLOR_BGR2RGB)
            overlay = service.create_overlay(image_rgb, seg_result['mask'])

            response["segmentation"] = {
                "has_wound": seg_result['has_wound'],
                "wound_area_pixels": seg_result['wound_area_pixels'],
                "wound_percentage": seg_result['wound_percentage'],
                "confidence": seg_result['confidence'],
                "contours": seg_result['contours'],
                "mask_base64": service.mask_to_base64(seg_result['mask']),
                "overlay_base64": service.overlay_to_base64(overlay),
            }
        except Exception as e:
            logger.warning(f"Auto-segmentation failed: {e}")
            response["segmentation"] = {
                "has_wound": False,
                "error": str(e),
            }

    return response


@router.post("/{image_id}/detect-marker", response_model=MarkerDetectionResult)
async def detect_marker(image_id: str):
    """
    Detect reference marker in uploaded image.
    """
    image_path = UPLOAD_DIR / image_id
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Image not found")

    try:
        processor = ImageProcessor()
        result = processor.process_image_for_measurement(str(image_path))

        return MarkerDetectionResult(
            marker_detected=result["marker_detected"],
            pixel_to_mm_ratio=result.get("pixel_to_mm_ratio"),
            marker_corners=result.get("marker_corners"),
            perspective_matrix=result.get("perspective_matrix"),
            confidence=result.get("confidence")
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Marker detection failed: {str(e)}")

