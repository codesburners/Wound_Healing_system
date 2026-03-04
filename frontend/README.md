# Wound Healing Risk Prediction System - Frontend

## Setup

1. **Install dependencies:**
```bash
npm install
```

2. **Configure API URL:**
   - Create `.env.local` file
   - Add: `NEXT_PUBLIC_API_URL=http://localhost:8000`

3. **Run development server:**
```bash
npm run dev
```

The frontend will be available at `http://localhost:3000`

## Features

### Dashboard
- View all wound sessions
- See measurement history with stability and risk scores
- Visual trend charts comparing actual vs expected healing
- Color-coded risk alerts

### Measurement
- Upload wound images
- Draw wound boundaries on canvas
- Submit measurements with automatic stability and risk assessment

## Architecture

- **pages/index.js**: Main dashboard with session management
- **pages/measurement.js**: Image upload and annotation interface

Future enhancements:
- Replace simple canvas charts with Recharts library
- Add image marker detection visualization
- Add measurement editing capabilities

