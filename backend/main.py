
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).resolve().parent / ".env")

from app.database import init_db
from app.routers.upload import router as lecture_router
from app.routers.learning import router as learning_router
from app.routers.youtube import router as youtube_router

init_db()

app = FastAPI(
    title="Lecture2Learn API",
    description="AI-powered personalized learning agent",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(lecture_router)
app.include_router(learning_router)
app.include_router(youtube_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to Lecture2Learn!",
        "status": "Backend is running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}
