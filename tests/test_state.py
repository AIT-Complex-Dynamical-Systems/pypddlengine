from __future__ import annotations

import pytest
from pypddlengine.engine.execution.execution_components.state import State
from pypddlengine.engine.execution.execution_components.ground_atom import GroundAtom


class TestState:
    def test_empty_state(self) -> None:
        state = State()
        assert len(state.atoms) == 0

    def test_add_atom(self) -> None:
        state = State()
        atom = GroundAtom("on", ("a", "b"))
        state.add_atom(atom)
        assert atom in state.atoms

    def test_add_non_ground_atom_raises(self) -> None:
        state = State()
        with pytest.raises(ValueError):
            state.add_atom("not a ground atom")

    def test_remove_atom(self) -> None:
        atom = GroundAtom("on", ("a", "b"))
        state = State([atom])
        state.remove_atom(atom)
        assert atom not in state.atoms

    def test_remove_nonexistent_atom(self) -> None:
        state = State()
        atom = GroundAtom("on", ("a", "b"))
        state.remove_atom(atom)  # discard, should not raise

    def test_has_atom(self) -> None:
        atom = GroundAtom("on", ("a", "b"))
        state = State([atom])
        assert state.has_atom(atom)

    def test_has_atom_false(self) -> None:
        state = State()
        atom = GroundAtom("on", ("a", "b"))
        assert not state.has_atom(atom)

    def test_has_atom_non_ground_atom_raises(self) -> None:
        state = State()
        with pytest.raises(ValueError):
            state.has_atom("not a ground atom")

    def test_copy(self) -> None:
        atom = GroundAtom("on", ("a", "b"))
        state = State([atom])
        copied = state.copy()
        assert copied == state
        # Mutating the copy should not affect the original
        copied.add_atom(GroundAtom("clear", ("c",)))
        assert copied != state

    def test_equality(self) -> None:
        atoms = [GroundAtom("on", ("a", "b")), GroundAtom("clear", ("a",))]
        s1 = State(atoms)
        s2 = State(atoms)
        assert s1 == s2

    def test_inequality(self) -> None:
        s1 = State([GroundAtom("on", ("a", "b"))])
        s2 = State([GroundAtom("clear", ("a",))])
        assert s1 != s2

    def test_not_equal_to_non_state(self) -> None:
        state = State()
        assert state != "not a state"

    def test_hash(self) -> None:
        atoms = [GroundAtom("on", ("a", "b"))]
        s1 = State(atoms)
        s2 = State(atoms)
        assert hash(s1) == hash(s2)

    def test_add_atoms(self) -> None:
        state = State()
        atoms = [GroundAtom("on", ("a", "b")), GroundAtom("clear", ("a",))]
        state.add_atoms(atoms)
        assert len(state.atoms) == 2

    def test_remove_atoms(self) -> None:
        atoms = [GroundAtom("on", ("a", "b")), GroundAtom("clear", ("a",))]
        state = State(atoms)
        state.remove_atoms(atoms)
        assert len(state.atoms) == 0

    def test_repr(self) -> None:
        state = State([GroundAtom("on", ("a", "b"))])
        assert "State" in repr(state)
