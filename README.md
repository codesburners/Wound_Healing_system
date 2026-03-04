# AI Wound Healing Risk Prediction System

A medical-grade wound healing risk prediction system that measures wound area from uploaded images, tracks healing progress longitudinally, detects unreliable measurements, and generates risk alerts based on deviation from expected healing patterns.

## Quick Start

See [QUICK_START.md](./QUICK_START.md) for a 5-minute setup guide.

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --reload

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

Visit http://localhost:3000 to use the application.

## Tech Stack

- **Frontend**: Next.js (React), Tailwind CSS, Canvas/SVG
- **Backend**: Python, FastAPI
- **Image Processing**: OpenCV, NumPy
- **Database**: PostgreSQL with JSONB for time-series data
- **AI (Future)**: PyTorch, U-Net/DeepLabV3+ (NOT IMPLEMENTED - Phase 5)

## Phased Implementation

### Phase 1: Core System (NO AI)
- Image upload API
- Digital reference marker detection
- Perspective correction
- Manual wound annotation
- Area calculation engine

### Phase 2: Stability Engine
- Measurement reliability detection
- Stability weight calculation (0-1)
- Measurement acceptance/rejection logic

### Phase 3: Longitudinal Prognostic Logic
- Literature-based healing curve modeling
- Deviation calculation from expected healing
- Composite risk score generation
- Risk tier classification (On Track / Deviating / High Risk)

### Phase 4: Dashboard
- Expected vs Actual trend graphs
- Color-coded alerts
- Explainability text for risk assessments

### Phase 5: AI Integration (Future - NOT IMPLEMENTED)
- AI segmentation with U-Net/DeepLabV3+
- Seamless integration with existing pipeline

## Documentation

- **[QUICK_START.md](./QUICK_START.md)** - Get started in 5 minutes
- **[SETUP.md](./SETUP.md)** - Detailed setup instructions
- **[ARCHITECTURE.md](./ARCHITECTURE.md)** - System architecture and design
- **[PROJECT_STRUCTURE.md](./PROJECT_STRUCTURE.md)** - File structure overview
- **[IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md)** - Feature completion status
- **[backend/README.md](./backend/README.md)** - Backend-specific documentation
- **[frontend/README.md](./frontend/README.md)** - Frontend-specific documentation

## Architecture

The system is modular with separate services:
- `image_processing` - Marker detection, perspective correction
- `area_engine` - Wound area calculation
- `stability_engine` - Measurement reliability assessment
- `risk_engine` - Longitudinal risk scoring

This architecture allows AI segmentation to be added later without refactoring the core logic.

## Key Features

✅ **Phase 1 - Core System** (Complete)
- Image upload with marker detection
- Manual wound boundary annotation
- Accurate area calculation in mm²
- Perspective correction

✅ **Phase 2 - Stability Engine** (Complete)
- Reliability assessment of measurements
- Automatic rejection of unreliable data
- Variance and jump detection

✅ **Phase 3 - Risk Assessment** (Complete)
- Literature-based healing curve modeling
- Deviation detection from expected healing
- Risk tier classification (On Track / Deviating / High Risk)

✅ **Phase 4 - Dashboard** (Complete)
- Visual trend charts
- Color-coded risk alerts
- Measurement history tracking

❌ **Phase 5 - AI Integration** (Not Implemented - As Requested)
- Architecture ready for AI segmentation
- No changes needed to existing engines

## Important Notes

- **NO AI in MVP**: Manual annotation only (Phase 5 not implemented)
- **NO physical markers**: Digital reference markers (10mm square) only
- **Modular design**: Easy to extend with AI later without refactoring
- **Medical-grade logic**: Literature-based healing curves and validated stability thresholds
- **Patent-aligned**: Clean separation of concerns for intellectual property protection

## API Endpoints

- `POST /api/images/upload` - Upload wound images
- `GET /api/images/{id}/detect-marker` - Detect reference marker
- `GET /api/sessions/` - List/create wound sessions
- `POST /api/wounds/measurements` - Create measurements
- `GET /api/risk/sessions/{id}/dashboard` - Get dashboard data

Full API documentation: http://localhost:8000/docs (when backend is running)

## License & Usage

This is a medical-grade prototype system. Ensure proper validation and testing before clinical use.

