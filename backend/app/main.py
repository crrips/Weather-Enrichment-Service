from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.cities import router as cities_router

app = FastAPI(title="Weather Enrichment Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cities_router)


@app.get("/health")
def health():
    return {"status": "ok"}
