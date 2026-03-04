"""
AI Segmentation API endpoints
Full pipeline: Segmentation → Features → Risk → Grad-CAM
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Query, Depends
from fastapi.responses import JSONResponse
from app.services.ai_service import WoundSegmentationService
from app.services.feature_engine import FeatureEngine
from app.services.risk_predictor import HealingRiskPredictor
from app.services.gradcam import GradCAM, create_heatmap_overlay, heatmap_to_base64
from app.schemas import SegmentationResponse
from pathlib import Path
import cv2
import numpy as np
import torch
import logging
import os
from typing import Optional
from sqlalchemy.orm import Session
from app.database import get_db
from app import models

logger = logging.getLogger(__name__)

router = APIRouter()

UPLOAD_DIR = Path("uploads")


def _run_full_analysis(
    image_rgb: np.ndarray, 
    use_tta: bool = True, 
    db: Optional[Session] = None, 
    session_id: Optional[int] = None,
    pixel_to_mm_ratio: Optional[float] = None,
    marker_confidence: float = 1.0,
    perspective_deviation: float = 0.0
) -> dict:
    """
    Run complete diagnostic pipeline: 
    segment → stability → features → risk → longitudinal deviation → grad-cam.
    """
    service = WoundSegmentationService.get_instance()

    calibration_method = "manual" if pixel_to_mm_ratio is not None else "automated"
    calibration_error = None

    # Step 0: Novelty #5 - Automated Calibration (Marker Detection)
    from app.services.image_processing import ImageProcessor
    if pixel_to_mm_ratio is None:
        try:
            proc_res = ImageProcessor().process_image_for_measurement_array(image_rgb)
            pixel_to_mm_ratio = proc_res.get("pixel_to_mm_ratio")
            marker_confidence = proc_res.get("confidence", 1.0)
            perspective_deviation = proc_res.get("perspective_deviation", 0.0)
            if pixel_to_mm_ratio:
                logger.info(f"Auto-Calibration: Detected marker with ratio {pixel_to_mm_ratio:.4f}")
            else:
                calibration_method = "none"
                calibration_error = "Reference marker not detected"
        except Exception as e:
            logger.warning(f"Auto-calibration failed: {e}")
            calibration_method = "none"
            calibration_error = str(e)

    # Step 1: Segment
    result = service.segment(image_rgb, use_tta=use_tta)

    # Step 3: Novelty - Stability Weighted Measurement
    from app.services.stability_engine import StabilityEngine
    history = []
    first_analysis = None
    expected_area = None
    deviation_pct = None

    if db and session_id:
        prev_analyses = db.query(models.WoundAnalysis).filter(
            models.WoundAnalysis.session_id == session_id
        ).order_by(models.WoundAnalysis.analyzed_at.asc()).all()
        # History for risk engine (recent first for persistence)
        history = [{"area_mm2": a.final_area_mm2, "risk_tier": a.risk_tier} for a in reversed(prev_analyses)]
        # Earliest measurement for healing curve baseline
        first_analysis = prev_analyses[0] if prev_analyses else None

    raw_area_mm2 = None
    final_area_mm2 = None
    stability_weight = 1.0
    
    # Calculate raw area
    if result['wound_area_pixels'] > 0:
        if pixel_to_mm_ratio:
            # Calibrated measurement
            raw_area_mm2 = result['wound_area_pixels'] * (pixel_to_mm_ratio ** 2)
        else:
            # Fallback: estimate using standard clinical photo distance assumption
            # Typical phone camera at ~30cm: ~0.1 mm/px for a 12MP image
            # This gives a rough but useful estimate
            img_diag_px = np.sqrt(image_rgb.shape[0]**2 + image_rgb.shape[1]**2)
            # Assume the image diagonal represents ~300mm (30cm field of view)
            estimated_ratio = 300.0 / img_diag_px
            raw_area_mm2 = result['wound_area_pixels'] * (estimated_ratio ** 2)
            pixel_to_mm_ratio = estimated_ratio
            calibration_method = "estimated"
            calibration_error = "No marker detected - using estimated scale"
            logger.info(f"Estimated pixel ratio: {estimated_ratio:.4f} mm/px")

    # Always assess stability (use ratio-independent factors if missing)
    stability_res = StabilityEngine.assess_measurement(
        raw_area_mm2 or 0.0, 
        history, 
        marker_confidence=marker_confidence if pixel_to_mm_ratio else 0.0,
        perspective_deviation=perspective_deviation
    )
    stability_weight = stability_res["stability_weight"]
    
    if raw_area_mm2:
        final_area_mm2 = raw_area_mm2 * stability_weight
        logger.info(f"Stability-Weighted Area: {final_area_mm2:.2f}mm2 (Weight: {stability_weight:.2f})")
    else:
        logger.info(f"Stability Assessment (No Area): Weight {stability_weight:.2f}")

    # Step 4-6 only if wound detected
    biomarkers = None
    risk_prediction = None
    gradcam_b64 = None
    overlay_base64 = None
    overlay_base64 = None

    if result['has_wound']:
        # Step 4: Extract biomarkers
        mask = result['mask']
        try:
            # Extract ratio for mm2 conversions
            pixel_ratio = None
            if 'pixel_to_mm_ratio' in locals() and pixel_to_mm_ratio:
                pixel_ratio = float(pixel_to_mm_ratio)
            
            biomarkers = FeatureEngine.extract_all(image_rgb, mask, pixel_to_mm=pixel_ratio)
        except Exception as e:
            logger.error(f"Feature extraction failed: {str(e)}")

        # Visual Overlays
        try:
            # Generate overlay for frontend visibility
            overlay = image_rgb.copy()
            # Convert contours to numpy arrays if they're lists (fixes OpenCV type mismatch)
            raw_contours = result.get('contours', [])
            np_contours = [np.array(c, dtype=np.int32) if not isinstance(c, np.ndarray) else c for c in raw_contours]
            if np_contours:
                cv2.drawContours(overlay, np_contours, -1, (0, 255, 0), 2)
            overlay_base64 = service.mask_to_base64(overlay)
        except Exception as e:
            logger.warning(f"Overlay generation failed: {e}")

        # Step 5: Novelty - Longitudinal Deviation & Risk
        from app.services.risk_engine import RiskEngine, HealingCurveModel
        
        # Area-based deviation (Prognostic Tracking)
        if final_area_mm2 is not None and first_analysis and first_analysis.final_area_mm2:
            from datetime import datetime
            now = datetime.now()
            # Calculate actual days since the very first measurement
            delta = now - first_analysis.analyzed_at.replace(tzinfo=None)
            days_since = max(0.1, delta.total_seconds() / 86400.0) # at least 0.1 days to avoid div zero
            
            expected_area = HealingCurveModel.predict_area(first_analysis.final_area_mm2, days_since)
            deviation_pct = abs((final_area_mm2 - expected_area) / expected_area) * 100 if expected_area > 0 else 0
            logger.info(f"Healing Track: {days_since:.2f} days since start. Expected: {expected_area:.1f}, Actual: {final_area_mm2:.1f}")
        
        try:
            # Step 5.1: Area-based risk from engine (Contextual)
            risk_score_area, _, explanation_area = RiskEngine.calculate_risk_score(
                final_area_mm2 or 0.0,
                expected_area or final_area_mm2 or 0.0,
                stability_weight,
                history=history
            )
            
            # 1. Calculate Biomarker Risk (Tissue Quality - Clinical Truth)
            biomarker_risk = 0.1
            granulation = 0
            necrosis = 0
            slough = 0
            inflammation = 0
            if biomarkers:
                color = biomarkers.get("color_biomarkers", {})
                necrosis = color.get("necrosis_pct", 0)
                inflammation = color.get("inflammation_score", 0)
                slough = color.get("infection_pct", 0)
                granulation = color.get("granulation_pct", 0)
                
                # 🚨 CLINICAL RULE: Any necrosis > 10% or slough > 25% is HIGH RISK
                if necrosis > 10 or slough > 25:
                    biomarker_risk = 0.75 + (necrosis / 400.0)
                elif necrosis > 5 or slough > 10:
                    biomarker_risk = 0.45 + (necrosis / 200.0)
                else:
                    biomarker_risk = max(biomarker_risk, 
                        (necrosis/100) * 0.8 + (slough/100) * 0.6 + (inflammation * 0.3))

            # 🩺 REFINED SYNTHESIS: Tissue viability is the TRUTH.
            # Especially with "Estimated Scale", area changes are often noisy.
            
            if granulation > 60:
                # 🟢 HEALING: High granulation = healthy. 
                # Cap risk regardless of area "deviation" (which might be scale noise).
                risk_score = min(biomarker_risk, 0.3)
                explanation = f"Healthy healing track ({granulation:.1f}% granulation tissue)"
            elif granulation > 30:
                # 🟡 STABLE: Mix tissue and area risk gently.
                risk_score = max(biomarker_risk, risk_score_area * 0.4)
                explanation = "Stable track - balanced tissue/area assessment"
            else:
                # 🔴 AT RISK: Low granulation. Area deviation is now very significant.
                risk_score = max(biomarker_risk, risk_score_area)
                explanation = explanation_area
            
            # Final Clamping & Tiering
            risk_score = min(1.0, risk_score)
            if risk_score > 0.7: risk_tier = "High Risk"
            elif risk_score > 0.35: risk_tier = "Deviating"
            else: risk_tier = "On Track"

            # 2. Generate Recommendations (Prioritized by risk)
            recommendations = []
            if biomarkers:
                color = biomarkers.get("color_biomarkers", {})
                if color.get("necrosis_pct", 0) > 10:
                    recommendations.append("High necrotic tissue detected - consider debridement")
                if color.get("infection_pct", 0) > 15:
                    recommendations.append("Potential infection (slough) detected - clinical consultation recommended")
                if color.get("inflammation_score", 0) > 0.8:
                    recommendations.append("Significant inflammation - monitor for signs of infection")
            
            # Only add standard care if not high risk
            if risk_score < 0.7:
                recommendations.append("Continue standard wound care")
            elif not recommendations:
                recommendations.append("Clinical consultation recommended for high-risk assessment")

            risk_prediction = {
                "risk_score": float(min(1.0, risk_score)),
                "risk_tier": risk_tier,
                "risk_label": risk_tier,
                "explanation": explanation,
                "top_risk_factors": ["Tissue Necrosis" if (biomarkers and biomarkers.get("color_biomarkers",{}).get("necrosis_pct",0) > 10) else "Optimal Healing"],
                "recommendations": recommendations
            }
        except Exception as e:
            logger.warning(f"Risk prediction failed: {e}")

        # Step 6: Grad-CAM heatmap (UNTOUCHED)
        try:
            model = service._model
            if model is not None:
                gradcam = GradCAM(model)
                if gradcam.hooks:
                    input_tensor = service._preprocess(image_rgb).to(service._device)
                    heatmap = gradcam.generate(input_tensor)
                    gradcam.cleanup()
                    if heatmap is not None:
                        heatmap_overlay = create_heatmap_overlay(image_rgb, heatmap)
                        gradcam_b64 = heatmap_to_base64(heatmap_overlay)
        except Exception as e:
            logger.error(f"Grad-CAM failed: {str(e)}")

    # Build final analysis dictionary
    analysis_dict = {
        "id": f"anl_{os.urandom(4).hex()}",
        "result": result,
        "has_wound": result['has_wound'],
        "wound_area_pixels": float(result.get('wound_area_pixels', 0) or 0),
        "final_area_mm2": final_area_mm2,
        "perimeter_pixels": float(biomarkers['morphological'].get('perimeter_px', 0)) if biomarkers else 0.0,
        "solidity": float(biomarkers['morphological'].get('solidity', 0.0)) if biomarkers else 0.0,
        "stability_weight": float(stability_weight or 1.0),
        "expected_area_mm2": expected_area if 'expected_area' in locals() else None,
        "deviation_percentage": float(deviation_pct or 0.0) if 'deviation_pct' in locals() else 0.0,
        "biomarkers": biomarkers,
        "risk_prediction": risk_prediction,
        "overlay_base64": overlay_base64,
        "gradcam_base64": gradcam_b64,
        "calibration_method": calibration_method,
        "calibration_error": calibration_error,
        "mask_base64": service.mask_to_base64(result['mask']),
        "confidence": result['confidence'],
        "contours": result['contours'],
        "wound_percentage": result['wound_percentage'],
        "image_width": image_rgb.shape[1],
        "image_height": image_rgb.shape[0]
    }
    return analysis_dict


def _build_response(analysis: dict, image_rgb: np.ndarray) -> SegmentationResponse:
    """Build SegmentationResponse from analysis dict."""
    return SegmentationResponse(
        has_wound=analysis['has_wound'],
        wound_area_pixels=int(analysis['wound_area_pixels']),
        wound_percentage=analysis['wound_percentage'],
        confidence=analysis['confidence'],
        contours=analysis['contours'],
        mask_base64=analysis['mask_base64'],
        overlay_base64=analysis['overlay_base64'],
        image_width=analysis['image_width'],
        image_height=analysis['image_height'],
        biomarkers=analysis['biomarkers'],
        risk_prediction=analysis['risk_prediction'],
        gradcam_base64=analysis['gradcam_base64'],
        normalized_image_base64=analysis['biomarkers'].get('normalized_image_base64') if analysis.get('biomarkers') else None,
        # Novel metrics
        stability_weight=analysis.get('stability_weight'),
        expected_area_mm2=analysis.get('expected_area_mm2'),
        deviation_percentage=analysis.get('deviation_percentage'),
        final_area_mm2=analysis.get('final_area_mm2'),
        perimeter_pixels=analysis.get('perimeter_pixels'),
        solidity=analysis.get('solidity'),
        calibration_method=analysis.get('calibration_method'),
        calibration_error=analysis.get('calibration_error')
    )


def _save_to_db(db: Session, analysis: dict, session_id: int):
    """Save AI analysis result to database."""
    result = analysis["result"]
    risk = analysis["risk_prediction"] or {}
    
    db_analysis = models.WoundAnalysis(
        session_id=session_id,
        has_wound=result['has_wound'],
        wound_area_pixels=result['wound_area_pixels'],
        wound_percentage=result['wound_percentage'],
        confidence=result['confidence'],
        biomarkers=analysis['biomarkers'],
        stability_weight=analysis.get('stability_weight'),
        expected_area_mm2=analysis.get('expected_area_mm2'),
        deviation_percentage=analysis.get('deviation_percentage'),
        final_area_mm2=analysis.get('final_area_mm2'),
        perimeter_pixels=analysis.get('perimeter_pixels'),
        solidity=analysis.get('solidity'),
        calibration_method=analysis.get('calibration_method'),
        calibration_error=analysis.get('calibration_error'),
        risk_score=risk.get('risk_score'),
        risk_tier=risk.get('risk_tier'),
        risk_label=risk.get('risk_label'),
        risk_factors=risk.get('top_risk_factors'),
        recommendations=risk.get('recommendations')
    )
    
    db.add(db_analysis)
    db.commit()
    db.refresh(db_analysis)
    return db_analysis


@router.get("/diagnose")
async def diagnose_pipeline():
    """Diagnostic endpoint to verify AI pipeline health."""
    try:
        # Create a blank 320x320 image
        dummy_img = np.zeros((320, 320, 3), dtype=np.uint8)
        # Add a white circle to simulate a wound
        cv2.circle(dummy_img, (160, 160), 50, (255, 255, 255), -1)
        
        analysis = _run_full_analysis(dummy_img)
        
        return {
            "status": "ok",
            "has_wound": analysis["result"]["has_wound"],
            "biomarkers_present": analysis["biomarkers"] is not None,
            "gradcam_len": len(analysis["gradcam_base64"]) if analysis["gradcam_base64"] else 0,
            "has_gradcam": analysis["gradcam_base64"] is not None,
            "calibration_method": analysis.get("calibration_method"),
            "calibration_error": analysis.get("calibration_error")
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@router.post("/segment", response_model=SegmentationResponse)
async def segment_wound(
    file: UploadFile = File(...),
    use_tta: bool = Query(True, description="Use TTA for higher accuracy"),
    session_id: Optional[int] = Query(None, description="Session ID to link analysis"),
    pixel_to_mm_ratio: Optional[float] = Query(None),
    marker_confidence: float = Query(1.0),
    perspective_deviation: float = Query(0.0),
    db: Session = Depends(get_db)
):
    """Full wound analysis: Segmentation → Stability → Risk → Grad-CAM"""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        image_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if image_bgr is None:
            raise HTTPException(status_code=400, detail="Could not decode image")

        image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        analysis = _run_full_analysis(
            image_rgb, 
            use_tta=use_tta, 
            db=db, 
            session_id=session_id,
            pixel_to_mm_ratio=pixel_to_mm_ratio,
            marker_confidence=marker_confidence,
            perspective_deviation=perspective_deviation
        )
        
        # Phase 3: DB Persistence
        if session_id:
            try:
                _save_to_db(db, analysis, session_id)
                logger.info(f"Saved analysis to session {session_id}")
            except Exception as e:
                logger.warning(f"Failed to save analysis: {e}")

        return _build_response(analysis, image_rgb)

    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=f"Model not available: {str(e)}")
    except Exception as e:
        logger.exception("Segmentation failed")
        raise HTTPException(status_code=500, detail=f"Segmentation failed: {str(e)}")


@router.post("/segment-by-path")
async def segment_by_path(
    image_path: str,
    session_id: Optional[int] = Query(None),
    db: Session = Depends(get_db)
):
    """Segment wound from an existing file path."""
    full_path = UPLOAD_DIR / image_path
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="Image not found")

    try:
        image_rgb = cv2.cvtColor(cv2.imread(str(full_path)), cv2.COLOR_BGR2RGB)
        analysis = _run_full_analysis(image_rgb, use_tta=True)
        
        # Phase 3: DB Persistence
        if session_id:
            _save_to_db(db, analysis, session_id)
            
        return _build_response(analysis, image_rgb)
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=f"Model not available: {str(e)}")
    except Exception as e:
        logger.exception("Segmentation failed")
        raise HTTPException(status_code=500, detail=f"Segmentation failed: {str(e)}")


@router.get("/model-status")
async def model_status():
    """Check if the AI model is loaded and ready."""
    try:
        service = WoundSegmentationService.get_instance()
        service._load_model()
        return {
            "status": "ready",
            "device": service._device,
            "pipeline": [
                "1. U-Net++ Segmentation",
                "2. Biomarker Extraction (27 features)",
                "3. Healing Risk Prediction",
                "4. Grad-CAM Explainability",
            ]
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}
