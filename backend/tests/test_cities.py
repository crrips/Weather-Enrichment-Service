from datetime import datetime
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.main import app
from app.models.city import City, WeatherSnapshot

SQLALCHEMY_TEST_URL = "sqlite:///./test.db"

engine = create_engine(SQLALCHEMY_TEST_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


client = TestClient(app)


def _add_city(name: str = "Kyiv") -> dict:
    """POST /cities/ with all external calls mocked."""
    with patch("app.api.cities.resolve_city_name", return_value=name), \
         patch("app.api.cities.fetch_weather.delay"):
        return client.post("/cities/", json={"name": name})


def _seed_city_with_weather(db, name: str = "Kyiv") -> City:
    city = City(name=name)
    db.add(city)
    db.flush()
    snapshot = WeatherSnapshot(
        city_id=city.id,
        temperature=22.5,
        humidity=60,
        description="Clear sky",
        fetched_at=datetime(2024, 1, 1, 12, 0, 0),
    )
    db.add(snapshot)
    db.commit()
    db.refresh(city)
    return city


def test_list_cities_empty():
    response = client.get("/cities/")
    assert response.status_code == 200
    assert response.json() == []


def test_list_cities_returns_all(db):
    _seed_city_with_weather(db, "Kyiv")
    _seed_city_with_weather(db, "Berlin")

    response = client.get("/cities/")
    assert response.status_code == 200
    names = {c["name"] for c in response.json()}
    assert names == {"Kyiv", "Berlin"}


def test_list_cities_includes_latest_weather(db):
    _seed_city_with_weather(db, "Kyiv")

    response = client.get("/cities/")
    assert response.status_code == 200
    city = response.json()[0]
    assert city["latest_weather"] is not None
    assert city["latest_weather"]["temperature"] == 22.5
    assert city["latest_weather"]["humidity"] == 60
    assert city["latest_weather"]["description"] == "Clear sky"


def test_list_cities_no_weather_returns_null(db):
    db.add(City(name="Kyiv"))
    db.commit()

    response = client.get("/cities/")
    assert response.status_code == 200
    assert response.json()[0]["latest_weather"] is None


def test_list_cities_returns_only_latest_snapshot(db):
    city = City(name="Kyiv")
    db.add(city)
    db.flush()
    db.add(WeatherSnapshot(city_id=city.id, temperature=10.0, humidity=50, description="Rain",
                           fetched_at=datetime(2024, 1, 1, 10, 0, 0)))
    db.add(WeatherSnapshot(city_id=city.id, temperature=25.0, humidity=40, description="Sunny",
                           fetched_at=datetime(2024, 1, 1, 18, 0, 0)))
    db.commit()

    response = client.get("/cities/")
    assert response.status_code == 200
    latest = response.json()[0]["latest_weather"]
    assert latest["temperature"] == 25.0
    assert latest["description"] == "Sunny"


def test_add_city_success():
    response = _add_city("Kyiv")
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Kyiv"
    assert data["latest_weather"] is None
    assert "id" in data
    assert "created_at" in data


def test_add_city_enqueues_task():
    with patch("app.api.cities.resolve_city_name", return_value="Kyiv"), \
         patch("app.api.cities.fetch_weather.delay") as mock_delay:
        response = client.post("/cities/", json={"name": "Kyiv"})

    assert response.status_code == 201
    mock_delay.assert_called_once()
    call_args = mock_delay.call_args[0]
    assert call_args[1] == "Kyiv"


def test_add_city_name_is_normalized():
    with patch("app.api.cities.resolve_city_name", return_value="New York"), \
         patch("app.api.cities.fetch_weather.delay"):
        response = client.post("/cities/", json={"name": "  new york  "})

    assert response.status_code == 201
    assert response.json()["name"] == "New York"


def test_add_duplicate_city():
    _add_city("Kyiv")
    response = _add_city("Kyiv")
    assert response.status_code == 400
    assert "already exists" in response.json()["detail"].lower()


def test_add_city_geocoding_not_found():
    with patch("app.api.cities.resolve_city_name", side_effect=ValueError("not found")):
        response = client.post("/cities/", json={"name": "Xyznonexistent"})
    assert response.status_code == 422
    assert "not found" in response.json()["detail"].lower()


def test_add_city_geocoding_service_unavailable():
    import httpx
    with patch("app.api.cities.resolve_city_name", side_effect=httpx.HTTPError("timeout")):
        response = client.post("/cities/", json={"name": "Kyiv"})
    assert response.status_code == 503


def test_add_city_missing_name():
    response = client.post("/cities/", json={})
    assert response.status_code == 422


def test_add_city_empty_name():
    with patch("app.api.cities.resolve_city_name", side_effect=ValueError("not found")):
        response = client.post("/cities/", json={"name": "   "})
    assert response.status_code == 422


def test_refresh_weather_success(db):
    city = _seed_city_with_weather(db, "Kyiv")

    with patch("app.api.cities.fetch_weather.delay") as mock_delay:
        response = client.post(f"/cities/{city.id}/refresh")

    assert response.status_code == 202
    assert response.json() == {"detail": "Weather refresh enqueued"}
    mock_delay.assert_called_once_with(city.id, city.name)


def test_refresh_weather_not_found():
    response = client.post("/cities/999/refresh")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_delete_city_success(db):
    city = _seed_city_with_weather(db, "Kyiv")

    response = client.delete(f"/cities/{city.id}")
    assert response.status_code == 204

    response = client.get("/cities/")
    assert response.json() == []


def test_delete_city_cascades_snapshots(db):
    city = _seed_city_with_weather(db, "Kyiv")
    city_id = city.id

    client.delete(f"/cities/{city_id}")

    snapshots = db.query(WeatherSnapshot).filter(WeatherSnapshot.city_id == city_id).all()
    assert snapshots == []


def test_delete_city_not_found():
    response = client.delete("/cities/999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_city_create_strips_and_titles_name():
    from app.schemas.city import CityCreate
    schema = CityCreate(name="  kharkiv  ")
    assert schema.name == "Kharkiv"
