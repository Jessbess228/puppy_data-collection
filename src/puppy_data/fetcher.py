"""Fetch dog breed images from The Dog API."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import random
import re
from pathlib import Path
from threading import Event

import requests

from puppy_data.config import MAX_PUPPIES, RAW_JSON_PATH

logger = logging.getLogger(__name__)

IMAGES_URL = "https://api.thedogapi.com/v1/images/search"
BREEDS_URL = "https://api.thedogapi.com/v1/breeds"
IMAGE_CDN = "https://cdn2.thedogapi.com/images"


def _size_from_weight(weight_metric: str | None) -> str | None:
    """Classify size from breed weight.metric like '6 - 12' (kg)."""
    if not weight_metric:
        return None
    nums = [float(n) for n in re.findall(r"(\d+(?:\.\d+)?)", weight_metric)]
    if not nums:
        return None
    max_kg = max(nums)
    if max_kg <= 10:
        return "Small"
    if max_kg <= 25:
        return "Medium"
    if max_kg <= 40:
        return "Large"
    return "XLarge"


def _coat_from_breed(breed: dict) -> str | None:
    text = " ".join(
        filter(
            None,
            [
                breed.get("temperament"),
                breed.get("bred_for"),
                breed.get("breed_group"),
                breed.get("name"),
            ],
        )
    ).lower()
    if "long" in text or "longhair" in text or "long-haired" in text:
        return "Long"
    if "wire" in text:
        return "Wire"
    if "short" in text or "smooth" in text:
        return "Short"
    return None


def _stable_int_id(raw_id: object, fallback: object = None) -> int | None:
    """Map API ids (int or string) to CleanPuppy int ids."""
    if isinstance(raw_id, int):
        return raw_id
    if isinstance(raw_id, str) and raw_id.isdigit():
        return int(raw_id)
    if isinstance(raw_id, str) and raw_id:
        digest = hashlib.sha256(raw_id.encode("utf-8")).hexdigest()
        return int(digest[:12], 16) % (10**9)
    if isinstance(fallback, int):
        return fallback
    return None


def _photo_from_breed(breed: dict) -> str | None:
    image = breed.get("image")
    if isinstance(image, dict) and image.get("url"):
        return image["url"]
    ref = breed.get("reference_image_id")
    if ref:
        return f"{IMAGE_CDN}/{ref}.jpg"
    return None


def normalize_image(item: dict) -> dict | None:
    """Normalize an images/search result; return None if no breed metadata."""
    breeds = item.get("breeds") or []
    if not breeds:
        return None
    breed = breeds[0]
    weight = (breed.get("weight") or {}).get("metric")
    photo = item.get("url")

    return {
        "id": _stable_int_id(item.get("id"), breed.get("id")),
        "name": breed.get("name"),
        "age": breed.get("life_span"),
        "color": None,
        "size": _size_from_weight(weight),
        "coat": _coat_from_breed(breed),
        "breeder": breed.get("breed_group") or breed.get("origin"),
        "weight": f"{weight} kg" if weight else None,
        "first_photo_url": photo,
        "source_page": photo,
    }


def normalize_breed(breed: dict) -> dict:
    """Normalize a /breeds row (fallback when images lack breed data)."""
    weight = (breed.get("weight") or {}).get("metric")
    photo = _photo_from_breed(breed)

    return {
        "id": breed.get("id"),
        "name": breed.get("name"),
        "age": breed.get("life_span"),
        "color": None,
        "size": _size_from_weight(weight),
        "coat": _coat_from_breed(breed),
        "breeder": breed.get("breed_group") or breed.get("origin"),
        "weight": f"{weight} kg" if weight else None,
        "first_photo_url": photo,
        "source_page": photo,
    }


def save_data(data: list[dict], file_path: str | Path | None = None) -> None:
    out = RAW_JSON_PATH if file_path is None else Path(file_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    logger.info("Saved %s dog profiles to %s", len(data), out)


def _log_found(count: int) -> None:
    label = "dog" if count == 1 else "dogs"
    logger.info("Found %s %s", count, label)


def _fetch_from_images(session: requests.Session, api_key: str, stop: Event) -> list[dict]:
    """Primary path: GET /v1/images/search?has_breeds=1."""
    limit = min(max(MAX_PUPPIES, 1), 25)
    response = session.get(
        IMAGES_URL,
        headers={"x-api-key": api_key},
        params={"limit": limit, "has_breeds": 1},
        timeout=30,
    )
    response.raise_for_status()
    images = response.json()
    if not isinstance(images, list):
        raise ValueError(f"Unexpected Dog API images response: {images!r}")

    results: list[dict] = []
    for item in images:
        if stop.is_set() or len(results) >= MAX_PUPPIES:
            break
        normalized = normalize_image(item)
        if normalized is None:
            continue
        results.append(normalized)
        _log_found(len(results))
    return results


def _fetch_from_breeds(session: requests.Session, api_key: str, stop: Event) -> list[dict]:
    """Fallback: GET /v1/breeds when images lack attached breed objects."""
    response = session.get(
        BREEDS_URL,
        headers={"x-api-key": api_key},
        timeout=30,
    )
    response.raise_for_status()
    breeds = response.json()
    if not isinstance(breeds, list):
        raise ValueError(f"Unexpected Dog API breeds response: {breeds!r}")

    sample = random.sample(breeds, k=min(MAX_PUPPIES, len(breeds)))
    results: list[dict] = []
    for breed in sample:
        if stop.is_set() or len(results) >= MAX_PUPPIES:
            break
        results.append(normalize_breed(breed))
        _log_found(len(results))
    return results


def fetch_puppies(stop_event: Event | None = None) -> None:
    """Fetch up to MAX_PUPPIES profiles from The Dog API and write raw JSON."""
    stop = stop_event or Event()
    api_key = (os.getenv("THE_DOG_API_KEY") or "").strip()
    if not api_key:
        raise ValueError(
            "THE_DOG_API_KEY must be set in the environment (see .env.example)."
        )

    with requests.Session() as session:
        results = _fetch_from_images(session, api_key, stop)
        if not results and not stop.is_set():
            logger.info(
                "images/search returned no breed metadata; falling back to /v1/breeds"
            )
            results = _fetch_from_breeds(session, api_key, stop)

    if results:
        save_data(results)
    elif stop.is_set():
        logger.info("Shutdown before any profiles were fetched; nothing to save.")
    else:
        logger.warning("No breed images returned from The Dog API.")
