"""
Area calculation engine
Medical Context: Converts manually annotated pixel coordinates to wound area in mm²
Uses the pixel-to-mm ratio from marker detection for accurate calibration
"""
import numpy as np
from typing import List, Dict, Optional, Tuple
import json


class AreaCalculator:
    """
    Calculates wound area from manual annotations
    Uses Shoelace formula for polygon area calculation
    """
    
    @staticmethod
    def calculate_area_pixels(annotation_points: List[List[float]]) -> float:
        """
        Calculate area of polygon defined by annotation points in pixel space
        Uses Shoelace formula (Gauss's area formula)
        
        Args:
            annotation_points: List of [x, y] coordinates in pixels
            
        Returns:
            Area in square pixels
        """
        if len(annotation_points) < 3:
            return 0.0
        
        # Convert to numpy array for easier computation
        points = np.array(annotation_points)
        n = len(points)
        
        # Shoelace formula: A = 0.5 * |sum(x_i * y_{i+1} - x_{i+1} * y_i)|
        area = 0.0
        for i in range(n):
            j = (i + 1) % n
            area += points[i][0] * points[j][1]
            area -= points[j][0] * points[i][1]
        
        area = abs(area) / 2.0
        
        return area
    
    @staticmethod
    def pixels_to_mm2(area_pixels: float, pixel_to_mm_ratio: float) -> float:
        """
        Convert area from square pixels to square millimeters
        
        Args:
            area_pixels: Area in square pixels
            pixel_to_mm_ratio: Conversion ratio (mm per pixel)
            
        Returns:
            Area in square millimeters
        """
        if pixel_to_mm_ratio <= 0:
            raise ValueError("pixel_to_mm_ratio must be positive")
        
        # Area conversion: square_pixels * (mm/pixel)^2 = square_mm
        area_mm2 = area_pixels * (pixel_to_mm_ratio ** 2)
        
        return area_mm2
    
    @staticmethod
    def calculate_wound_area(
        annotation_data: Dict,
        pixel_to_mm_ratio: float
    ) -> float:
        """
        Calculate wound area in mm² from annotation data
        
        Medical Context: This is the core measurement function that converts
        user-drawn boundaries to calibrated wound area measurements
        
        Args:
            annotation_data: Dictionary with "points" key containing [[x, y], ...]
            pixel_to_mm_ratio: Conversion ratio from marker detection
            
        Returns:
            Wound area in square millimeters
        """
        if pixel_to_mm_ratio <= 0:
            raise ValueError("Invalid pixel-to-mm ratio. Marker may not be detected.")
        
        points = annotation_data.get("points", [])
        if len(points) < 3:
            raise ValueError("Annotation must have at least 3 points to form a polygon")
        
        # Calculate area in pixels
        area_pixels = AreaCalculator.calculate_area_pixels(points)
        
        # Convert to mm²
        area_mm2 = AreaCalculator.pixels_to_mm2(area_pixels, pixel_to_mm_ratio)
        
        return area_mm2
    
    @staticmethod
    def validate_annotation(annotation_data: Dict) -> Tuple[bool, Optional[str]]:
        """
        Validate annotation data structure and quality
        
        Args:
            annotation_data: Dictionary with annotation data
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not isinstance(annotation_data, dict):
            return False, "Annotation data must be a dictionary"
        
        if "points" not in annotation_data:
            return False, "Annotation data must contain 'points' key"
        
        points = annotation_data["points"]
        if not isinstance(points, list):
            return False, "Points must be a list"
        
        if len(points) < 3:
            return False, "Annotation must have at least 3 points"
        
        # Validate each point is [x, y]
        for i, point in enumerate(points):
            if not isinstance(point, list) or len(point) != 2:
                return False, f"Point {i} must be [x, y] format"
            
            try:
                float(point[0])
                float(point[1])
            except (ValueError, TypeError):
                return False, f"Point {i} coordinates must be numeric"
        
        return True, None

