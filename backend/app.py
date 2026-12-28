from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api.upload import router as upload_router
from backend.api.explain import router as explain_router
from backend.api.highlight import router as highlight_router
from backend.api.analyze import router as analyze_router
from backend.api.url import router as url_router
from backend.services.detector import load_model


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Loading takes a few seconds, so do it before the first request.
    load_model()
    yield


app = FastAPI(
    title="SentinelAI API",
    version="1.0.0",
    lifespan=lifespan
)

# Allow frontend/browser extension
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict later
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analyze_router, prefix="/api")
app.include_router(upload_router, prefix="/api")
app.include_router(explain_router, prefix="/api")
app.include_router(
    highlight_router,
    prefix="/api"
)
app.include_router(
    url_router,
    prefix="/api"
)