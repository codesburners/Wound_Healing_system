# Wound Healing Risk Prediction System - Backend

## Setup

1. **Install dependencies:**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

2. **Configure database:**
   - Install PostgreSQL
   - Create a database: `createdb wound_healing_db`
   - Copy `.env.example` to `.env` and update DATABASE_URL

3. **Run migrations:**
```bash
alembic upgrade head
```

4. **Start the server:**
```bash
uvicorn main:app --reload
```

The API will be available at `http://localhost:8000`

API documentation available at `http://localhost:8000/docs`

## Architecture

### Services

- **image_processing.py**: Marker detection and perspective correction
- **area_engine.py**: Wound area calculation from annotations
- **stability_engine.py**: Measurement reliability assessment
- **risk_engine.py**: Longitudinal risk scoring based on healing curves

### API Endpoints

- `/api/images/upload` - Upload wound images
- `/api/images/{image_id}/detect-marker` - Detect reference marker
- `/api/sessions/` - Manage wound sessions
- `/api/wounds/measurements` - Create and retrieve measurements
- `/api/stability/measurements/{id}/assess` - Assess measurement stability
- `/api/risk/sessions/{id}/dashboard` - Get dashboard data

### Database Models

- **WoundSession**: Represents a wound being tracked over time
- **WoundMeasurement**: Individual measurements with area, stability, and risk data
- **HealingCurve**: Literature-based healing curve templates (for future use)

## Medical Logic

### Stability Engine
- Analyzes variance in measurement history
- Flags sudden jumps >15% as potentially unreliable
- Rejects measurements with stability weight <0.4

### Risk Engine
- Uses exponential decay model for expected healing (50% reduction per week default)
- Compares actual vs expected area
- Risk tiers: On Track (<20% deviation), Deviating (20-40%), High Risk (>40%)
- Incorporates stability weight into risk score

## Future AI Integration

The architecture is designed so AI segmentation can be added by:
1. Adding AI service that outputs polygon coordinates
2. Feeding AI output to existing `area_engine` (no changes needed)
3. Stability and risk engines remain unchanged

