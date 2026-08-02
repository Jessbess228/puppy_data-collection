"""Shared schema definitions for puppy storage backends."""

from typing import TypedDict


class CleanPuppy(TypedDict):
    id: int | None
    name: str
    age: str
    size: str
    weight: str
    breeder: str
    temperament: str
    first_photo_url: str


COLUMNS: tuple[str, ...] = (
    "id",
    "name",
    "age",
    "size",
    "weight",
    "breeder",
    "temperament",
    "first_photo_url",
)

TABLE_NAME = "clean_puppies"

FETCH_ALL_SQL = f"""
SELECT {", ".join(COLUMNS)}
FROM {TABLE_NAME}
ORDER BY name ASC
"""
