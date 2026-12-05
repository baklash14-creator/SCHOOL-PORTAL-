"""In-memory data structures (Task 3): a dict-backed Registry and a RecordManager."""
from __future__ import annotations

from typing import Callable, Iterator


class RegistryError(ValueError):
    """Raised for duplicate ids or missing records."""


class Registry:
    """Keeps many objects in memory in a dict keyed by id (insertion-ordered)."""

    def __init__(self) -> None:
        self._items: dict[int, object] = {}

    def add(self, item) -> None:
        if item.id is None:
            item.id = max(self._items.keys(), default=0) + 1
        if item.id in self._items:
            raise RegistryError(f"An item with id {item.id} already exists.")
        self._items[item.id] = item

    def update(self, item) -> None:
        if item.id not in self._items:
            raise RegistryError(f"No item with id {item.id}.")
        self._items[item.id] = item

    def delete(self, item_id: int):
        try:
            return self._items.pop(item_id)
        except KeyError as exc:
            raise RegistryError(f"No item with id {item_id}.") from exc

    def get(self, item_id):
        return self._items.get(item_id)

    def all(self) -> list:
        return list(self._items.values())

    def find(self, predicate: Callable[[object], bool]) -> list:
        return [item for item in self._items.values() if predicate(item)]

    def clear(self) -> None:
        self._items.clear()

    def display(self) -> list[str]:
        return [str(item) for item in self._items.values()]

    def __len__(self) -> int:
        return len(self._items)

    def __iter__(self) -> Iterator:
        return iter(self._items.values())

    def __contains__(self, item_id) -> bool:
        return item_id in self._items


class RecordManager:
    """Keeps the database (repository) and the in-memory Registry in step."""

    def __init__(self, repository) -> None:
        self._repository = repository
        self._registry = Registry()

    @property
    def registry(self) -> Registry:
        return self._registry

    def load(self) -> int:
        items = self._repository.get_all()
        self._registry.clear()
        for item in items:
            self._registry.add(item)
        return len(items)

    def add(self, item):
        item.id = self._repository.add(item)  # DB first: a failed insert never reaches memory
        self._registry.add(item)
        return item

    def update(self, item) -> None:
        self._repository.update(item)
        self._registry.update(item)

    def delete(self, item_id: int) -> None:
        self._repository.delete(item_id)
        self._registry.delete(item_id)

    def display(self) -> list[str]:
        return self._registry.display()
