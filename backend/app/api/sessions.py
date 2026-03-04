"""
Wound session management API endpoints
"""
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import WoundSession
from app.schemas import WoundSessionCreate, WoundSessionResponse
from typing import List

router = APIRouter()


@router.post("/", response_model=WoundSessionResponse)
async def create_session(
    session_data: WoundSessionCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new wound tracking session
    
    Medical Context: Each session represents a unique wound being monitored over time
    """
    try:
        db_session = WoundSession(session_name=session_data.session_name)
        db.add(db_session)
        db.commit()
        db.refresh(db_session)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    
    return WoundSessionResponse(
        id=db_session.id,
        session_name=db_session.session_name,
        created_at=db_session.created_at,
        measurement_count=0,
        analysis_count=0
    )


@router.get("/", response_model=List[WoundSessionResponse])
async def list_sessions(db: Session = Depends(get_db)):
    """List all wound sessions"""
    sessions = db.query(WoundSession).all()
    
    results = []
    for session in sessions:
        # Get latest risk from either measurements or analyses
        latest_risk = "On Track"
        latest_at = None
        
        # Check analyses first (AI)
        if hasattr(session, 'analyses') and session.analyses:
            latest_a = sorted(session.analyses, key=lambda x: x.analyzed_at, reverse=True)[0]
            latest_risk = latest_a.risk_tier or "On Track"
            latest_at = latest_a.analyzed_at
            
        # Check measurements (Manual) - if newer
        if session.measurements:
            latest_m = sorted(session.measurements, key=lambda x: x.measured_at, reverse=True)[0]
            if not latest_at or latest_m.measured_at > latest_at:
                latest_risk = latest_m.risk_tier or "On Track"
                latest_at = latest_m.measured_at

        results.append(WoundSessionResponse(
            id=session.id,
            session_name=session.session_name,
            created_at=session.created_at,
            measurement_count=len(session.measurements),
            analysis_count=len(session.analyses) if hasattr(session, 'analyses') else 0,
            latest_risk_tier=latest_risk,
            latest_analysis_at=latest_at
        ))
    return results


@router.get("/{session_id}", response_model=WoundSessionResponse)
async def get_session(session_id: int, db: Session = Depends(get_db)):
    """Get a specific wound session"""
    session = db.query(WoundSession).filter(WoundSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    latest_risk = "On Track"
    latest_at = None
    
    if hasattr(session, 'analyses') and session.analyses:
        latest_a = sorted(session.analyses, key=lambda x: x.analyzed_at, reverse=True)[0]
        latest_risk = latest_a.risk_tier or "On Track"
        latest_at = latest_a.analyzed_at
        
    if session.measurements:
        latest_m = sorted(session.measurements, key=lambda x: x.measured_at, reverse=True)[0]
        if not latest_at or latest_m.measured_at > latest_at:
            latest_risk = latest_m.risk_tier or "On Track"
            latest_at = latest_m.measured_at

    # Build list of measurement dicts for session detail view
    measurement_list = []
    for m in session.measurements:
        measurement_list.append({
            "id": m.id,
            "area_mm2": m.area_mm2,
            "stability_weight": m.stability_weight,
            "is_accepted": m.is_accepted,
            "risk_score": m.risk_score,
            "risk_tier": m.risk_tier,
            "expected_area_mm2": m.expected_area_mm2,
            "deviation_percentage": m.deviation_percentage,
            "measured_at": m.measured_at.isoformat() if m.measured_at else None
        })

    return WoundSessionResponse(
        id=session.id,
        session_name=session.session_name,
        created_at=session.created_at,
        measurement_count=len(session.measurements),
        analysis_count=len(session.analyses) if hasattr(session, 'analyses') else 0,
        latest_risk_tier=latest_risk,
        latest_analysis_at=latest_at,
        measurements=measurement_list
    )


@router.delete("/{session_id}")
async def delete_session(session_id: int, db: Session = Depends(get_db)):
    """Delete a wound session and all its measurements"""
    session = db.query(WoundSession).filter(WoundSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    db.delete(session)
    db.commit()
    
    return {"message": "Session deleted successfully"}


@router.get("/{session_id}/analyses")
async def get_session_analyses(session_id: int, db: Session = Depends(get_db)):
    """Get all AI analyses for a session"""
    from app.models import WoundAnalysis
    analyses = db.query(WoundAnalysis).filter(
        WoundAnalysis.session_id == session_id
    ).order_by(WoundAnalysis.analyzed_at.asc()).all()
    
    results = []
    for a in analyses:
        results.append({
            "id": a.id,
            "session_id": a.session_id,
            "has_wound": a.has_wound,
            "wound_area_pixels": a.wound_area_pixels,
            "wound_percentage": a.wound_percentage,
            "confidence": a.confidence,
            "biomarkers": a.biomarkers,
            "stability_weight": a.stability_weight,
            "expected_area_mm2": a.expected_area_mm2,
            "deviation_percentage": a.deviation_percentage,
            "final_area_mm2": a.final_area_mm2,
            "perimeter_pixels": a.perimeter_pixels,
            "solidity": a.solidity,
            "calibration_method": a.calibration_method,
            "risk_score": a.risk_score,
            "risk_tier": a.risk_tier,
            "risk_label": a.risk_label,
            "risk_factors": a.risk_factors,
            "recommendations": a.recommendations,
            "analyzed_at": a.analyzed_at.isoformat() if a.analyzed_at else None,
            "image_filename": a.image_filename,
        })
    return results

