# System Architecture

## Overview

The Wound Healing Risk Prediction System is designed as a modular, extensible platform for medical-grade wound area measurement and risk assessment.

## Design Principles

1. **Modular Services**: Each engine (area, stability, risk) is independent
2. **AI-Ready**: Architecture allows AI segmentation to be added without refactoring
3. **Medical-Grade Logic**: Literature-based healing curves and validated stability thresholds
4. **Patent-Aligned**: Clean separation of concerns for patent protection

## System Components

### Backend (FastAPI)

```
backend/
├── main.py                 # FastAPI application entry point
├── app/
│   ├── database.py        # Database configuration
│   ├── models.py          # SQLAlchemy models
│   ├── schemas.py         # Pydantic schemas
│   ├── api/               # API endpoints
│   │   ├── images.py      # Image upload & marker detection
│   │   ├── sessions.py    # Session management
│   │   ├── wounds.py      # Measurement endpoints
│   │   ├── stability.py   # Stability assessment
│   │   └── risk.py        # Risk assessment & dashboard
│   └── services/          # Core business logic
│       ├── image_processing.py  # Marker detection (OpenCV)
│       ├── area_engine.py       # Area calculation
│       ├── stability_engine.py  # Reliability assessment
│       └── risk_engine.py       # Longitudinal risk scoring
```

### Frontend (Next.js)

```
frontend/
├── pages/
│   ├── index.js           # Dashboard with session management
│   └── measurement.js     # Image upload & annotation
├── styles/
│   └── globals.css        # Tailwind CSS
└── package.json
```

## Data Flow

### Measurement Creation Flow

1. **Image Upload** (`/api/images/upload`)
   - Image saved to filesystem
   - Metadata stored (optional - can be enhanced)

2. **Marker Detection** (`/api/images/{id}/detect-marker`)
   - OpenCV contour detection
   - Pixel-to-mm ratio calculation
   - Perspective correction matrix

3. **Manual Annotation** (Frontend)
   - User draws polygon on canvas
   - Points stored as pixel coordinates

4. **Area Calculation** (`/api/wounds/measurements`)
   - Annotation validated
   - Shoelace formula for pixel area
   - Conversion to mm² using pixel-to-mm ratio

5. **Stability Assessment** (automatic)
   - Historical measurements analyzed
   - Variance and jump detection
   - Stability weight computed (0-1)
   - Acceptance/rejection decision

6. **Risk Assessment** (automatic)
   - Expected area from healing curve
   - Deviation percentage calculated
   - Risk score and tier assigned
   - Explanation generated

### Stability Engine Logic

```
Input: Current area, Previous N areas
Process:
  1. Calculate % change from last measurement
  2. If jump >15% → reduce stability weight
  3. Calculate variance across history
  4. Adjust weight based on variance
  5. If weight <0.4 → reject measurement
Output: Stability weight (0-1), is_accepted, reason
```

### Risk Engine Logic

```
Input: Actual area, Expected area, Stability weight
Process:
  1. Calculate % deviation from expected
  2. Map deviation to base risk (0-1)
  3. Adjust for stability (low stability → higher risk uncertainty)
  4. Apply persistence factor (future enhancement)
  5. Classify tier: On Track / Deviating / High Risk
Output: Risk score, Risk tier, Explanation
```

## Database Schema

### WoundSession
- `id`: Primary key
- `session_name`: Human-readable identifier
- `created_at`, `updated_at`: Timestamps
- Relationship: One-to-many with WoundMeasurement

### WoundMeasurement
- `id`: Primary key
- `session_id`: Foreign key to WoundSession
- `image_path`: File path to uploaded image
- `marker_data`: JSONB - Marker detection results
- `annotation_data`: JSONB - Polygon coordinates
- `area_mm2`: Calculated wound area
- `stability_weight`: 0-1 reliability score
- `is_accepted`: Boolean acceptance flag
- `risk_score`: 0-1 composite risk score
- `risk_tier`: "On Track" | "Deviating" | "High Risk"
- `expected_area_mm2`: Expected area from healing curve
- `deviation_percentage`: % deviation from expected
- `measured_at`: Timestamp

### HealingCurve (Future)
- Template healing curves for different wound types
- Parameters stored as JSONB for flexibility

## AI Integration Path (Phase 5 - Not Implemented)

The architecture is designed for seamless AI integration:

```
Current Flow:
  Image → Manual Annotation → Area Engine → Stability → Risk

Future AI Flow:
  Image → AI Segmentation → Polygon Coordinates → Area Engine → Stability → Risk
                                        ↑
                                  (No changes needed)
```

Key points:
- AI outputs polygon coordinates (same format as manual annotation)
- Area engine accepts any polygon input (no changes)
- Stability and risk engines operate on area values (no changes)
- Only addition needed: AI service that converts image → polygon

## Extensibility Points

1. **Marker Detection**: Can be enhanced with ArUco markers or other reference systems
2. **Healing Curves**: Multiple models supported (exponential, linear, custom)
3. **Risk Scoring**: Persistence factors and custom thresholds can be added
4. **Stability Logic**: Additional heuristics can be incorporated
5. **Image Storage**: Can be migrated to S3/cloud storage without API changes

## Medical Context

### Measurement Accuracy
- Digital reference markers (10mm) provide calibration
- Perspective correction ensures accurate measurements
- Stability engine filters unreliable measurements

### Risk Assessment
- Literature-based healing curves (exponential decay model)
- Deviation thresholds aligned with clinical practice
- Stability-weighted risk scores account for measurement uncertainty

### Longitudinal Tracking
- Time-series data enables trend analysis
- Early detection of healing complications
- Supports clinical decision-making

