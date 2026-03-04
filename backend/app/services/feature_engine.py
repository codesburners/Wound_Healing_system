"""
Feature Intelligence Engine
============================
Extracts medical biomarkers from segmented wound regions:
  A. Morphological features (area, perimeter, shape)
  B. Color biomarkers (inflammation, necrosis, infection)
  C. Texture biomarkers (GLCM, entropy, LBP)
"""

import cv2
import numpy as np
from typing import Dict, Any, Tuple
import logging

logger = logging.getLogger(__name__)


class FeatureEngine:
    """Extracts wound biomarkers from an image + binary mask."""

    @staticmethod
    def extract_all(image_rgb: np.ndarray, mask: np.ndarray,
                    pixel_to_mm: float = None) -> Dict[str, Any]:
        """
        Extract all biomarkers from wound region.
        """
        mask_bin = (mask > 127).astype(np.uint8)

        morphological = FeatureEngine.extract_morphological(mask_bin, pixel_to_mm)
        color = FeatureEngine.extract_color(image_rgb, mask_bin)
        texture = FeatureEngine.extract_texture(image_rgb, mask_bin)
        
        # 🧪 NOVELTY: Return normalized image for clinical verification
        normalized_img = FeatureEngine._apply_white_balance(image_rgb)
        import base64
        _, buffer = cv2.imencode('.jpg', cv2.cvtColor(normalized_img, cv2.COLOR_RGB2BGR))
        normalized_b64 = base64.b64encode(buffer).decode('utf-8')

        return {
            "morphological": morphological,
            "color_biomarkers": color,
            "texture_biomarkers": texture,
            "normalized_image_base64": f"data:image/jpeg;base64,{normalized_b64}"
        }

    # =========================================================
    # A. MORPHOLOGICAL FEATURES
    # =========================================================
    @staticmethod
    def extract_morphological(mask_bin: np.ndarray,
                               pixel_to_mm: float = None) -> Dict[str, Any]:
        """
        Extract shape-based features from wound mask.

        Medical relevance:
          - Irregularity → may indicate aggressive wound edge
          - Compactness → deviation from circular = potential complication
        """
        contours, _ = cv2.findContours(
            mask_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if not contours:
            return {
                "area_px": 0, "perimeter_px": 0, "irregularity": 0,
                "compactness": 0, "aspect_ratio": 0, "extent": 0,
                "solidity": 0, "convexity_defects": 0,
                "area_mm2": None, "perimeter_mm": None,
            }

        # Use largest contour
        largest = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(largest)
        perimeter = cv2.arcLength(largest, True)

        # Bounding rect
        x, y, w, h = cv2.boundingRect(largest)
        rect_area = w * h

        # Convex hull
        hull = cv2.convexHull(largest)
        hull_area = cv2.contourArea(hull)

        # Shape metrics
        irregularity = (perimeter ** 2) / (4 * np.pi * area) if area > 0 else 0
        compactness = (4 * np.pi * area) / (perimeter ** 2) if perimeter > 0 else 0
        aspect_ratio = float(w) / h if h > 0 else 1
        extent = area / rect_area if rect_area > 0 else 0
        solidity = area / hull_area if hull_area > 0 else 0

        # Convexity defects count
        defect_count = 0
        try:
            hull_idx = cv2.convexHull(largest, returnPoints=False)
            if len(hull_idx) > 3 and len(largest) > 3:
                defects = cv2.convexityDefects(largest, hull_idx)
                if defects is not None:
                    defect_count = len(defects)
        except Exception:
            pass

        result = {
            "area_px": int(area),
            "perimeter_px": round(perimeter, 1),
            "irregularity": round(irregularity, 3),
            "compactness": round(compactness, 3),
            "aspect_ratio": round(aspect_ratio, 3),
            "extent": round(extent, 3),
            "solidity": round(solidity, 3),
            "convexity_defects": defect_count,
        }

        # Convert to mm if ratio available
        if pixel_to_mm is not None and pixel_to_mm > 0:
            result["area_mm2"] = round(area * (pixel_to_mm ** 2), 2)
            result["perimeter_mm"] = round(perimeter * pixel_to_mm, 2)
        else:
            result["area_mm2"] = None
            result["perimeter_mm"] = None

        return result

    # =========================================================
    # B. COLOR BIOMARKERS
    # =========================================================
    @staticmethod
    def _apply_white_balance(image: np.ndarray) -> np.ndarray:
        """
        Apply robust Gray-World white balance normalization.
        Focuses on mid-to-high luminance pixels to avoid background skew.
        """
        image_float = image.astype(float)
        
        # Calculate mask for non-dark pixels (V > 40)
        hsv = cv2.cvtColor(image, cv2.COLOR_RGB2HSV)
        v_channel = hsv[:, :, 2]
        bright_mask = v_channel > 40
        
        if np.sum(bright_mask) < 100: # Fallback if too dark
            return image
            
        # Calculate mean of each channel only on bright pixels
        avg_r = np.mean(image_float[bright_mask, 0])
        avg_g = np.mean(image_float[bright_mask, 1])
        avg_b = np.mean(image_float[bright_mask, 2])
        
        # Target mean
        avg_gray = (avg_r + avg_g + avg_b) / 3.0
        
        # Prevent division by zero
        if avg_r < 1e-4 or avg_g < 1e-4 or avg_b < 1e-4:
            return image
            
        # Rescale channels
        image_float[:, :, 0] *= (avg_gray / avg_r)
        image_float[:, :, 1] *= (avg_gray / avg_g)
        image_float[:, :, 2] *= (avg_gray / avg_b)
        
        normalized = np.clip(image_float, 0, 255).astype(np.uint8)
        
        # 🧪 CLAHE Normalization (Local Contrast Enhancement)
        # Convert to LAB to normalize L channel
        lab = cv2.cvtColor(normalized, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_norm = clahe.apply(l)
        lab_norm = cv2.merge((l_norm, a, b))
        return cv2.cvtColor(lab_norm, cv2.COLOR_LAB2RGB)

    @staticmethod
    def extract_color(image_rgb: np.ndarray,
                      mask_bin: np.ndarray) -> Dict[str, Any]:
        """
        Extract color-based biomarkers from wound region.
        """
        if mask_bin.sum() == 0:
            return {
                "mean_r": 0, "mean_g": 0, "mean_b": 0,
                "red_ratio": 0, "green_ratio": 0, "blue_ratio": 0,
                "inflammation_score": 0, "necrosis_pct": 0,
                "infection_pct": 0, "granulation_pct": 0,
                "color_entropy": 0, "color_std": 0,
            }

        # 🧪 NOVELTY: Normalize colors before analysis
        # Specifically fixes "unreal" image colors reported by user
        image_wb = FeatureEngine._apply_white_balance(image_rgb)

        # Extract wound pixels only
        wound_pixels = image_wb[mask_bin > 0]  # shape: (N, 3)

        # Mean color channels
        mean_r = float(wound_pixels[:, 0].mean())
        mean_g = float(wound_pixels[:, 1].mean())
        mean_b = float(wound_pixels[:, 2].mean())
        total = mean_r + mean_g + mean_b + 1e-7

        # Channel ratios
        red_ratio = mean_r / total
        green_ratio = mean_g / total
        blue_ratio = mean_b / total

        # Inflammation score (redness relative to other channels)
        # 🧪 NOVELTY: Normalize inflammation to avoid "Healthy Red" granulation being flagged as medical inflammation.
        # Calculation: (Red - Avg(G,B)) / 128
        raw_inflammation = (mean_r - (mean_g + mean_b) / 2) / 128.0
        inflammation = max(0, min(1, (raw_inflammation + 1) / 2))
        
        # Determine granulation for contextual capping
        hsv = cv2.cvtColor(image_wb, cv2.COLOR_RGB2HSV)
        wound_hsv = hsv[mask_bin > 0]
        h, s, v = wound_hsv[:, 0], wound_hsv[:, 1], wound_hsv[:, 2]
        
        # Granulation check (from thresholds below)
        glare_mask_calc = (s < 45) & (v > 215)
        gran_red_calc = ((h < 15) | (h > 135)) & (s > 35) & (v > 60) & (~glare_mask_calc)
        gran_pct_calc = np.sum(gran_red_calc) / max(1, len(wound_pixels) - np.sum(glare_mask_calc)) * 100
        
        if gran_pct_calc > 50:
            # If wound is mostly healthy red granulation, cap the inflammation score
            # to prevent it from falsely inflating systemic risk.
            inflammation = min(0.65, inflammation)

        n_all_pixels = len(wound_pixels)
        
        # 🧪 NOVELTY: Filter Specular Highlights (Glare/Flash)
        # Clinical: Camera flash creates bright white spots (S~0, V~255)
        # These are NOT tissue and should be excluded from percentages.
        # Expanded to catch softer edges of reflections
        glare_mask = (s < 45) & (v > 215) # More inclusive glare filter
        n_glare = np.sum(glare_mask)
        n_pixels = max(1, n_all_pixels - n_glare) # Denominator excludes glare

        # Necrotic tissue: dark AND/OR desaturated tissue
        # Tightened V < 80 -> V < 70 to avoid shadow misclassification
        necrotic_dark = (v < 70) & (s < 50) & (~glare_mask)
        # Narrowed brown range to avoid skin tones (H 12-16)
        necrotic_brown = (v < 100) & (h >= 12) & (h <= 16) & (s < 80) & (~glare_mask)
        # Ensure it's not clinically insignificant noise
        necrotic_count = np.sum(necrotic_dark | necrotic_brown)
        necrotic = float(necrotic_count / n_pixels * 100)

        # Slough: yellowish, pale yellow, tan
        # Hue floor set to 25 to capture real slough after WB normalization
        slough_yellow = (h >= 25) & (h <= 55) & (s > 60) & (v > 120) & (~glare_mask)
        # Tightened pale slough to avoid skin highlights (V > 220, S < 25)
        slough_pale = (s < 25) & (s > 10) & (v > 220) & (h > 20) & (~glare_mask)
        infection = float(np.sum(slough_yellow | slough_pale) / n_pixels * 100)

        # Granulation tissue: beefy red, pink, purplish-red
        # Expanded Hue to >135 to catch purplish tones in healing tissue
        gran_red = ((h < 15) | (h > 135)) & (s > 35) & (v > 60) & (~glare_mask)
        granulation = float(np.sum(gran_red) / n_pixels * 100)

        # Color entropy (variability = complexity)
        hist_r = np.histogram(wound_pixels[:, 0], bins=32, range=(0, 256))[0]
        hist_g = np.histogram(wound_pixels[:, 1], bins=32, range=(0, 256))[0]
        hist_b = np.histogram(wound_pixels[:, 2], bins=32, range=(0, 256))[0]
        hist_all = np.concatenate([hist_r, hist_g, hist_b]).astype(float)
        hist_all = hist_all / (hist_all.sum() + 1e-7)
        color_entropy = float(-np.sum(hist_all * np.log2(hist_all + 1e-10)))

        # Color standard deviation
        color_std = float(wound_pixels.astype(float).std())

        return {
            "mean_r": round(mean_r, 1),
            "mean_g": round(mean_g, 1),
            "mean_b": round(mean_b, 1),
            "red_ratio": round(red_ratio, 3),
            "green_ratio": round(green_ratio, 3),
            "blue_ratio": round(blue_ratio, 3),
            "inflammation_score": round(inflammation, 3),
            "necrosis_pct": round(necrotic, 2),
            "infection_pct": round(infection, 2),
            "granulation_pct": round(granulation, 2),
            "color_entropy": round(color_entropy, 3),
            "color_std": round(color_std, 2),
        }

    # =========================================================
    # C. TEXTURE BIOMARKERS
    # =========================================================
    @staticmethod
    def extract_texture(image_rgb: np.ndarray,
                        mask_bin: np.ndarray) -> Dict[str, Any]:
        """
        Extract texture features from wound region using GLCM.

        Medical relevance:
          - High contrast → rough/damaged tissue
          - Low homogeneity → irregular texture (poor healing)
          - High entropy → complex/disordered tissue
        """
        if mask_bin.sum() == 0:
            return {
                "glcm_contrast": 0, "glcm_correlation": 0,
                "glcm_energy": 0, "glcm_homogeneity": 0,
                "shannon_entropy": 0, "mean_gradient": 0,
                "texture_uniformity": 0,
            }

        # Convert to grayscale
        gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)

        # Crop to wound bounding box for efficiency
        coords = np.argwhere(mask_bin > 0)
        y_min, x_min = coords.min(axis=0)
        y_max, x_max = coords.max(axis=0)
        crop_gray = gray[y_min:y_max + 1, x_min:x_max + 1]
        crop_mask = mask_bin[y_min:y_max + 1, x_min:x_max + 1]

        # Apply mask (set non-wound to median to avoid edge artifacts)
        median_val = int(np.median(crop_gray[crop_mask > 0]))
        masked_gray = np.where(crop_mask > 0, crop_gray, median_val)

        # ---- GLCM (manual computation, no skimage dependency) ----
        glcm_features = FeatureEngine._compute_glcm(masked_gray)

        # ---- Shannon entropy ----
        wound_vals = gray[mask_bin > 0]
        hist = np.histogram(wound_vals, bins=64, range=(0, 256))[0].astype(float)
        hist = hist / (hist.sum() + 1e-7)
        entropy = float(-np.sum(hist * np.log2(hist + 1e-10)))

        # ---- Mean gradient magnitude ----
        sobelx = cv2.Sobel(masked_gray, cv2.CV_64F, 1, 0, ksize=3)
        sobely = cv2.Sobel(masked_gray, cv2.CV_64F, 0, 1, ksize=3)
        gradient = np.sqrt(sobelx ** 2 + sobely ** 2)
        mean_gradient = float(gradient[crop_mask > 0].mean()) if crop_mask.sum() > 0 else 0

        # ---- Texture uniformity (inverse of variance) ----
        tex_var = float(wound_vals.astype(float).var())
        uniformity = 1.0 / (1.0 + tex_var / 1000.0)

        return {
            "glcm_contrast": round(glcm_features["contrast"], 3),
            "glcm_correlation": round(glcm_features["correlation"], 3),
            "glcm_energy": round(glcm_features["energy"], 3),
            "glcm_homogeneity": round(glcm_features["homogeneity"], 3),
            "shannon_entropy": round(entropy, 3),
            "mean_gradient": round(mean_gradient, 2),
            "texture_uniformity": round(uniformity, 4),
        }

    @staticmethod
    def _compute_glcm(gray_img: np.ndarray, distance: int = 1,
                      levels: int = 32) -> Dict[str, float]:
        """Compute GLCM features without scikit-image dependency."""
        # Quantize to fewer levels
        quantized = (gray_img.astype(float) / 256.0 * levels).astype(int)
        quantized = np.clip(quantized, 0, levels - 1)

        # Build co-occurrence matrix (horizontal)
        glcm = np.zeros((levels, levels), dtype=float)
        h, w = quantized.shape
        for dy, dx in [(0, distance), (distance, 0)]:
            for y in range(h - dy):
                for x in range(w - dx):
                    i, j = quantized[y, x], quantized[y + dy, x + dx]
                    glcm[i, j] += 1
                    glcm[j, i] += 1

        # Normalize
        total = glcm.sum()
        if total > 0:
            glcm = glcm / total

        # Compute features
        ii, jj = np.meshgrid(range(levels), range(levels), indexing='ij')
        ii = ii.astype(float)
        jj = jj.astype(float)

        # Contrast
        contrast = float(np.sum((ii - jj) ** 2 * glcm))

        # Correlation
        mu_i = np.sum(ii * glcm)
        mu_j = np.sum(jj * glcm)
        sigma_i = np.sqrt(np.sum((ii - mu_i) ** 2 * glcm))
        sigma_j = np.sqrt(np.sum((jj - mu_j) ** 2 * glcm))
        if sigma_i > 0 and sigma_j > 0:
            correlation = float(np.sum((ii - mu_i) * (jj - mu_j) * glcm) /
                                (sigma_i * sigma_j))
        else:
            correlation = 0.0

        # Energy
        energy = float(np.sum(glcm ** 2))

        # Homogeneity
        homogeneity = float(np.sum(glcm / (1 + np.abs(ii - jj))))

        return {
            "contrast": contrast,
            "correlation": correlation,
            "energy": energy,
            "homogeneity": homogeneity,
        }
