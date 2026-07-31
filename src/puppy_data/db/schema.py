"""Shared schema definitions for puppy storage backends."""

from typing import TypedDict


class CleanPuppy(TypedDict):
    id: int | None
    name: str
    age: str
    color: str
    size: str
    weight: str
    coat: str
    breeder: str
    match_score: int
    first_photo_url: str


COLUMNS: tuple[str, ...] = (
    "id",
    "name",
    "age",
    "color",
    "size",
    "weight",
    "coat",
    "breeder",
    "match_score",
    "first_photo_url",
)

TABLE_NAME = "clean_puppies"

FETCH_RANKED_SQL = f"""
SELECT {", ".join(COLUMNS)}
FROM {TABLE_NAME}
ORDER BY match_score DESC, name ASC
"""
