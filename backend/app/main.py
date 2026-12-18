from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from backend.app.api.routes_channel import router as channel_router
from backend.app.api.routes_officer import router as officer_router
from backend.app.api.routes_schemes import router as schemes_router
from backend.app.config import settings
from backend.app.core.eligibility import sync_schemes_to_db
from backend.app.core.trainer import get_trainer
from backend.app.db.database import Base, SessionLocal, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        sync_schemes_to_db(db)
    finally:
        db.close()
    get_trainer()
    yield


app = FastAPI(title="Krishi Sahayak API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/media", StaticFiles(directory=str(settings.media_dir)), name="media")
app.include_router(channel_router)
app.include_router(officer_router)
app.include_router(schemes_router)


@app.get("/api/health")
def health():
    return {"status": "ok", "app_env": settings.app_env, "llm_provider": settings.llm_provider}


frontend_dist = settings.root_dir / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
