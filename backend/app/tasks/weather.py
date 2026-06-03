import httpx

from app.core.celery_app import celery_app
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.city import WeatherSnapshot

WEATHER_DESCRIPTIONS = {
    0: "Clear sky",
    1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Icy fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    61: "Slight rain", 63: "Rain", 65: "Heavy rain",
    71: "Slight snow", 73: "Snow", 75: "Heavy snow",
    80: "Slight showers", 81: "Showers", 82: "Heavy showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
}


def _geocode(client: httpx.Client, city_name: str) -> tuple[float, float]:
    response = client.get(
        f"{settings.geocoding_url}/search",
        params={"name": city_name, "count": 1, "language": "en", "format": "json"},
        timeout=10,
    )
    response.raise_for_status()
    results = response.json().get("results")
    if not results:
        raise ValueError(f"City not found: {city_name}")
    return results[0]["latitude"], results[0]["longitude"]


@celery_app.task(bind=True, max_retries=3, default_retry_delay=30)
def fetch_weather(self, city_id: int, city_name: str) -> None:
    try:
        with httpx.Client() as client:
            lat, lon = _geocode(client, city_name)

            response = client.get(
                f"{settings.open_meteo_url}/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,weathercode",
                    "temperature_unit": "celsius",
                },
                timeout=10,
            )
            response.raise_for_status()
            current = response.json()["current"]

        weather_code = current.get("weathercode", 0)
        snapshot = WeatherSnapshot(
            city_id=city_id,
            temperature=current["temperature_2m"],
            humidity=current["relative_humidity_2m"],
            description=WEATHER_DESCRIPTIONS.get(weather_code, f"Code {weather_code}"),
        )

        with SessionLocal() as db:
            db.add(snapshot)
            db.commit()

    except Exception as exc:
        raise self.retry(exc=exc)
