from __future__ import annotations

from typing import Any


def _lower_if_str(val: Any) -> Any:
    """Helper: if val is a string, return its lowercase version; otherwise, return it unchanged."""
    return val.lower() if isinstance(val, str) else val


class GroundAtom:
    def __init__(self, predicate: str, args: tuple[str, ...] | list[str]) -> None:
        """
        Initializes a ground atom with a predicate and its arguments.
        Normalizes predicate and arguments to lowercase at creation time.
        :param predicate: The name of the predicate (string)
        :param args: A tuple (or list) of arguments associated with the predicate.
        """
        self.predicate: str = predicate.lower() if isinstance(predicate, str) else predicate
        self.args: tuple[str, ...] = tuple(_lower_if_str(a) for a in args)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, GroundAtom):
            return self.predicate == other.predicate and self.args == other.args
        return False

    def __lt__(self, other: object) -> bool:
        if isinstance(other, GroundAtom):
            if self.predicate != other.predicate:
                return self.predicate < other.predicate
            return self.args < other.args
        return NotImplemented

    def __hash__(self) -> int:
        return hash((self.predicate, self.args))

    def __repr__(self) -> str:
        return f"GroundAtom({self.predicate}, {self.args})"
