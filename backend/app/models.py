"""
Database models for wound healing system
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean, Text
from sqlalchemy.types import TypeDecorator
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.dialects.oracle import CLOB
from app.database import Base, engine
import json

class SafeJSON(TypeDecorator):
    """
    JSON type that works across different databases.
    On Oracle, it uses CLOB to store JSON strings.
    """
    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == 'oracle':
            return dialect.type_descriptor(CLOB)
        else:
            from sqlalchemy import JSON
            return dialect.type_descriptor(JSON)

    def process_bind_param(self, value, dialect):
        if value is None: return None
        if dialect.name == 'oracle':
            return json.dumps(value)
        return value

    def process_result_value(self, value, dialect):
        if value is None: return None
        if dialect.name == 'oracle':
            if isinstance(value, (dict, list)): return value
            return json.loads(value)
        return value


class WoundSession(Base):
    """
    Represents a wound tracking session (a single wound being tracked over time)
    Medical Context: Each wound session corresponds to a unique wound being monitored
    """
    __tablename__ = "wound_sessions"

    id = Column(Integer, primary_key=True)
    session_name = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    measurements = relationship("WoundMeasurement", back_populates="session", cascade="all, delete-orphan")


class WoundMeasurement(Base):
    """
    Individual wound area measurement at a specific point in time
    Medical Context: Each measurement represents a snapshot of wound area at a specific date/time
    Stores both manual annotation data and calculated metrics
    """
    __tablename__ = "wound_measurements"

    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("wound_sessions.id"), nullable=False)
    
    # Image metadata
    image_path = Column(String(512), nullable=False)
    image_filename = Column(String(255), nullable=False)
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())

    # Marker detection results (stored as SafeJSON)
    # Contains: marker_corners, pixel_to_mm_ratio, perspective_matrix, marker_detected
    marker_data = Column(SafeJSON, nullable=True)

    # Manual annotation data (polygon coordinates in pixel space)
    # Format: {"points": [[x1, y1], [x2, y2], ...]}
    annotation_data = Column(SafeJSON, nullable=True)

    # Calculated metrics
    area_mm2 = Column(Float, nullable=True)  # Wound area in square millimeters
    
    # Stability engine results
    stability_weight = Column(Float, nullable=True)  # 0.0 to 1.0, indicates measurement reliability
    is_accepted = Column(Boolean, default=True)  # Whether measurement passed stability checks

    # Risk assessment results
    risk_score = Column(Float, nullable=True)  # Composite risk score
    risk_tier = Column(String(50), nullable=True)  # "On Track", "Deviating", "High Risk"
    expected_area_mm2 = Column(Float, nullable=True)  # Expected area based on healing curve
    deviation_percentage = Column(Float, nullable=True)  # Percentage deviation from expected

    # Timestamp for this measurement
    measured_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    session = relationship("WoundSession", back_populates="measurements")


class HealingCurve(Base):
    """
    Literature-based healing curve templates
    Medical Context: Defines expected wound area reduction over time based on research
    Used as baseline for risk assessment
    """
    __tablename__ = "healing_curves"

    id = Column(Integer, primary_key=True)
    curve_name = Column(String(100), nullable=False)
    curve_type = Column(String(50), nullable=False)  # e.g., "exponential", "linear", "sigmoid"
    
    # Parameters stored as SafeJSON for flexibility
    # Format: {"initial_area": 100.0, "half_life_days": 7, "decay_rate": 0.1, ...}
    parameters = Column(SafeJSON, nullable=False)
    
    # Time-series data points (optional pre-computed values)
    # Format: {"days": [0, 1, 2, ...], "expected_area_mm2": [100, 90, 81, ...]}
    curve_data = Column(SafeJSON, nullable=True)


class WoundAnalysis(Base):
    """
    AI analysis result: segmentation + biomarkers + risk + Grad-CAM.
    One analysis per image scan. Linked to session for history tracking.
    """
    __tablename__ = "wound_analyses"

    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("wound_sessions.id"), nullable=True)

    # Segmentation
    has_wound = Column(Boolean, default=False)
    wound_area_pixels = Column(Integer, nullable=True)
    wound_percentage = Column(Float, nullable=True)
    confidence = Column(Float, nullable=True)

    # Biomarkers (all 27 features stored as SafeJSON)
    biomarkers = Column(SafeJSON, nullable=True)

    # Novel Clinical Analytics
    stability_weight = Column(Float, nullable=True)  # 0.0 to 1.0
    expected_area_mm2 = Column(Float, nullable=True) # Literature-based target
    deviation_percentage = Column(Float, nullable=True) # Actual vs Expected
    final_area_mm2 = Column(Float, nullable=True)    # Calibrated area
    perimeter_pixels = Column(Float, nullable=True)  # Raw morphology
    solidity = Column(Float, nullable=True)          # Bed cohesiveness
    calibration_method = Column(String(50), nullable=True)
    calibration_error = Column(String(500), nullable=True)

    # Risk prediction
    risk_score = Column(Float, nullable=True)
    risk_tier = Column(String(50), nullable=True)
    risk_label = Column(String(100), nullable=True)
    risk_factors = Column(SafeJSON, nullable=True)
    recommendations = Column(SafeJSON, nullable=True)

    # Metadata
    analyzed_at = Column(DateTime(timezone=True), server_default=func.now())
    image_filename = Column(String(255), nullable=True)

    # Relationships
    session = relationship("WoundSession", backref="analyses")

