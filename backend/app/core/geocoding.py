import httpx

from app.core.config import settings


def resolve_city_name(raw_name: str) -> str:
    with httpx.Client() as client:
        response = client.get(
            f"{settings.geocoding_url}/search",
            params={"name": raw_name, "count": 1, "language": "en", "format": "json"},
            timeout=10,
        )
        response.raise_for_status()
    results = response.json().get("results")
    if not results:
        raise ValueError(f"City not found: {raw_name}")
    return results[0]["name"]
