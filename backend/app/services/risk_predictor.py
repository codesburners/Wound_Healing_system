"""
Healing Risk Predictor
=======================
Combines biomarker features into a healing risk assessment.

Uses rule-based scoring derived from medical literature:
  - Morphological indicators (irregularity, shape)
  - Color biomarkers (necrosis, infection, inflammation)
  - Texture indicators (disorder, gradient)

Outputs: risk tier, risk score, component breakdown, recommendations.
No training required — purely computed from extracted features.
"""

from typing import Dict, Any, List
import logging

logger = logging.getLogger(__name__)


class HealingRiskPredictor:
    """
    Predicts healing risk from wound biomarkers.

    Risk Tiers:
      - NORMAL_HEALING: Score < 30 — wound progressing well
      - DELAYED_HEALING: Score 30–60 — slower than expected
      - AT_RISK: Score > 60 — may need medical attention
    """

    # Weights for each risk component (total = 1.0)
    WEIGHTS = {
        "necrosis": 0.20,       # Dark tissue — high risk
        "infection": 0.20,      # Yellow tissue — high risk
        "inflammation": 0.15,   # Excessive redness
        "irregularity": 0.10,   # Shape irregularity
        "texture": 0.10,        # Tissue disorder
        "granulation": 0.10,    # Low granulation = bad
        "color_variance": 0.10, # High variance = mixed tissue
        "solidity": 0.05,       # Low solidity = fragmented wound
    }

    TIER_THRESHOLDS = {
        "normal_healing": 30,
        "delayed_healing": 60,
    }

    @classmethod
    def predict(cls, features: Dict[str, Any]) -> Dict[str, Any]:
        """
        Compute healing risk from extracted biomarkers.

        Args:
            features: Output from FeatureEngine.extract_all()

        Returns:
            Dictionary with risk_score, risk_tier, component_scores,
            and recommendations.
        """
        morph = features.get("morphological", {})
        color = features.get("color_biomarkers", {})
        texture = features.get("texture_biomarkers", {})

        # Compute individual risk components (each 0–100)
        components = {}

        # 1. Necrosis risk (dark tissue %)
        necrosis_pct = color.get("necrosis_pct", 0)
        components["necrosis"] = cls._scale(necrosis_pct, low=0, high=30)

        # 2. Infection risk (yellow tissue %)
        infection_pct = color.get("infection_pct", 0)
        components["infection"] = cls._scale(infection_pct, low=0, high=20)

        # 3. Inflammation (excessive redness)
        inflammation = color.get("inflammation_score", 0.5)
        # Both too high (>0.8) and too low (<0.2) are concerning
        if inflammation > 0.7:
            components["inflammation"] = cls._scale(inflammation, low=0.7, high=1.0)
        elif inflammation < 0.3:
            components["inflammation"] = cls._scale(1 - inflammation, low=0.7, high=1.0)
        else:
            components["inflammation"] = 0

        # 4. Irregularity (high = aggressive wound edges)
        irregularity = morph.get("irregularity", 1.0)
        components["irregularity"] = cls._scale(irregularity, low=1.5, high=5.0)

        # 5. Texture disorder
        entropy = texture.get("shannon_entropy", 0)
        contrast = texture.get("glcm_contrast", 0)
        texture_score = (cls._scale(entropy, low=4, high=6) * 0.5 +
                         cls._scale(contrast, low=50, high=200) * 0.5)
        components["texture"] = texture_score

        # 6. Granulation (low = poor healing)
        granulation_pct = color.get("granulation_pct", 50)
        components["granulation"] = cls._scale(100 - granulation_pct, low=60, high=95)

        # 7. Color variance (high = mixed tissue types)
        color_std = color.get("color_std", 0)
        components["color_variance"] = cls._scale(color_std, low=30, high=70)

        # 8. Solidity (low = fragmented wound)
        solidity = morph.get("solidity", 1.0)
        components["solidity"] = cls._scale(1 - solidity, low=0.1, high=0.5)

        # Weighted composite score
        risk_score = sum(
            components[k] * cls.WEIGHTS[k]
            for k in cls.WEIGHTS
        )
        risk_score = round(min(100, max(0, risk_score)), 1)

        # Determine tier
        if risk_score < cls.TIER_THRESHOLDS["normal_healing"]:
            risk_tier = "normal_healing"
            tier_label = "Normal Healing"
        elif risk_score < cls.TIER_THRESHOLDS["delayed_healing"]:
            risk_tier = "delayed_healing"
            tier_label = "Delayed Healing"
        else:
            risk_tier = "at_risk"
            tier_label = "At Risk"

        # Generate recommendations
        recommendations = cls._generate_recommendations(components, risk_tier)

        # Top risk factors
        sorted_components = sorted(
            components.items(), key=lambda x: x[1], reverse=True
        )
        top_factors = [
            {"factor": k, "score": round(v, 1), "severity": cls._severity(v)}
            for k, v in sorted_components[:3]
            if v > 10  # Only include meaningful factors
        ]

        return {
            "risk_score": risk_score,
            "risk_tier": risk_tier,
            "risk_label": tier_label,
            "confidence": round(cls._compute_confidence(components), 3),
            "component_scores": {k: round(v, 1) for k, v in components.items()},
            "top_risk_factors": top_factors,
            "recommendations": recommendations,
        }

    @staticmethod
    def _scale(value: float, low: float, high: float) -> float:
        """Scale value to 0–100 range. Below low → 0, above high → 100."""
        if value <= low:
            return 0.0
        if value >= high:
            return 100.0
        return (value - low) / (high - low) * 100.0

    @staticmethod
    def _severity(score: float) -> str:
        if score < 20:
            return "low"
        elif score < 50:
            return "moderate"
        elif score < 75:
            return "high"
        return "critical"

    @staticmethod
    def _compute_confidence(components: Dict[str, float]) -> float:
        """
        Confidence based on how decisive the indicators are
        (all agree = high confidence; mixed signals = lower).
        """
        scores = list(components.values())
        if not scores:
            return 0.5
        # If most scores cluster together, confidence is high
        std = float(__import__('numpy').std(scores))
        return max(0.4, min(1.0, 1.0 - std / 100.0))

    @staticmethod
    def _generate_recommendations(components: Dict[str, float],
                                   risk_tier: str) -> List[str]:
        """Generate clinical recommendations based on risk factors."""
        recs = []

        if components.get("necrosis", 0) > 40:
            recs.append("Significant necrotic tissue detected — consider debridement consultation")
        if components.get("infection", 0) > 40:
            recs.append("Possible infection indicators — monitor for warmth, swelling, and drainage")
        if components.get("inflammation", 0) > 50:
            recs.append("Elevated inflammation — assess for underlying irritation or allergic reaction")
        if components.get("granulation", 0) > 50:
            recs.append("Low granulation tissue — wound bed may need optimization")
        if components.get("irregularity", 0) > 50:
            recs.append("Irregular wound margins — monitor for wound edge undermining")

        if risk_tier == "at_risk":
            recs.append("⚠️ Overall risk is elevated — recommend professional medical evaluation")
        elif risk_tier == "delayed_healing":
            recs.append("Healing appears slower than expected — increase monitoring frequency")
        else:
            recs.append("✅ Wound appears to be healing normally — continue current care regimen")

        recs.append("⚕️ This is an AI assessment tool and does not replace professional medical advice")

        return recs
