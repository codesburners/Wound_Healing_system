"""
Longitudinal Prognostic Logic - Risk Assessment Engine
Medical Context: Compares actual wound healing progress to expected healing curves
based on literature models. Detects deviations that may indicate:
- Infection
- Poor healing response
- Underlying medical conditions
- Need for intervention

Uses literature-based healing curves and computes deviation from expected healing.
"""
import numpy as np
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta


class HealingCurveModel:
    """
    Models expected wound healing based on literature
    Medical Context: Normal wounds follow predictable healing patterns
    This model provides baseline expectations for comparison
    """
    
    @staticmethod
    def exponential_decay_model(initial_area: float, days: float, half_life_days: float = 7.0) -> float:
        """
        Exponential decay model for wound healing
        Medical Context: Many wounds heal exponentially, with area reducing by ~50% per week
        
        Args:
            initial_area: Starting wound area in mm²
            days: Days since initial measurement
            half_life_days: Days for area to reduce by 50% (default 7 days = 1 week)
            
        Returns:
            Expected wound area in mm²
        """
        if days <= 0:
            return initial_area
        
        # Exponential decay: A(t) = A0 * (1/2)^(t/half_life)
        decay_factor = np.power(0.5, days / half_life_days)
        expected_area = initial_area * decay_factor
        
        # Ensure non-negative
        return max(0.0, expected_area)
    
    @staticmethod
    def linear_decay_model(initial_area: float, days: float, daily_reduction_mm2: float = 5.0) -> float:
        """
        Linear decay model for wound healing
        
        Args:
            initial_area: Starting wound area in mm²
            days: Days since initial measurement
            daily_reduction_mm2: Average daily area reduction in mm²
            
        Returns:
            Expected wound area in mm²
        """
        if days <= 0:
            return initial_area
        
        expected_area = initial_area - (daily_reduction_mm2 * days)
        return max(0.0, expected_area)
    
    @staticmethod
    def predict_area(
        initial_area: float,
        days_since_initial: float,
        model_type: str = "exponential",
        **model_params
    ) -> float:
        """
        Predict expected wound area at given time
        
        Args:
            initial_area: Initial wound area in mm²
            days_since_initial: Days elapsed since initial measurement
            model_type: "exponential" or "linear"
            **model_params: Additional model parameters
            
        Returns:
            Expected wound area in mm²
        """
        if model_type == "exponential":
            half_life = model_params.get("half_life_days", 7.0)
            return HealingCurveModel.exponential_decay_model(initial_area, days_since_initial, half_life)
        elif model_type == "linear":
            daily_reduction = model_params.get("daily_reduction_mm2", 5.0)
            return HealingCurveModel.linear_decay_model(initial_area, days_since_initial, daily_reduction)
        else:
            raise ValueError(f"Unknown model type: {model_type}")


class RiskEngine:
    """
    Computes risk scores based on deviation from expected healing
    """
    
    # Risk thresholds (percentage deviation from expected)
    ON_TRACK_THRESHOLD = 20.0  # Within 20% = On Track
    DEVIATING_THRESHOLD = 40.0  # 20-40% = Deviating
    # >40% = High Risk
    
    # Stability influence on risk
    STABILITY_INFLUENCE = 0.3  # 30% of risk score influenced by stability
    
    @staticmethod
    def calculate_persistence_factor(history: List[dict]) -> float:
        """
        Calculate a multiplier for risk based on persistent deviations.
        Medical Context: A single deviation might be noise, but 3 consecutive 
        deviations strongly indicate a healing complication.
        
        Args:
            history: List of previous analysis results
            
        Returns:
            factor: 1.0 (no persistence) to 1.5 (high persistence)
        """
        if not history:
            return 1.0
            
        consecutive_deviations = 0
        # Iterate backwards through history
        for record in reversed(history):
            tier = record.get("risk_tier", "On Track")
            if tier in ["Deviating", "High Risk"]:
                consecutive_deviations += 1
            else:
                break
                
        # Factor increases by 10% for each consecutive deviation, max 50%
        return min(1.5, 1.0 + (consecutive_deviations * 0.15))

    @staticmethod
    def calculate_risk_score(
        actual_area: float,
        expected_area: float,
        stability_weight: float,
        history: Optional[List[dict]] = None
    ) -> Tuple[float, str, str]:
        """
        Calculate composite risk score based on deviation, stability, and persistence.
        
        Novelty #3: Risk = f(Stability, Deviation, Persistence)
        """
        persistence_factor = RiskEngine.calculate_persistence_factor(history or [])
        if expected_area <= 0:
            # Edge case: expected area is zero or negative
            if actual_area > 0:
                risk_score = 0.8  # High risk - should have healed but hasn't
                tier = "High Risk"
                explanation = f"Expected complete healing, but {actual_area:.1f}mm² remains"
            else:
                risk_score = 0.1  # Low risk - healed as expected
                tier = "On Track"
                explanation = "Wound has healed as expected"
        else:
            # Calculate percentage deviation
            deviation_percentage = abs((actual_area - expected_area) / expected_area) * 100
            
            # Base risk from deviation (0-1 scale)
            if deviation_percentage <= RiskEngine.ON_TRACK_THRESHOLD:
                base_risk = deviation_percentage / RiskEngine.ON_TRACK_THRESHOLD * 0.3  # 0-0.3
            elif deviation_percentage <= RiskEngine.DEVIATING_THRESHOLD:
                base_risk = 0.3 + ((deviation_percentage - RiskEngine.ON_TRACK_THRESHOLD) / 
                                 (RiskEngine.DEVIATING_THRESHOLD - RiskEngine.ON_TRACK_THRESHOLD)) * 0.4  # 0.3-0.7
            else:
                base_risk = 0.7 + min((deviation_percentage - RiskEngine.DEVIATING_THRESHOLD) / 100.0, 0.3)  # 0.7-1.0
            
            # Adjust for stability (lower stability = higher risk uncertainty)
            stability_adjustment = (1.0 - stability_weight) * RiskEngine.STABILITY_INFLUENCE
            
            # Calculate composite risk score
            risk_score = min(1.0, base_risk + stability_adjustment)
            
            # Apply persistence factor (persistent deviations are more concerning)
            risk_score = min(1.0, risk_score * persistence_factor)
            
            # Determine risk tier
            if deviation_percentage <= RiskEngine.ON_TRACK_THRESHOLD and stability_weight >= 0.7:
                tier = "On Track"
            elif deviation_percentage <= RiskEngine.DEVIATING_THRESHOLD:
                tier = "Deviating"
            else:
                tier = "High Risk"
            
            # Generate explanation
            direction = "larger" if actual_area > expected_area else "smaller"
            persistence_msg = f"Persistence: {persistence_factor:.1f}x. " if persistence_factor > 1.0 else ""
            explanation = (
                f"{deviation_percentage:.1f}% deviation ({direction}). "
                f"{persistence_msg}Stability: {stability_weight:.2f}. "
                f"Expected: {expected_area:.1f}mm², Actual: {actual_area:.1f}mm²"
            )
        
        return risk_score, tier, explanation
    
    @staticmethod
    def assess_measurement(
        measurement_id: int,
        actual_area: float,
        expected_area: float,
        stability_weight: float,
        deviation_percentage: float,
        persistence_factor: float = 1.0
    ) -> Dict:
        """
        Complete risk assessment for a measurement
        
        Args:
            measurement_id: ID of the measurement
            actual_area: Measured wound area in mm²
            expected_area: Expected wound area in mm²
            stability_weight: Stability weight (0-1)
            deviation_percentage: Percentage deviation from expected
            persistence_factor: Multiplier for persistent deviations
            
        Returns:
            Dictionary with risk assessment results
        """
        risk_score, risk_tier, explanation = RiskEngine.calculate_risk_score(
            actual_area,
            expected_area,
            stability_weight,
            persistence_factor
        )
        
        return {
            "measurement_id": measurement_id,
            "risk_score": risk_score,
            "risk_tier": risk_tier,
            "expected_area_mm2": expected_area,
            "actual_area_mm2": actual_area,
            "deviation_percentage": deviation_percentage,
            "stability_weight": stability_weight,
            "explanation": explanation
        }

