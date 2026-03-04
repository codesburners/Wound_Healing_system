"""
Risk assessment API endpoints
"""
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import WoundMeasurement, WoundSession
from app.schemas import RiskAssessment, DashboardData
from app.services.risk_engine import RiskEngine, HealingCurveModel
from datetime import datetime

router = APIRouter()


@router.get("/measurements/{measurement_id}/assess", response_model=RiskAssessment)
async def assess_risk(
    measurement_id: int,
    db: Session = Depends(get_db)
):
    """
    Assess risk for a specific measurement
    
    Medical Context: Compares actual healing progress to expected healing curve
    and generates risk score based on deviation
    """
    measurement = db.query(WoundMeasurement).filter(WoundMeasurement.id == measurement_id).first()
    if not measurement:
        raise HTTPException(status_code=404, detail="Measurement not found")
    
    # Use stored risk assessment if available
    if measurement.risk_score is not None:
        return RiskAssessment(
            measurement_id=measurement_id,
            risk_score=measurement.risk_score,
            risk_tier=measurement.risk_tier or "Unknown",
            expected_area_mm2=measurement.expected_area_mm2 or 0.0,
            actual_area_mm2=measurement.area_mm2,
            deviation_percentage=measurement.deviation_percentage or 0.0,
            stability_weight=measurement.stability_weight or 0.8,
            explanation=f"Risk tier: {measurement.risk_tier}. Deviation: {measurement.deviation_percentage:.1f}%"
        )
    
    # Recalculate if not stored
    previous_measurements = db.query(WoundMeasurement).filter(
        WoundMeasurement.session_id == measurement.session_id,
        WoundMeasurement.id != measurement_id,
        WoundMeasurement.is_accepted == True
    ).order_by(WoundMeasurement.measured_at).all()
    
    expected_area_mm2 = measurement.expected_area_mm2 or measurement.area_mm2
    deviation_percentage = measurement.deviation_percentage or 0.0
    
    assessment = RiskEngine.assess_measurement(
        measurement_id=measurement_id,
        actual_area=measurement.area_mm2,
        expected_area=expected_area_mm2,
        stability_weight=measurement.stability_weight or 0.8,
        deviation_percentage=deviation_percentage,
        persistence_factor=1.0
    )
    
    return RiskAssessment(**assessment)


@router.get("/sessions/{session_id}/dashboard", response_model=DashboardData)
async def get_dashboard(
    session_id: int,
    db: Session = Depends(get_db)
):
    try:
        session = db.query(WoundSession).filter(WoundSession.id == session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        measurements = db.query(WoundMeasurement).filter(
            WoundMeasurement.session_id == session_id
        ).order_by(WoundMeasurement.measured_at).all()
        
        # Format measurements for dashboard
        measurement_list = []
        trend_data = []
        
        for m in measurements:
            measurement_list.append({
                "id": m.id,
                "area_mm2": m.area_mm2,
                "expected_area_mm2": m.expected_area_mm2,
                "stability_weight": m.stability_weight,
                "is_accepted": m.is_accepted,
                "risk_score": m.risk_score,
                "risk_tier": m.risk_tier,
                "deviation_percentage": m.deviation_percentage,
                "measured_at": m.measured_at.isoformat() if m.measured_at else None
            })
            
            trend_data.append({
                "date": m.measured_at.isoformat() if m.measured_at else datetime.now().isoformat(),
                "actual": m.area_mm2,
                "expected": m.expected_area_mm2 or m.area_mm2
            })
        
        # Get latest risk assessment
        latest_risk = None
        if measurements:
            latest_measurement = measurements[-1]
            if latest_measurement.risk_score is not None:
                latest_risk = RiskAssessment(
                    measurement_id=latest_measurement.id,
                    risk_score=latest_measurement.risk_score,
                    risk_tier=latest_measurement.risk_tier or "Unknown",
                    expected_area_mm2=latest_measurement.expected_area_mm2 or 0.0,
                    actual_area_mm2=latest_measurement.area_mm2,
                    deviation_percentage=latest_measurement.deviation_percentage or 0.0,
                    stability_weight=latest_measurement.stability_weight or 0.8,
                    explanation=f"{latest_measurement.deviation_percentage:.1f}% deviation with {latest_measurement.stability_weight:.2f} stability"
                )
        
        return DashboardData(
            session_id=session_id,
            session_name=session.session_name,
            measurements=measurement_list,
            trend_data=trend_data,
            latest_risk=latest_risk
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Dashboard error: {str(e)}")

