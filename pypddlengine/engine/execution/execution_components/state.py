from __future__ import annotations

from collections.abc import Iterable

from .ground_atom import GroundAtom


class State:
    def __init__(self, atoms: Iterable[GroundAtom] | None = None,
                 fluents: dict[str, float] | None = None) -> None:
        """
        Initializes the state with a set of ground atoms.
        :param atoms: An iterable of GroundAtom objects (optional)
        :param fluents: A dict mapping fluent names to numeric values (optional)
        """
        self.atoms: set[GroundAtom] = set(atoms) if atoms else set()
        self.fluents: dict[str, float] = dict(fluents) if fluents else {}

    def add_atom(self, atom: GroundAtom) -> None:
        """
        Adds a ground atom to the state.
        :param atom: A GroundAtom object
        """
        if not isinstance(atom, GroundAtom):
            raise ValueError("Only GroundAtom objects can be added to the state.")
        self.atoms.add(atom)

    def add_atoms(self, atoms: Iterable[GroundAtom]) -> None:
        """
        Adds multiple ground atoms to the state.
        :param atoms: An iterable of GroundAtom objects
        """
        for atom in atoms:
            self.add_atom(atom)

    def remove_atom(self, atom: GroundAtom) -> None:
        """
        Removes a ground atom from the state.
        :param atom: A GroundAtom object
        """
        if not isinstance(atom, GroundAtom):
            raise ValueError(
                "Only GroundAtom objects can be removed from the state.")
        self.atoms.discard(atom)

    def remove_atoms(self, atoms: Iterable[GroundAtom]) -> None:
        """
        Removes multiple ground atoms from the state.
        :param atoms: An iterable of GroundAtom objects
        """
        for atom in atoms:
            self.remove_atom(atom)

    def get_fluent(self, name: str) -> float:
        """
        Returns the value of a numeric fluent.
        :param name: The fluent name (e.g. "total-cost" or "distance loc1 loc2")
        :return: The fluent value, or 0.0 if not set
        """
        return self.fluents.get(name, 0.0)

    def set_fluent(self, name: str, value: float) -> None:
        """
        Sets the value of a numeric fluent.
        :param name: The fluent name
        :param value: The numeric value to set
        """
        self.fluents[name] = value

    def has_atom(self, atom: GroundAtom) -> bool:
        """
        Checks if a ground atom exists in the state.
        :param atom: A GroundAtom object to check
        :return: True if the ground atom exists, False otherwise
        """
        if not isinstance(atom, GroundAtom):
            raise ValueError(
                "Only GroundAtom objects can be checked in the state.")
        return atom in self.atoms

    def copy(self) -> State:
        """
        Returns a copy of the current state.
        :return: A new State object with a copy of the atoms
        """
        new_state = State(self.atoms.copy())
        new_state.fluents = dict(self.fluents)
        return new_state

    def __eq__(self, other: object) -> bool:
        """
        Checks if two states are equal based on their atoms.
        :param other: Another State object to compare with
        :return: True if the states are equal, False otherwise
        """
        if not isinstance(other, State):
            return False
        return self.atoms == other.atoms and self.fluents == other.fluents

    def __hash__(self) -> int:
        """
        Returns a hash based on the atoms in the state.
        :return: Hash of the state for use in sets and dictionaries
        """
        return hash((frozenset(self.atoms),
                     frozenset(self.fluents.items())))

    def __repr__(self) -> str:
        """
        String representation of the state.
        :return: A string representing the sorted atoms in the state
        """
        fluent_str = f", fluents={self.fluents}" if self.fluents else ""
        return f"State({sorted(self.atoms)}{fluent_str})"
