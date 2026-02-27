from __future__ import annotations

import pytest
from pypddlengine.engine import Simulator


# -- Domain with total-cost and increase --

COST_DOMAIN: str = """
(define (domain cost-test)
  (:requirements :strips :action-costs)
  (:predicates (at ?x ?loc) (visited ?loc))
  (:functions (total-cost))
  (:action move
    :parameters (?x ?from ?to)
    :precondition (at ?x ?from)
    :effect (and
      (at ?x ?to)
      (not (at ?x ?from))
      (visited ?to)
      (increase (total-cost) 1)
    )
  )
)
"""

COST_PROBLEM: str = """
(define (problem cost-p1)
  (:domain cost-test)
  (:objects agent loc1 loc2 loc3)
  (:init (at agent loc1))
  (:goal (visited loc3))
  (:metric minimize (total-cost))
)
"""


class TestBasicTotalCost:
    def test_cost_starts_at_zero(self) -> None:
        """Total cost should be 0.0 before any actions."""
        sim = Simulator(COST_DOMAIN, COST_PROBLEM)
        assert sim.get_total_cost() == 0.0

    def test_cost_increases_after_step(self) -> None:
        """Each move should increase total-cost by 1."""
        sim = Simulator(COST_DOMAIN, COST_PROBLEM)
        sim.step(("move", ("agent", "loc1", "loc2")))
        assert sim.get_total_cost() == 1.0

    def test_cost_accumulates_over_multiple_steps(self) -> None:
        """Cost should accumulate across multiple actions."""
        sim = Simulator(COST_DOMAIN, COST_PROBLEM)
        sim.step(("move", ("agent", "loc1", "loc2")))
        sim.step(("move", ("agent", "loc2", "loc3")))
        assert sim.get_total_cost() == 2.0
        assert sim.is_goal_reached()


# -- Domain with different cost values --

VARIED_COST_DOMAIN: str = """
(define (domain transport)
  (:requirements :strips :action-costs)
  (:predicates (at ?loc) (connected-road ?a ?b) (connected-air ?a ?b))
  (:functions (total-cost))
  (:action drive
    :parameters (?from ?to)
    :precondition (and (at ?from) (connected-road ?from ?to))
    :effect (and
      (at ?to)
      (not (at ?from))
      (increase (total-cost) 10)
    )
  )
  (:action fly
    :parameters (?from ?to)
    :precondition (and (at ?from) (connected-air ?from ?to))
    :effect (and
      (at ?to)
      (not (at ?from))
      (increase (total-cost) 50)
    )
  )
)
"""

VARIED_COST_PROBLEM: str = """
(define (problem transport-p1)
  (:domain transport)
  (:objects city-a city-b city-c)
  (:init
    (at city-a)
    (connected-road city-a city-b)
    (connected-air city-a city-c)
    (connected-road city-c city-b)
  )
  (:goal (at city-b))
  (:metric minimize (total-cost))
)
"""


class TestDifferentCostValues:
    def test_drive_costs_ten(self) -> None:
        """Driving should cost 10."""
        sim = Simulator(VARIED_COST_DOMAIN, VARIED_COST_PROBLEM)
        sim.step(("drive", ("city-a", "city-b")))
        assert sim.get_total_cost() == 10.0

    def test_fly_costs_fifty(self) -> None:
        """Flying should cost 50."""
        sim = Simulator(VARIED_COST_DOMAIN, VARIED_COST_PROBLEM)
        sim.step(("fly", ("city-a", "city-c")))
        assert sim.get_total_cost() == 50.0

    def test_mixed_plan_cost(self) -> None:
        """Fly then drive should cost 50 + 10 = 60."""
        sim = Simulator(VARIED_COST_DOMAIN, VARIED_COST_PROBLEM)
        sim.step(("fly", ("city-a", "city-c")))
        sim.step(("drive", ("city-c", "city-b")))
        assert sim.get_total_cost() == 60.0
        assert sim.is_goal_reached()


# -- Assign effect --

ASSIGN_DOMAIN: str = """
(define (domain assign-test)
  (:requirements :strips :action-costs)
  (:predicates (active) (reset-done))
  (:functions (total-cost))
  (:action do-work
    :parameters ()
    :precondition (active)
    :effect (increase (total-cost) 5)
  )
  (:action reset-cost
    :parameters ()
    :precondition (active)
    :effect (and (assign (total-cost) 0) (reset-done))
  )
)
"""

ASSIGN_PROBLEM: str = """
(define (problem assign-p1)
  (:domain assign-test)
  (:objects)
  (:init (active))
  (:goal (reset-done))
  (:metric minimize (total-cost))
)
"""


class TestAssignEffect:
    def test_assign_resets_cost(self) -> None:
        """Assign should set the fluent to the given value."""
        sim = Simulator(ASSIGN_DOMAIN, ASSIGN_PROBLEM)
        sim.step(("do-work", ()))
        sim.step(("do-work", ()))
        assert sim.get_total_cost() == 10.0
        sim.step(("reset-cost", ()))
        assert sim.get_total_cost() == 0.0


# -- Decrease effect --

DECREASE_DOMAIN: str = """
(define (domain decrease-test)
  (:requirements :strips :action-costs)
  (:predicates (active) (done))
  (:functions (total-cost))
  (:action add-cost
    :parameters ()
    :precondition (active)
    :effect (increase (total-cost) 20)
  )
  (:action reduce-cost
    :parameters ()
    :precondition (active)
    :effect (and (decrease (total-cost) 7) (done))
  )
)
"""

DECREASE_PROBLEM: str = """
(define (problem decrease-p1)
  (:domain decrease-test)
  (:objects)
  (:init (active))
  (:goal (done))
  (:metric minimize (total-cost))
)
"""


class TestDecreaseEffect:
    def test_decrease_subtracts_value(self) -> None:
        """Decrease should subtract from the fluent value."""
        sim = Simulator(DECREASE_DOMAIN, DECREASE_PROBLEM)
        sim.step(("add-cost", ()))
        assert sim.get_total_cost() == 20.0
        sim.step(("reduce-cost", ()))
        assert sim.get_total_cost() == 13.0


# -- Custom fluents with parameters --

CUSTOM_FLUENT_DOMAIN: str = """
(define (domain distance-test)
  (:requirements :strips :action-costs)
  (:predicates (at ?loc) (visited ?loc))
  (:functions (total-cost) (distance ?from ?to))
  (:action travel
    :parameters (?from ?to)
    :precondition (at ?from)
    :effect (and
      (at ?to)
      (not (at ?from))
      (visited ?to)
      (increase (total-cost) (distance ?from ?to))
    )
  )
)
"""

CUSTOM_FLUENT_PROBLEM: str = """
(define (problem distance-p1)
  (:domain distance-test)
  (:objects loc1 loc2 loc3)
  (:init
    (at loc1)
    (= (distance loc1 loc2) 15)
    (= (distance loc2 loc3) 30)
    (= (total-cost) 0)
  )
  (:goal (visited loc3))
  (:metric minimize (total-cost))
)
"""


class TestCustomFluents:
    def test_fluent_initialized_from_init(self) -> None:
        """Fluent values from (:init (= ...)) should be accessible."""
        sim = Simulator(CUSTOM_FLUENT_DOMAIN, CUSTOM_FLUENT_PROBLEM)
        assert sim.get_fluent("distance loc1 loc2") == 15.0
        assert sim.get_fluent("distance loc2 loc3") == 30.0

    def test_increase_by_fluent_value(self) -> None:
        """Increase by a fluent reference should use that fluent's current value."""
        sim = Simulator(CUSTOM_FLUENT_DOMAIN, CUSTOM_FLUENT_PROBLEM)
        sim.step(("travel", ("loc1", "loc2")))
        assert sim.get_total_cost() == 15.0
        sim.step(("travel", ("loc2", "loc3")))
        assert sim.get_total_cost() == 45.0
        assert sim.is_goal_reached()


# -- Metric exposure --

class TestMetricExposure:
    def test_get_metric_returns_minimize_total_cost(self) -> None:
        """get_metric should return the metric tuple when defined."""
        sim = Simulator(COST_DOMAIN, COST_PROBLEM)
        assert sim.get_metric() == ("minimize", "total-cost")

    def test_get_metric_returns_none_without_metric(self) -> None:
        """get_metric should return None when no metric is defined."""
        domain = """
        (define (domain no-metric)
          (:predicates (done))
          (:action finish
            :parameters ()
            :precondition ()
            :effect (done)
          )
        )
        """
        problem = """
        (define (problem no-metric-p)
          (:domain no-metric)
          (:init)
          (:goal (done))
        )
        """
        sim = Simulator(domain, problem)
        assert sim.get_metric() is None


# -- No-metric domain --

NO_METRIC_DOMAIN: str = """
(define (domain simple)
  (:predicates (done))
  (:action finish
    :parameters ()
    :precondition ()
    :effect (done)
  )
)
"""

NO_METRIC_PROBLEM: str = """
(define (problem simple-p)
  (:domain simple)
  (:init)
  (:goal (done))
)
"""


class TestNoMetricDomain:
    def test_get_total_cost_returns_zero(self) -> None:
        """Without functions, total-cost should default to 0.0."""
        sim = Simulator(NO_METRIC_DOMAIN, NO_METRIC_PROBLEM)
        assert sim.get_total_cost() == 0.0

    def test_get_metric_returns_none(self) -> None:
        """Without metric, get_metric should return None."""
        sim = Simulator(NO_METRIC_DOMAIN, NO_METRIC_PROBLEM)
        assert sim.get_metric() is None

    def test_domain_still_works(self) -> None:
        """Domain without functions should still execute normally."""
        sim = Simulator(NO_METRIC_DOMAIN, NO_METRIC_PROBLEM)
        sim.step(("finish", ()))
        assert sim.is_goal_reached()
        assert sim.get_total_cost() == 0.0


# -- Conditional cost effects --

CONDITIONAL_COST_DOMAIN: str = """
(define (domain conditional-cost)
  (:requirements :strips :action-costs :conditional-effects)
  (:predicates (loaded ?x) (heavy ?x) (delivered ?x))
  (:functions (total-cost))
  (:action deliver
    :parameters (?x)
    :precondition (loaded ?x)
    :effect (and
      (delivered ?x)
      (not (loaded ?x))
      (increase (total-cost) 1)
      (when (heavy ?x) (increase (total-cost) 5))
    )
  )
)
"""

CONDITIONAL_COST_PROBLEM: str = """
(define (problem conditional-cost-p1)
  (:domain conditional-cost)
  (:objects pkg1 pkg2)
  (:init (loaded pkg1) (loaded pkg2) (heavy pkg1))
  (:goal (and (delivered pkg1) (delivered pkg2)))
  (:metric minimize (total-cost))
)
"""


class TestConditionalCostEffects:
    def test_heavy_item_costs_more(self) -> None:
        """Heavy item should trigger both base cost and conditional cost."""
        sim = Simulator(CONDITIONAL_COST_DOMAIN, CONDITIONAL_COST_PROBLEM)
        sim.step(("deliver", ("pkg1",)))
        # Base cost 1 + conditional cost 5 = 6
        assert sim.get_total_cost() == 6.0

    def test_light_item_base_cost_only(self) -> None:
        """Non-heavy item should only incur the base cost."""
        sim = Simulator(CONDITIONAL_COST_DOMAIN, CONDITIONAL_COST_PROBLEM)
        sim.step(("deliver", ("pkg2",)))
        assert sim.get_total_cost() == 1.0

    def test_mixed_deliveries_total(self) -> None:
        """Delivering heavy then light should total 6 + 1 = 7."""
        sim = Simulator(CONDITIONAL_COST_DOMAIN, CONDITIONAL_COST_PROBLEM)
        sim.step(("deliver", ("pkg1",)))
        sim.step(("deliver", ("pkg2",)))
        assert sim.get_total_cost() == 7.0
        assert sim.is_goal_reached()
