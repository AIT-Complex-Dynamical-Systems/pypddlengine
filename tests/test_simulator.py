from __future__ import annotations

import pytest
from pypddlengine.engine import Simulator


class TestSimulatorEndToEnd:
    def test_successful_plan(self, domain_str: str, problem_str: str, plan_str: str) -> None:
        sim = Simulator(domain_str, problem_str, plan_str)
        success = sim.step_all()
        assert success is True
        assert sim.is_goal_reached()
        assert sim.is_plan_finished()

    def test_step_count(self, domain_str: str, problem_str: str, plan_str: str) -> None:
        sim = Simulator(domain_str, problem_str, plan_str)
        sim.step_all()
        assert sim.get_current_step_count() == 2

    def test_step_by_step(self, domain_str: str, problem_str: str, plan_str: str) -> None:
        sim = Simulator(domain_str, problem_str, plan_str)
        assert sim.step() is True  # pick-up a
        assert sim.step() is True  # stack a b
        assert sim.is_plan_finished()
        assert sim.is_goal_reached()

    def test_step_returns_false_after_plan_finished(self, domain_str: str, problem_str: str, plan_str: str) -> None:
        sim = Simulator(domain_str, problem_str, plan_str)
        sim.step_all()
        assert sim.step() is False

    def test_no_plan_no_action_raises(self, domain_str: str, problem_str: str) -> None:
        sim = Simulator(domain_str, problem_str)
        with pytest.raises(Exception):
            sim.step()

    def test_manual_action(self, domain_str: str, problem_str: str) -> None:
        sim = Simulator(domain_str, problem_str)
        success = sim.step(("pick-up", ("a",)))
        assert success is True
        # Manual actions don't increment the plan step counter
        assert sim.get_current_step_count() == 0

    def test_get_current_state_returns_state(self, domain_str: str, problem_str: str) -> None:
        sim = Simulator(domain_str, problem_str)
        state = sim.get_current_state()
        assert state is not None
        assert len(state.atoms) > 0

    def test_empty_plan(self, domain_str: str, problem_str: str) -> None:
        sim = Simulator(domain_str, problem_str)
        assert sim.is_plan_finished() is True

    def test_step_all_with_no_plan_raises(self, domain_str: str, problem_str: str) -> None:
        sim = Simulator(domain_str, problem_str)
        with pytest.raises(Exception):
            sim.step_all()

    def test_step_all_with_custom_actions(self, domain_str: str, problem_str: str) -> None:
        sim = Simulator(domain_str, problem_str)
        actions = [("pick-up", ("a",)), ("stack", ("a", "b"))]
        success = sim.step_all(actions)
        assert success is True
        assert sim.is_goal_reached()
