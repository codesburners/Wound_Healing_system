"""
Stability Engine - Detects unreliable measurements
Medical Context: Sudden jumps in wound area measurements may indicate:
- Measurement error
- Poor image quality
- Incorrect annotation
- Marker detection failure

Logic:
- Store last N wound areas
- Compute variance
- If sudden jump >15% → reduce stability weight
- If stability weight <0.4 → reject measurement
"""
import numpy as np
from typing import List, Optional, Tuple


class StabilityEngine:
    """
    Assesses measurement reliability based on historical trend analysis
    """
    
    # Configuration constants
    JUMP_THRESHOLD_PERCENT = 15.0  # Percentage change considered a "jump"
    MIN_STABILITY_WEIGHT = 0.4  # Minimum weight to accept measurement
    MIN_HISTORY_COUNT = 2  # Minimum measurements needed for stability assessment
    
    @staticmethod
    def calculate_stability_weight(
        current_area: float,
        previous_areas: List[float],
        marker_confidence: float = 1.0,
        perspective_deviation: float = 0.0,
        stability_weights: Optional[List[float]] = None
    ) -> Tuple[float, bool, str]:
        """
        Calculate stability weight for a measurement
        
        Medical Context: A measurement with low stability weight indicates
        potential measurement error or anomaly that should be flagged.
        Now includes physical calibration reliability (marker & perspective).
        
        Args:
            current_area: Current wound area measurement in mm²
            previous_areas: List of previous area measurements (most recent last)
            marker_confidence: Confidence of marker detection (0-1)
            perspective_deviation: Normalized perspective distortion (0-1)
            stability_weights: Optional list of previous stability weights
            
        Returns:
            Tuple of (stability_weight, is_accepted, reason)
        """
        # Part 1: Historical Trend Stability
        trend_weight = 0.8  # Default
        if len(previous_areas) >= StabilityEngine.MIN_HISTORY_COUNT:
            last_area = previous_areas[-1]
            if last_area > 0:
                percent_change = abs((current_area - last_area) / last_area) * 100
                if percent_change > StabilityEngine.JUMP_THRESHOLD_PERCENT:
                    jump_penalty = min(percent_change / StabilityEngine.JUMP_THRESHOLD_PERCENT, 3.0)
                    trend_weight = max(0.0, 0.8 - (jump_penalty * 0.2))
                else:
                    trend_weight = 0.95
            
        # Part 2: Physical Calibration Stability
        # Marker confidence directly impacts score
        # Perspective deviation (tilt) reduces reliability
        calibration_weight = (marker_confidence * 0.7) + ((1.0 - perspective_deviation) * 0.3)
        
        # Combined Weight (Weighted Average)
        # Calibration is more critical for single-measurement reliability
        weight = (trend_weight * 0.4) + (calibration_weight * 0.6)
        
        # Determine if measurement should be accepted
        is_accepted = weight >= StabilityEngine.MIN_STABILITY_WEIGHT
        
        reason = f"Stability: {weight:.2f} (Trend: {trend_weight:.2f}, Calibration: {calibration_weight:.2f})"
        if not is_accepted:
            reason = f"REJECTED: {reason}. Below medical threshold {StabilityEngine.MIN_STABILITY_WEIGHT}"
        
        return weight, is_accepted, reason
    
    @staticmethod
    def assess_measurement(
        current_area: float,
        measurement_history: List[dict],
        marker_confidence: float = 1.0,
        perspective_deviation: float = 0.0
    ) -> dict:
        """
        Assess stability of a new measurement given historical data and calibration metrics
        
        Args:
            current_area: Current wound area in mm²
            measurement_history: List of previous measurements
            marker_confidence: Confidence of marker detection
            perspective_deviation: Normalized perspective distortion
        """
        # Extract accepted measurements only (for trend analysis)
        accepted_areas = [
            m["area_mm2"] 
            for m in measurement_history 
            if m.get("is_accepted", True) and m.get("area_mm2") is not None
        ]
        
        # Extract all stability weights if available
        stability_weights = [
            m.get("stability_weight", 0.8)
            for m in measurement_history
            if m.get("is_accepted", True)
        ]
        
        # Calculate stability with new calibration awareness
        weight, is_accepted, reason = StabilityEngine.calculate_stability_weight(
            current_area,
            accepted_areas,
            marker_confidence=marker_confidence,
            perspective_deviation=perspective_deviation,
            stability_weights=stability_weights if stability_weights else None
        )
        
        # Calculate variance
        all_areas = accepted_areas + [current_area] if accepted_areas else [current_area]
        variance = float(np.var(all_areas)) if len(all_areas) > 1 else 0.0
        
        # Calculate deviation from trend (if enough history)
        deviation_from_trend = 0.0
        if len(accepted_areas) >= 2:
            # Simple linear trend
            trend_slope = (accepted_areas[-1] - accepted_areas[0]) / len(accepted_areas)
            expected_next = accepted_areas[-1] + trend_slope
            if expected_next > 0:
                deviation_from_trend = abs((current_area - expected_next) / expected_next) * 100
            else:
                deviation_from_trend = 100.0
        
        return {
            "stability_weight": weight,
            "is_accepted": is_accepted,
            "reason": reason,
            "variance": variance,
            "deviation_from_trend": deviation_from_trend
        }

