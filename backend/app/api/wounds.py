"""
Wound measurement API endpoints
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import List
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import WoundMeasurement, WoundSession
from app.schemas import MeasurementCreate, MeasurementResponse, AnnotationData
from app.services.area_engine import AreaCalculator
from app.services.image_processing import ImageProcessor
from app.services.stability_engine import StabilityEngine
from app.services.risk_engine import RiskEngine, HealingCurveModel
from datetime import datetime
from pathlib import Path
import json

router = APIRouter()

UPLOAD_DIR = Path("uploads")


@router.post("/measurements", response_model=MeasurementResponse)
async def create_measurement(
    measurement_data: MeasurementCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new wound measurement from manual annotation
    
    Medical Context: This endpoint processes manual annotations, calculates wound area,
    assesses stability, and generates risk scores
    """
    # Verify session exists
    session = db.query(WoundSession).filter(WoundSession.id == measurement_data.session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Note: In a production system, you'd have an Image model to store image metadata
    # For this MVP, we assume image_path is provided and marker detection happens during upload
    # For now, use a default pixel-to-mm ratio (in production, retrieve from marker_data)
    
    # Get previous measurements for stability and risk assessment
    previous_measurements = db.query(WoundMeasurement).filter(
        WoundMeasurement.session_id == measurement_data.session_id,
        WoundMeasurement.is_accepted == True
    ).order_by(WoundMeasurement.measured_at).all()
    
    # For this MVP, we'll simulate marker detection
    # In production, marker detection would be done during image upload
    # and stored with the image metadata
    pixel_to_mm_ratio = 0.1  # Default ratio (10 pixels per mm)
    
    # Validate annotation
    annotation_dict = measurement_data.annotation_data.dict()
    is_valid, error_msg = AreaCalculator.validate_annotation(annotation_dict)
    if not is_valid:
        raise HTTPException(status_code=400, detail=f"Invalid annotation: {error_msg}")
    
    # Calculate wound area
    try:
        area_mm2 = AreaCalculator.calculate_wound_area(
            annotation_dict,
            pixel_to_mm_ratio
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Area calculation failed: {str(e)}")
    
    # Assess stability
    measurement_history = [
        {
            "area_mm2": m.area_mm2,
            "stability_weight": m.stability_weight or 0.8,
            "is_accepted": m.is_accepted
        }
        for m in previous_measurements
    ]
    
    stability_assessment = StabilityEngine.assess_measurement(area_mm2, measurement_history)
    
    # Calculate expected area from healing curve (if we have previous measurements)
    expected_area_mm2 = None
    deviation_percentage = None
    
    if len(previous_measurements) > 0:
        # Find initial measurement
        initial_measurement = previous_measurements[0]
        initial_area = initial_measurement.area_mm2
        
        # Calculate days since initial measurement
        if initial_measurement.measured_at:
            days_diff = (datetime.now() - initial_measurement.measured_at).total_seconds() / 86400
        else:
            days_diff = len(previous_measurements)  # Fallback
        
        # Predict expected area using exponential decay model
        expected_area_mm2 = HealingCurveModel.predict_area(
            initial_area,
            days_diff,
            model_type="exponential",
            half_life_days=7.0
        )
        
        # Calculate deviation
        if expected_area_mm2 > 0:
            deviation_percentage = abs((area_mm2 - expected_area_mm2) / expected_area_mm2) * 100
    else:
        # First measurement - no expected area yet
        expected_area_mm2 = area_mm2
        deviation_percentage = 0.0
    
    # Assess risk
    risk_assessment = RiskEngine.assess_measurement(
        measurement_id=0,  # Will be updated after creation
        actual_area=area_mm2,
        expected_area=expected_area_mm2,
        stability_weight=stability_assessment["stability_weight"],
        deviation_percentage=deviation_percentage or 0.0,
        persistence_factor=1.0
    )
    
    # Create measurement record
    db_measurement = WoundMeasurement(
        session_id=measurement_data.session_id,
        image_path=f"uploads/image_{measurement_data.image_id}.jpg",  # Placeholder
        image_filename=f"image_{measurement_data.image_id}.jpg",
        marker_data={"pixel_to_mm_ratio": pixel_to_mm_ratio},  # Store marker data
        annotation_data=annotation_dict,
        area_mm2=area_mm2,
        stability_weight=stability_assessment["stability_weight"],
        is_accepted=stability_assessment["is_accepted"],
        risk_score=risk_assessment["risk_score"],
        risk_tier=risk_assessment["risk_tier"],
        expected_area_mm2=expected_area_mm2,
        deviation_percentage=deviation_percentage
    )
    
    db.add(db_measurement)
    db.commit()
    db.refresh(db_measurement)
    
    return MeasurementResponse(
        measurement_id=db_measurement.id,
        session_id=db_measurement.session_id,
        area_mm2=db_measurement.area_mm2,
        stability_weight=db_measurement.stability_weight,
        is_accepted=db_measurement.is_accepted,
        measured_at=db_measurement.measured_at
    )


@router.get("/measurements/{measurement_id}", response_model=dict)
async def get_measurement(measurement_id: int, db: Session = Depends(get_db)):
    """Get a specific measurement with full details"""
    measurement = db.query(WoundMeasurement).filter(WoundMeasurement.id == measurement_id).first()
    if not measurement:
        raise HTTPException(status_code=404, detail="Measurement not found")
    
    return {
        "id": measurement.id,
        "session_id": measurement.session_id,
        "area_mm2": measurement.area_mm2,
        "stability_weight": measurement.stability_weight,
        "is_accepted": measurement.is_accepted,
        "risk_score": measurement.risk_score,
        "risk_tier": measurement.risk_tier,
        "expected_area_mm2": measurement.expected_area_mm2,
        "deviation_percentage": measurement.deviation_percentage,
        "measured_at": measurement.measured_at,
        "annotation_data": measurement.annotation_data
    }


@router.get("/sessions/{session_id}/measurements", response_model=List[dict])
async def get_session_measurements(session_id: int, db: Session = Depends(get_db)):
    """Get all measurements for a session"""
    session = db.query(WoundSession).filter(WoundSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    measurements = db.query(WoundMeasurement).filter(
        WoundMeasurement.session_id == session_id
    ).order_by(WoundMeasurement.measured_at).all()
    
    return [
        {
            "id": m.id,
            "area_mm2": m.area_mm2,
            "stability_weight": m.stability_weight,
            "is_accepted": m.is_accepted,
            "risk_score": m.risk_score,
            "risk_tier": m.risk_tier,
            "expected_area_mm2": m.expected_area_mm2,
            "deviation_percentage": m.deviation_percentage,
            "measured_at": m.measured_at
        }
        for m in measurements
    ]

