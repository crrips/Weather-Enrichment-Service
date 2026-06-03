import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.geocoding import resolve_city_name
from app.models.city import City
from app.schemas.city import CityCreate, CityResponse
from app.tasks.weather import fetch_weather

router = APIRouter(prefix="/cities", tags=["cities"])


def _city_response(city: City) -> CityResponse:
    latest = city.weather_snapshots[0] if city.weather_snapshots else None
    return CityResponse(
        id=city.id,
        name=city.name,
        created_at=city.created_at,
        latest_weather=latest,
    )


@router.get("/", response_model=list[CityResponse])
def list_cities(db: Session = Depends(get_db)):
    cities = db.query(City).all()
    return [_city_response(c) for c in cities]


@router.post("/", response_model=CityResponse, status_code=status.HTTP_201_CREATED)
def add_city(payload: CityCreate, db: Session = Depends(get_db)):
    try:
        canonical_name = resolve_city_name(payload.name)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"City '{payload.name}' not found")
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Geocoding service unavailable")

    existing = db.query(City).filter(func.lower(City.name) == canonical_name.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="City already exists")

    city = City(name=canonical_name)
    db.add(city)
    db.commit()
    db.refresh(city)

    fetch_weather.delay(city.id, city.name)

    return _city_response(city)


@router.post("/{city_id}/refresh", status_code=status.HTTP_202_ACCEPTED)
def refresh_weather(city_id: int, db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found")

    fetch_weather.delay(city.id, city.name)
    return {"detail": "Weather refresh enqueued"}


@router.delete("/{city_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_city(city_id: int, db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found")

    db.delete(city)
    db.commit()
    return None
