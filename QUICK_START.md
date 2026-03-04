# Quick Start Guide

Get the Wound Healing Risk Prediction System running in 5 minutes.

## Prerequisites Check

```bash
# Check Python version (need 3.8+)
python --version

# Check Node.js version (need 16+)
node --version

# Check PostgreSQL
psql --version
```

## Step 1: Database Setup

```bash
# Create PostgreSQL database
createdb wound_healing_db

# Or using psql:
# psql -U postgres
# CREATE DATABASE wound_healing_db;
```

## Step 2: Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create .env file (copy and edit)
# DATABASE_URL=postgresql://postgres:postgres@localhost:5432/wound_healing_db

# Run database migrations
alembic upgrade head

# Start backend server
uvicorn main:app --reload
```

Backend should now be running at: http://localhost:8000
API docs: http://localhost:8000/docs

## Step 3: Frontend Setup

```bash
# Open new terminal
cd frontend

# Install dependencies
npm install

# Create .env.local file
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local

# Start frontend server
npm run dev
```

Frontend should now be running at: http://localhost:3000

## Step 4: Test the System

1. Open http://localhost:3000 in browser
2. Click "New Session" and create a test session
3. Click "New Measurement" to add a measurement
4. Upload a test image (should contain a 10mm square marker)
5. Draw wound boundary on the canvas
6. Submit measurement
7. View dashboard with risk assessment

## Troubleshooting

### Backend won't start
- Check PostgreSQL is running: `pg_isready`
- Verify DATABASE_URL in .env
- Check port 8000 is not in use

### Frontend won't connect
- Verify backend is running on port 8000
- Check NEXT_PUBLIC_API_URL in .env.local
- Check browser console for errors

### Database errors
- Verify database exists: `psql -l | grep wound_healing_db`
- Run migrations: `alembic upgrade head`
- Check database credentials in DATABASE_URL

### Image upload fails
- Check `backend/uploads/` directory exists
- Verify file permissions
- Check file size (default max: 10MB)

## Next Steps

- Read ARCHITECTURE.md for system design details
- Review IMPLEMENTATION_STATUS.md for feature list
- Check SETUP.md for detailed setup instructions

## Development Tips

- Backend auto-reloads on file changes (--reload flag)
- Frontend hot-reloads on file changes
- API documentation at /docs endpoint (Swagger UI)
- Check browser console and terminal for errors

