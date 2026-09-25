from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import meetings

app = FastAPI(title="AutoMinute API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meetings.router)


@app.get("/")
def read_root():
    return {"message": "AutoMinute backend is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}