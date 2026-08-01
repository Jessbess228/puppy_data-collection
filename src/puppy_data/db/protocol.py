"""Protocol for pluggable puppy storage backends."""

from typing import Protocol, Sequence

from puppy_data.db.schema import CleanPuppy


class PuppyStore(Protocol):
    def __enter__(self) -> "PuppyStore":
        ...

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        ...

    def replace_all(self, rows: Sequence[CleanPuppy]) -> int:
        """Drop/recreate table and insert all rows. Returns number inserted."""
        ...

    def fetch_all(self) -> list[dict]:
        """Return all puppies ordered by name ASC."""
        ...
