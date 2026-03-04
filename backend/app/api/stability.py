"""
Stability engine API endpoints
"""
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import WoundMeasurement
from app.schemas import StabilityAssessment
from app.services.stability_engine import StabilityEngine

router = APIRouter()


@router.get("/measurements/{measurement_id}/assess", response_model=StabilityAssessment)
async def assess_stability(
    measurement_id: int,
    db: Session = Depends(get_db)
):
    """
    Assess stability of a specific measurement
    
    Medical Context: Evaluates measurement reliability based on historical trends
    """
    measurement = db.query(WoundMeasurement).filter(WoundMeasurement.id == measurement_id).first()
    if not measurement:
        raise HTTPException(status_code=404, detail="Measurement not found")
    
    # Get previous measurements in the same session
    previous_measurements = db.query(WoundMeasurement).filter(
        WoundMeasurement.session_id == measurement.session_id,
        WoundMeasurement.id != measurement_id,
        WoundMeasurement.is_accepted == True
    ).order_by(WoundMeasurement.measured_at).all()
    
    measurement_history = [
        {
            "area_mm2": m.area_mm2,
            "stability_weight": m.stability_weight or 0.8,
            "is_accepted": m.is_accepted
        }
        for m in previous_measurements
    ]
    
    assessment = StabilityEngine.assess_measurement(
        measurement.area_mm2,
        measurement_history
    )
    
    return StabilityAssessment(
        measurement_id=measurement_id,
        stability_weight=assessment["stability_weight"],
        is_accepted=assessment["is_accepted"],
        variance=assessment.get("variance"),
        deviation_from_trend=assessment.get("deviation_from_trend"),
        reason=assessment.get("reason")
    )

