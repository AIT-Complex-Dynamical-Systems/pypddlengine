from __future__ import annotations

from pypddlengine.engine.parser.pddl_plan_parser import PDDLPlanParser


class TestPlanParser:
    def test_plain_format(self) -> None:
        plan = "pick-up a\nstack a b"
        result = PDDLPlanParser(plan).parse()
        assert result == [("pick-up", ("a",)), ("stack", ("a", "b"))]

    def test_parenthesized_format(self) -> None:
        plan = "(pick-up a)\n(stack a b)"
        result = PDDLPlanParser(plan).parse()
        assert result == [("pick-up", ("a",)), ("stack", ("a", "b"))]

    def test_numbered_format(self) -> None:
        plan = "0: (pick-up a)\n1: (stack a b)"
        result = PDDLPlanParser(plan).parse()
        assert result == [("pick-up", ("a",)), ("stack", ("a", "b"))]

    def test_blank_lines_ignored(self) -> None:
        plan = "pick-up a\n\nstack a b\n\n"
        result = PDDLPlanParser(plan).parse()
        assert result == [("pick-up", ("a",)), ("stack", ("a", "b"))]

    def test_comment_lines_ignored(self) -> None:
        plan = "; this is a comment\npick-up a\n; another comment\nstack a b"
        result = PDDLPlanParser(plan).parse()
        assert result == [("pick-up", ("a",)), ("stack", ("a", "b"))]

    def test_single_action(self) -> None:
        plan = "pick-up a"
        result = PDDLPlanParser(plan).parse()
        assert result == [("pick-up", ("a",))]

    def test_no_args_action(self) -> None:
        plan = "noop"
        result = PDDLPlanParser(plan).parse()
        assert result == [("noop", ())]

    def test_multiple_args(self) -> None:
        plan = "move a b c"
        result = PDDLPlanParser(plan).parse()
        assert result == [("move", ("a", "b", "c"))]
