from __future__ import annotations

from pypddlengine.engine.execution.execution_components.ground_atom import GroundAtom


class TestGroundAtom:
    def test_equality_same_case(self) -> None:
        a = GroundAtom("on", ("a", "b"))
        b = GroundAtom("on", ("a", "b"))
        assert a == b

    def test_equality_different_case(self) -> None:
        a = GroundAtom("On", ("A", "B"))
        b = GroundAtom("on", ("a", "b"))
        assert a == b

    def test_inequality_different_predicate(self) -> None:
        a = GroundAtom("on", ("a", "b"))
        b = GroundAtom("clear", ("a",))
        assert a != b

    def test_inequality_different_args(self) -> None:
        a = GroundAtom("on", ("a", "b"))
        b = GroundAtom("on", ("b", "a"))
        assert a != b

    def test_hash_case_insensitive(self) -> None:
        a = GroundAtom("On", ("A", "B"))
        b = GroundAtom("on", ("a", "b"))
        assert hash(a) == hash(b)

    def test_hash_usable_in_set(self) -> None:
        a = GroundAtom("on", ("a", "b"))
        b = GroundAtom("On", ("A", "B"))
        s = {a}
        assert b in s

    def test_repr(self) -> None:
        atom = GroundAtom("on", ("a", "b"))
        assert "on" in repr(atom)
        assert "a" in repr(atom)

    def test_ordering(self) -> None:
        a = GroundAtom("clear", ("a",))
        b = GroundAtom("on", ("a", "b"))
        assert a < b  # "clear" < "on" alphabetically

    def test_not_equal_to_non_ground_atom(self) -> None:
        atom = GroundAtom("on", ("a", "b"))
        assert atom != "on(a, b)"
        assert atom != 42

    def test_tuple_args_from_list(self) -> None:
        atom = GroundAtom("on", ["a", "b"])
        assert atom.args == ("a", "b")
