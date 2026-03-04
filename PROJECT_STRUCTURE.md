# Project Structure

```
wound-healing-system/
├── backend/                      # FastAPI backend
│   ├── main.py                  # Application entry point
│   ├── requirements.txt         # Python dependencies
│   ├── alembic.ini              # Database migration config
│   ├── app/
│   │   ├── __init__.py
│   │   ├── database.py          # Database connection
│   │   ├── models.py            # SQLAlchemy models
│   │   ├── schemas.py           # Pydantic schemas
│   │   ├── api/                 # API endpoints
│   │   │   ├── __init__.py
│   │   │   ├── images.py        # Image upload & marker detection
│   │   │   ├── sessions.py      # Session management
│   │   │   ├── wounds.py        # Measurement endpoints
│   │   │   ├── stability.py     # Stability assessment
│   │   │   └── risk.py          # Risk assessment & dashboard
│   │   └── services/            # Core business logic
│   │       ├── __init__.py
│   │       ├── image_processing.py  # Marker detection (OpenCV)
│   │       ├── area_engine.py       # Area calculation (Shoelace formula)
│   │       ├── stability_engine.py  # Reliability assessment
│   │       └── risk_engine.py       # Longitudinal risk scoring
│   ├── alembic/                 # Database migrations
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       ├── __init__.py
│   │       └── 001_initial_schema.py
│   └── uploads/                 # Image upload directory (created at runtime)
│
├── frontend/                    # Next.js frontend
│   ├── pages/
│   │   ├── _app.js             # Next.js app wrapper
│   │   ├── index.js            # Dashboard (sessions list + detail view)
│   │   └── measurement.js      # Image upload & annotation
│   ├── styles/
│   │   └── globals.css         # Tailwind CSS
│   ├── package.json
│   ├── next.config.js
│   ├── tailwind.config.js
│   └── postcss.config.js
│
├── README.md                    # Main project documentation
├── SETUP.md                     # Setup instructions
├── ARCHITECTURE.md              # System architecture details
└── PROJECT_STRUCTURE.md         # This file
```

## Key Files

### Backend Core

- **main.py**: FastAPI app setup, CORS, routing
- **app/models.py**: Database models (WoundSession, WoundMeasurement, HealingCurve)
- **app/schemas.py**: Request/response validation schemas

### Services (Business Logic)

- **image_processing.py**: OpenCV-based marker detection
- **area_engine.py**: Polygon area calculation using Shoelace formula
- **stability_engine.py**: Measurement reliability assessment (15% jump threshold, variance analysis)
- **risk_engine.py**: Longitudinal risk scoring (exponential decay model, deviation-based tiers)

### API Endpoints

- **images.py**: `/api/images/upload`, `/api/images/{id}/detect-marker`
- **sessions.py**: `/api/sessions/` (CRUD operations)
- **wounds.py**: `/api/wounds/measurements` (create, get measurements)
- **stability.py**: `/api/stability/measurements/{id}/assess`
- **risk.py**: `/api/risk/sessions/{id}/dashboard`

### Frontend

- **index.js**: Main dashboard with session management and visualization
- **measurement.js**: Image upload interface with canvas-based annotation

## Data Flow

1. User uploads image → `images.py` saves file
2. Marker detection → `image_processing.py` detects 10mm marker
3. User annotates → Frontend canvas captures polygon
4. Measurement creation → `wounds.py`:
   - Calculates area (`area_engine.py`)
   - Assesses stability (`stability_engine.py`)
   - Calculates risk (`risk_engine.py`)
5. Dashboard → `risk.py` aggregates data for visualization

