"""
Main FastAPI application entry point for Wound Healing Risk Prediction System
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

from app.api import images, wounds, sessions, stability, risk, segmentation
from app.database import engine, Base

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Wound Healing Risk Prediction System",
    description="Medical-grade wound area measurement and risk assessment API",
    version="1.0.0"
)

# CORS middleware for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all for debugging
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create uploads directory if it doesn't exist
os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Include routers
app.include_router(images.router, prefix="/api/images", tags=["images"])
app.include_router(sessions.router, prefix="/api/sessions", tags=["sessions"])
app.include_router(wounds.router, prefix="/api/wounds", tags=["wounds"])
app.include_router(stability.router, prefix="/api/stability", tags=["stability"])
app.include_router(risk.router, prefix="/api/risk", tags=["risk"])
app.include_router(segmentation.router, prefix="/api/ai", tags=["ai-segmentation"])


@app.get("/")
async def root():
    return {"message": "Wound Healing Risk Prediction System API", "version": "1.0.0"}


@app.get("/api/health")
async def health_check():
    return {"status": "healthy"}

