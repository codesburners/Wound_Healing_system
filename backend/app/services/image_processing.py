"""
Image processing service for marker detection and perspective correction
Medical Context: Digital reference markers (10mm) are used to calibrate pixel-to-mm conversion
"""
import cv2
import numpy as np
from typing import Optional, Tuple, List
import os

# Marker configuration - 10mm reference marker
MARKER_SIZE_MM = 10.0


class MarkerDetector:
    """
    Detects digital reference markers in wound images using OpenCV
    Uses contour detection and shape analysis to find square markers
    """
    
    @staticmethod
    def detect_marker(image_path: str) -> dict:
        """Detect a digital 10mm reference marker in the image from path."""
        img = cv2.imread(image_path)
        if img is None:
            return {"marker_detected": False}
        return MarkerDetector.detect_marker_array(img)

    @staticmethod
    def detect_marker_array(img: np.ndarray) -> dict:
        """
        Detect a digital 10mm reference marker in the image array
        
        Returns:
            Dictionary containing detection results
        """
        # Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Apply Gaussian blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Edge detection
        edges = cv2.Canny(blurred, 50, 150)
        
        # Find contours
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Look for square-like contours (potential markers)
        marker_corners = None
        best_confidence = 0.0
        
        for contour in contours:
            peri = cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, 0.02 * peri, True)
            
            if len(approx) == 4:
                area = cv2.contourArea(approx)
                img_area = img.shape[0] * img.shape[1]
                if area > img_area * 0.001 and area < img_area * 0.1:
                    corners = approx.reshape(4, 2).astype(np.float32)
                    side1 = np.linalg.norm(corners[0] - corners[1])
                    side2 = np.linalg.norm(corners[1] - corners[2])
                    side3 = np.linalg.norm(corners[2] - corners[3])
                    side4 = np.linalg.norm(corners[3] - corners[0])
                    
                    sides = [side1, side2, side3, side4]
                    avg_side = np.mean(sides)
                    max_diff = np.max([abs(s - avg_side) for s in sides])
                    
                    if max_diff / avg_side < 0.2:
                        confidence = 1.0 - (max_diff / avg_side)
                        if confidence > best_confidence:
                            best_confidence = confidence
                            marker_corners = corners.tolist()
        
        if marker_corners is None:
            return {"marker_detected": False}
        
        corners_array = np.array(marker_corners, dtype=np.float32)
        side_lengths = [
            np.linalg.norm(corners_array[0] - corners_array[1]),
            np.linalg.norm(corners_array[1] - corners_array[2]),
            np.linalg.norm(corners_array[2] - corners_array[3]),
            np.linalg.norm(corners_array[3] - corners_array[0])
        ]
        avg_pixel_length = np.mean(side_lengths)
        pixel_to_mm_ratio = MARKER_SIZE_MM / avg_pixel_length
        
        # Calculate perspective deviation (Novelty #1)
        # Ratio of std of sides to average side
        perspective_deviation = np.std(side_lengths) / avg_pixel_length if avg_pixel_length > 0 else 0
        
        # Create perspective transformation matrix
        marker_size_px = avg_pixel_length
        dst_points = np.array([[0, 0], [marker_size_px, 0], [marker_size_px, marker_size_px], [0, marker_size_px]], dtype=np.float32)
        perspective_matrix = cv2.getPerspectiveTransform(corners_array, dst_points)
        
        return {
            "marker_detected": True,
            "pixel_to_mm_ratio": float(pixel_to_mm_ratio),
            "marker_corners": marker_corners,
            "perspective_matrix": perspective_matrix.tolist(),
            "confidence": float(best_confidence),
            "perspective_deviation": float(perspective_deviation)
        }
    
    @staticmethod
    def apply_perspective_correction(image_path: str, perspective_matrix: List[List[float]]) -> Optional[np.ndarray]:
        """
        Apply perspective correction to the image using the transformation matrix
        
        Args:
            image_path: Path to the original image
            perspective_matrix: 3x3 perspective transformation matrix
            
        Returns:
            Corrected image as numpy array, or None if failed
        """
        img = cv2.imread(image_path)
        if img is None:
            return None
        
        matrix = np.array(perspective_matrix, dtype=np.float32)
        h, w = img.shape[:2]
        
        # Apply perspective transformation
        corrected = cv2.warpPerspective(img, matrix, (w, h))
        
        return corrected


class ImageProcessor:
    """
    Main image processing service
    """
    
    @staticmethod
    def process_image_for_measurement(image_path: str) -> dict:
        """Process an uploaded image from path."""
        detector = MarkerDetector()
        return detector.detect_marker(image_path)

    @staticmethod
    def process_image_for_measurement_array(image_rgb: np.ndarray) -> dict:
        """Process an image array for marker detection (In-memory)."""
        detector = MarkerDetector()
        # Convert RGB (used by AI) to BGR (used by CV2)
        image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
        return detector.detect_marker_array(image_bgr)

