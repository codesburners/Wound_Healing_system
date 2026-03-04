"""
Pydantic schemas for request/response validation
"""
from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional, Dict, Any


class ImageUploadResponse(BaseModel):
    """Response after image upload"""
    image_id: int
    filename: str
    image_url: str
    uploaded_at: datetime


class MarkerDetectionResult(BaseModel):
    """Results from digital reference marker detection"""
    marker_detected: bool
    pixel_to_mm_ratio: Optional[float] = None
    marker_corners: Optional[List[List[float]]] = None
    perspective_matrix: Optional[List[List[float]]] = None
    confidence: Optional[float] = None


class AnnotationData(BaseModel):
    """Manual wound boundary annotation"""
    points: List[List[float]] = Field(..., description="List of [x, y] coordinates in pixel space")


class MeasurementCreate(BaseModel):
    """Create a new wound measurement"""
    session_id: int
    image_id: int
    annotation_data: AnnotationData


class MeasurementResponse(BaseModel):
    """Response containing measurement results"""
    measurement_id: int
    session_id: int
    area_mm2: float
    stability_weight: Optional[float] = None
    is_accepted: bool
    measured_at: datetime


class WoundSessionCreate(BaseModel):
    """Create a new wound session"""
    session_name: str


class WoundSessionResponse(BaseModel):
    """Wound session with measurements"""
    id: int
    session_name: str
    created_at: datetime
    measurement_count: int
    analysis_count: Optional[int] = 0
    latest_risk_tier: Optional[str] = "On Track"
    latest_analysis_at: Optional[datetime] = None
    measurements: Optional[List[Dict[str, Any]]] = None


class StabilityAssessment(BaseModel):
    """Stability engine assessment result"""
    measurement_id: int
    stability_weight: float
    is_accepted: bool
    variance: Optional[float] = None
    deviation_from_trend: Optional[float] = None
    reason: Optional[str] = None


class RiskAssessment(BaseModel):
    """Risk engine assessment result"""
    measurement_id: int
    risk_score: float
    risk_tier: str  # "On Track", "Deviating", "High Risk"
    expected_area_mm2: float
    actual_area_mm2: float
    deviation_percentage: float
    stability_weight: float
    explanation: str


class DashboardData(BaseModel):
    """Complete dashboard data for a session"""
    session_id: int
    session_name: str
    measurements: List[Dict[str, Any]]
    trend_data: List[Dict[str, Any]]  # For chart visualization
    latest_risk: Optional[RiskAssessment] = None


class SegmentationResponse(BaseModel):
    """AI wound segmentation result with biomarkers and risk"""
    has_wound: bool
    wound_area_pixels: int
    wound_percentage: float
    confidence: float
    contours: Optional[List[Any]] = None
    mask_base64: Optional[str] = None
    overlay_base64: Optional[str] = None
    image_width: int = 0
    image_height: int = 0
    # Phase 1: Feature Intelligence
    biomarkers: Optional[Dict[str, Any]] = None
    # Phase 2: Risk Prediction
    risk_prediction: Optional[Dict[str, Any]] = None
    # Phase 3: Grad-CAM explainability
    gradcam_base64: Optional[str] = None
    normalized_image_base64: Optional[str] = None
    
    # Phase 4: Novel Clinical Analytics
    stability_weight: Optional[float] = None
    expected_area_mm2: Optional[float] = None
    deviation_percentage: Optional[float] = None
    final_area_mm2: Optional[float] = None
    perimeter_pixels: Optional[float] = None
    solidity: Optional[float] = None
    calibration_method: Optional[str] = "automated" # "automated", "manual", "none"
    calibration_error: Optional[str] = None


