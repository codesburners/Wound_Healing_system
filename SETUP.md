# Complete Setup Guide

## Prerequisites

- Python 3.8+
- Node.js 16+
- PostgreSQL 12+

## Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up database
# Create PostgreSQL database
createdb wound_healing_db

# Copy environment file
cp .env.example .env
# Edit .env and set DATABASE_URL

# Run migrations
alembic upgrade head

# Start server
uvicorn main:app --reload
```

Backend runs on: http://localhost:8000
API docs: http://localhost:8000/docs

## Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Create environment file
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local

# Start development server
npm run dev
```

Frontend runs on: http://localhost:3000

## Testing the System

1. Start backend server
2. Start frontend server
3. Open http://localhost:3000
4. Create a new session
5. Add a measurement by uploading an image and drawing the wound boundary
6. View dashboard with risk assessment

## Notes

- Image uploads are stored in `backend/uploads/`
- Marker detection uses OpenCV contour detection
- Default healing model: exponential decay with 7-day half-life
- Stability threshold: measurements with <0.4 stability weight are rejected

## Troubleshooting

**Database connection errors:**
- Verify PostgreSQL is running
- Check DATABASE_URL in .env file
- Ensure database exists: `psql -l | grep wound_healing_db`

**Import errors:**
- Ensure virtual environment is activated
- Reinstall dependencies: `pip install -r requirements.txt`

**Frontend connection errors:**
- Verify backend is running on port 8000
- Check NEXT_PUBLIC_API_URL in .env.local

