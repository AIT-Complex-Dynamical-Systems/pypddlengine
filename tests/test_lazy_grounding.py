"""Tests for lazy grounding in get_executable_actions.

Verifies that lazy grounding produces identical results to the brute-force
permutations approach, handles edge cases correctly, and performs well
on large domains like Tidybot.
"""

from __future__ import annotations

import time
from itertools import permutations

import pytest

from pypddlengine.api import PDDLExplorationAPI
from pypddlengine.engine import Simulator
from pypddlengine.engine.execution.pddl_execution_model import PDDLExecutionModel
from tests.conftest import BLOCKSWORLD_DOMAIN, BLOCKSWORLD_PROBLEM


# ---------------------------------------------------------------------------
# Helper: brute-force grounding (old approach) for comparison
# ---------------------------------------------------------------------------

def brute_force_get_executable_actions(model: PDDLExecutionModel, state):
    """Reproduce the old permutations-based approach for correctness comparison."""
    executable_actions = []
    unique_arguments = model.problem_interpreter.unique_arguments
    for action_name, action in model.actions.items():
        num_params = len(action.parameters)
        for args in permutations(unique_arguments, num_params):
            applicable, _ = action.is_applicable(state, args)
            if applicable:
                executable_actions.append((action_name, args))
    return executable_actions


# ---------------------------------------------------------------------------
# Domain strings
# ---------------------------------------------------------------------------

NAVIGATION_DOMAIN = """
(define (domain navigation)
  (:requirements :strips)
  (:predicates
    (at-player ?l)
    (h-adjacent ?l1 ?l2)
    (v-adjacent ?l1 ?l2)
    (at-wall ?l)
  )
  (:types position)

  (:action up
    :effect (forall (?l1 ?l2 - position)
      (when (and (at-player ?l1) (v-adjacent ?l1 ?l2) (not (at-wall ?l2)))
        (and (not (at-player ?l1)) (at-player ?l2)))))

  (:action down
    :effect (forall (?l1 ?l2 - position)
      (when (and (at-player ?l1) (v-adjacent ?l2 ?l1) (not (at-wall ?l2)))
        (and (not (at-player ?l1)) (at-player ?l2)))))

  (:action left
    :effect (forall (?l1 ?l2 - position)
      (when (and (at-player ?l1) (h-adjacent ?l2 ?l1) (not (at-wall ?l2)))
        (and (not (at-player ?l1)) (at-player ?l2)))))

  (:action right
    :effect (forall (?l1 ?l2 - position)
      (when (and (at-player ?l1) (h-adjacent ?l1 ?l2) (not (at-wall ?l2)))
        (and (not (at-player ?l1)) (at-player ?l2)))))
)
"""

NAVIGATION_PROBLEM = """
(define (problem nav-small)
  (:domain navigation)
  (:objects
    x1_y1 x1_y2 x2_y1 x2_y2 - position
  )
  (:init
    (at-player x1_y1)
    (h-adjacent x1_y1 x2_y1) (h-adjacent x1_y2 x2_y2)
    (v-adjacent x1_y1 x1_y2) (v-adjacent x2_y1 x2_y2)
  )
  (:goal (at-player x2_y2))
)
"""

SATELLITE_DOMAIN = """
(define (domain satellite)
  (:requirements :strips :typing)
  (:types satellite direction instrument mode)

  (:predicates
    (on_board ?i - instrument ?s - satellite)
    (supports ?i - instrument ?m - mode)
    (pointing ?s - satellite ?d - direction)
    (power_avail ?s - satellite)
    (power_on ?i - instrument)
    (calibrated ?i - instrument)
    (have_image ?d - direction ?m - mode)
    (calibration_target ?i - instrument ?d - direction)
  )

  (:action turn_to
    :parameters (?s - satellite ?d_new - direction ?d_old - direction)
    :precondition (and (pointing ?s ?d_old) (not (= ?d_new ?d_old)))
    :effect (and (pointing ?s ?d_new) (not (pointing ?s ?d_old))))

  (:action switch_on
    :parameters (?i - instrument ?s - satellite)
    :precondition (and (on_board ?i ?s) (power_avail ?s))
    :effect (and (power_on ?i) (not (calibrated ?i)) (not (power_avail ?s))))

  (:action switch_off
    :parameters (?i - instrument ?s - satellite)
    :precondition (and (on_board ?i ?s) (power_on ?i))
    :effect (and (not (power_on ?i)) (power_avail ?s)))

  (:action calibrate
    :parameters (?s - satellite ?i - instrument ?d - direction)
    :precondition (and (on_board ?i ?s) (calibration_target ?i ?d) (pointing ?s ?d) (power_on ?i))
    :effect (calibrated ?i))

  (:action take_image
    :parameters (?s - satellite ?d - direction ?i - instrument ?m - mode)
    :precondition (and (calibrated ?i) (on_board ?i ?s) (supports ?i ?m) (power_on ?i) (pointing ?s ?d))
    :effect (have_image ?d ?m))
)
"""

SATELLITE_PROBLEM = """
(define (problem sat-obs1)
  (:domain satellite)
  (:objects
    sat1 - satellite
    dir1 dir2 dir3 - direction
    inst1 inst2 - instrument
    thermo spectrograph - mode
  )
  (:init
    (on_board inst1 sat1) (on_board inst2 sat1)
    (supports inst1 thermo) (supports inst2 spectrograph)
    (pointing sat1 dir1)
    (power_avail sat1)
    (calibration_target inst1 dir2)
    (calibration_target inst2 dir3)
  )
  (:goal (and (have_image dir1 thermo) (have_image dir3 spectrograph)))
)
"""

TIDYBOT_DOMAIN = """
(define (domain TIDYBOT)
  (:requirements :typing)
  (:types robot cart object xc yc xrel yrel)
  (:predicates
    (parked ?r - robot)
    (base-pos ?r - robot ?x - xc ?y - yc)
    (base-obstacle ?x - xc ?y - yc)
    (gripper-rel ?r - robot ?xr - xrel ?yr - yrel)
    (gripper-obstacle ?x - xc ?y - yc)
    (gripper-empty ?r - robot)
    (holding ?r - robot ?o - object)
    (not-pushing ?r - robot)
    (not-pushed ?c - cart)
    (cart-pos ?c - cart ?x - xc ?y - yc)
    (object-pos ?o - object ?x - xc ?y - yc)
    (object-done ?o - object)
    (object-goal ?o - object ?x - xc ?y - yc)
    (surface ?x - xc ?y - yc)
    (leftof ?x1 - xc ?x2 - xc)
    (above ?y1 - yc ?y2 - yc)
    (leftof-rel ?xr1 - xrel ?xr2 - xrel)
    (above-rel ?yr1 - yrel ?yr2 - yrel)
    (zerox-rel ?xr - xrel)
    (zeroy-rel ?yr - yrel)
    (sum-x ?x - xc ?xr - xrel ?result - xc)
    (sum-y ?y - yc ?yr - yrel ?result - yc)
  )

  (:action unpark
    :parameters (?r - robot)
    :precondition (parked ?r)
    :effect (not (parked ?r)))

  (:action park
    :parameters (?r - robot)
    :precondition (not (parked ?r))
    :effect (parked ?r))

  (:action base-left
    :parameters (?r - robot ?oldx - xc ?y - yc ?newx - xc
                 ?xr - xrel ?yr - yrel ?oldgx - xc ?newgx - xc ?gy - yc)
    :precondition (and (not (parked ?r)) (not-pushing ?r)
                       (base-pos ?r ?oldx ?y) (leftof ?newx ?oldx)
                       (not (base-obstacle ?newx ?y))
                       (gripper-rel ?r ?xr ?yr)
                       (sum-x ?oldx ?xr ?oldgx) (sum-y ?y ?yr ?gy)
                       (sum-x ?newx ?xr ?newgx)
                       (not (gripper-obstacle ?newgx ?gy)))
    :effect (and (base-pos ?r ?newx ?y)
                 (not (base-pos ?r ?oldx ?y))
                 (base-obstacle ?newx ?y)
                 (not (base-obstacle ?oldx ?y))
                 (gripper-obstacle ?newgx ?gy)
                 (not (gripper-obstacle ?oldgx ?gy))))

  (:action base-right
    :parameters (?r - robot ?oldx - xc ?y - yc ?newx - xc
                 ?xr - xrel ?yr - yrel ?oldgx - xc ?newgx - xc ?gy - yc)
    :precondition (and (not (parked ?r)) (not-pushing ?r)
                       (base-pos ?r ?oldx ?y) (leftof ?oldx ?newx)
                       (not (base-obstacle ?newx ?y))
                       (gripper-rel ?r ?xr ?yr)
                       (sum-x ?oldx ?xr ?oldgx) (sum-y ?y ?yr ?gy)
                       (sum-x ?newx ?xr ?newgx)
                       (not (gripper-obstacle ?newgx ?gy)))
    :effect (and (base-pos ?r ?newx ?y)
                 (not (base-pos ?r ?oldx ?y))
                 (base-obstacle ?newx ?y)
                 (not (base-obstacle ?oldx ?y))
                 (gripper-obstacle ?newgx ?gy)
                 (not (gripper-obstacle ?oldgx ?gy))))

  (:action base-up
    :parameters (?r - robot ?x - xc ?oldy - yc ?newy - yc
                 ?xr - xrel ?yr - yrel ?gx - xc ?oldgy - yc ?newgy - yc)
    :precondition (and (not (parked ?r)) (not-pushing ?r)
                       (base-pos ?r ?x ?oldy) (above ?newy ?oldy)
                       (not (base-obstacle ?x ?newy))
                       (gripper-rel ?r ?xr ?yr)
                       (sum-x ?x ?xr ?gx) (sum-y ?oldy ?yr ?oldgy)
                       (sum-y ?newy ?yr ?newgy)
                       (not (gripper-obstacle ?gx ?newgy)))
    :effect (and (base-pos ?r ?x ?newy)
                 (not (base-pos ?r ?x ?oldy))
                 (base-obstacle ?x ?newy)
                 (not (base-obstacle ?x ?oldy))
                 (gripper-obstacle ?gx ?newgy)
                 (not (gripper-obstacle ?gx ?oldgy))))

  (:action base-down
    :parameters (?r - robot ?x - xc ?oldy - yc ?newy - yc
                 ?xr - xrel ?yr - yrel ?gx - xc ?oldgy - yc ?newgy - yc)
    :precondition (and (not (parked ?r)) (not-pushing ?r)
                       (base-pos ?r ?x ?oldy) (above ?oldy ?newy)
                       (not (base-obstacle ?x ?newy))
                       (gripper-rel ?r ?xr ?yr)
                       (sum-x ?x ?xr ?gx) (sum-y ?oldy ?yr ?oldgy)
                       (sum-y ?newy ?yr ?newgy)
                       (not (gripper-obstacle ?gx ?newgy)))
    :effect (and (base-pos ?r ?x ?newy)
                 (not (base-pos ?r ?x ?oldy))
                 (base-obstacle ?x ?newy)
                 (not (base-obstacle ?x ?oldy))
                 (gripper-obstacle ?gx ?newgy)
                 (not (gripper-obstacle ?gx ?oldgy))))

  (:action pick-up
    :parameters (?r - robot ?o - object ?x - xc ?y - yc
                 ?xr - xrel ?yr - yrel ?gx - xc ?gy - yc)
    :precondition (and (not (parked ?r)) (gripper-empty ?r) (not-pushing ?r)
                       (base-pos ?r ?x ?y) (gripper-rel ?r ?xr ?yr)
                       (sum-x ?x ?xr ?gx) (sum-y ?y ?yr ?gy)
                       (object-pos ?o ?gx ?gy))
    :effect (and (holding ?r ?o)
                 (not (gripper-empty ?r))
                 (not (object-pos ?o ?gx ?gy))
                 (not (gripper-obstacle ?gx ?gy))))

  (:action put-down
    :parameters (?r - robot ?o - object ?x - xc ?y - yc
                 ?xr - xrel ?yr - yrel ?gx - xc ?gy - yc)
    :precondition (and (not (parked ?r)) (holding ?r ?o) (not-pushing ?r)
                       (base-pos ?r ?x ?y) (gripper-rel ?r ?xr ?yr)
                       (sum-x ?x ?xr ?gx) (sum-y ?y ?yr ?gy)
                       (not (gripper-obstacle ?gx ?gy))
                       (surface ?gx ?gy)
                       (object-goal ?o ?gx ?gy))
    :effect (and (not (holding ?r ?o))
                 (gripper-empty ?r)
                 (object-pos ?o ?gx ?gy)
                 (gripper-obstacle ?gx ?gy)
                 (object-done ?o)))
)
"""

TIDYBOT_PROBLEM = """
(define (problem tidybot-tiny)
  (:domain TIDYBOT)
  (:objects
    r1 - robot  c1 - cart  obj1 - object
    x0 x1 x2 - xc  y0 y1 y2 - yc
    xr0 xr1 xrn1 - xrel  yr0 yr1 yrn1 - yrel)
  (:init
    (leftof x0 x1) (leftof x1 x2)
    (above y0 y1) (above y1 y2)
    (leftof-rel xrn1 xr0) (leftof-rel xr0 xr1)
    (above-rel yrn1 yr0) (above-rel yr0 yr1)
    (zerox-rel xr0) (zeroy-rel yr0)
    (sum-x x1 xrn1 x0) (sum-x x1 xr0 x1) (sum-x x1 xr1 x2)
    (sum-y y1 yrn1 y0) (sum-y y1 yr0 y1) (sum-y y1 yr1 y2)
    (parked r1) (base-pos r1 x1 y1) (base-obstacle x1 y1)
    (gripper-rel r1 xr0 yr0) (gripper-obstacle x1 y1) (gripper-empty r1)
    (not-pushing r1) (not-pushed c1)
    (cart-pos c1 x2 y1) (base-obstacle x2 y1)
    (object-pos obj1 x0 y0) (gripper-obstacle x0 y0)
    (object-goal obj1 x2 y2)
    (surface x0 y0) (surface x0 y1) (surface x0 y2)
    (surface x1 y0) (surface x1 y1) (surface x1 y2)
    (surface x2 y0) (surface x2 y1) (surface x2 y2))
  (:goal (object-done obj1)))
"""


# ---------------------------------------------------------------------------
# 1. Correctness tests - compare lazy vs brute-force
# ---------------------------------------------------------------------------

class TestCorrectnessVsBruteForce:
    """Verify that lazy grounding returns correct results.

    For untyped domains, lazy grounding should match brute-force exactly.
    For typed domains, lazy grounding correctly filters by type, so it is a
    subset of the brute-force results (which ignore types in permutations).
    Every action returned by lazy grounding must be truly applicable.
    """

    def _compare_results_untyped(self, domain_str: str, problem_str: str):
        """For untyped domains, lazy and brute-force should match exactly."""
        model = PDDLExecutionModel(domain_str, problem_str, use_cache=False)
        state = model.get_initial_state()

        lazy_result = model.get_executable_actions(state)
        brute_result = brute_force_get_executable_actions(model, state)

        lazy_set = set(lazy_result)
        brute_set = set(brute_result)

        assert lazy_set == brute_set, (
            f"Mismatch!\n"
            f"  In lazy but not brute: {lazy_set - brute_set}\n"
            f"  In brute but not lazy: {brute_set - lazy_set}"
        )

    def _compare_results_typed(self, domain_str: str, problem_str: str):
        """For typed domains, lazy grounding returns type-correct results only.
        Verify all lazy results are applicable, and that lazy is a subset of brute-force."""
        model = PDDLExecutionModel(domain_str, problem_str, use_cache=False)
        state = model.get_initial_state()

        lazy_result = model.get_executable_actions(state)
        brute_result = brute_force_get_executable_actions(model, state)

        lazy_set = set(lazy_result)
        brute_set = set(brute_result)

        # Every lazy result must also be found by brute-force
        extra_in_lazy = lazy_set - brute_set
        assert not extra_in_lazy, (
            f"Lazy grounding found actions not in brute-force: {extra_in_lazy}"
        )

        # Every lazy result must actually be applicable
        for action_name, args in lazy_result:
            applicable, _ = model.actions[action_name].is_applicable(state, args)
            assert applicable, f"Lazy returned non-applicable: {action_name}{args}"

        # Items in brute but not lazy should be type-invalid groundings
        objects = model.problem_interpreter.objects
        for action_name, args in brute_set - lazy_set:
            action = model.actions[action_name]
            typed_params = action.get_typed_parameters()
            type_valid = True
            for (_, expected_type), val in zip(typed_params, args):
                if expected_type != 'object' and action.type_hierarchy:
                    obj_type = objects.get(val)
                    if obj_type and not action._is_subtype(obj_type, expected_type):
                        type_valid = False
                        break
            assert not type_valid, (
                f"Action {action_name}{args} is type-valid but missing from lazy results"
            )

    def test_blocksworld_correctness(self):
        """Blocksworld: untyped domain with 2 objects."""
        self._compare_results_untyped(BLOCKSWORLD_DOMAIN, BLOCKSWORLD_PROBLEM)

    def test_navigation_correctness(self):
        """Navigation: parameterless actions with forall/when effects."""
        self._compare_results_untyped(NAVIGATION_DOMAIN, NAVIGATION_PROBLEM)

    def test_satellite_correctness(self):
        """Satellite: typed domain with 3-4 params per action."""
        self._compare_results_typed(SATELLITE_DOMAIN, SATELLITE_PROBLEM)

    def test_blocksworld_after_action(self):
        """Verify correctness after executing an action (state has changed)."""
        model = PDDLExecutionModel(BLOCKSWORLD_DOMAIN, BLOCKSWORLD_PROBLEM, use_cache=False)
        state = model.get_initial_state()

        # Execute pick-up a
        state = model.execute_action(state, "pick-up", ("a",))

        lazy_result = model.get_executable_actions(state)
        brute_result = brute_force_get_executable_actions(model, state)

        assert set(lazy_result) == set(brute_result)

    def test_satellite_after_actions(self):
        """Verify correctness in satellite domain after a sequence of actions."""
        model = PDDLExecutionModel(SATELLITE_DOMAIN, SATELLITE_PROBLEM, use_cache=False)
        state = model.get_initial_state()

        # Turn satellite to dir2
        state = model.execute_action(state, "turn_to", ("sat1", "dir2", "dir1"))

        lazy_result = model.get_executable_actions(state)
        brute_result = brute_force_get_executable_actions(model, state)

        lazy_set = set(lazy_result)
        brute_set = set(brute_result)

        # Lazy is subset of brute (typed domain)
        assert not (lazy_set - brute_set), (
            f"Lazy has extra: {lazy_set - brute_set}"
        )
        # All lazy results are applicable
        for action_name, args in lazy_result:
            applicable, _ = model.actions[action_name].is_applicable(state, args)
            assert applicable


# ---------------------------------------------------------------------------
# 2. Performance test - Tidybot domain
# ---------------------------------------------------------------------------

class TestTidybotPerformance:
    """Verify that the Tidybot domain (9-param actions) doesn't hang."""

    def test_initialization_does_not_hang(self):
        """PDDLExplorationAPI should initialize within 10 seconds."""
        start = time.time()
        api = PDDLExplorationAPI(TIDYBOT_DOMAIN, TIDYBOT_PROBLEM)
        elapsed = time.time() - start
        assert elapsed < 10, f"Initialization took {elapsed:.1f}s (expected < 10s)"
        assert api is not None

    def test_get_available_actions_performance(self):
        """get_available_actions should return results within 5 seconds."""
        api = PDDLExplorationAPI(TIDYBOT_DOMAIN, TIDYBOT_PROBLEM)

        start = time.time()
        result = api.get_available_actions()
        elapsed = time.time() - start

        assert elapsed < 5, f"get_available_actions took {elapsed:.1f}s (expected < 5s)"
        assert "error" not in result, f"Got error: {result.get('message')}"
        assert result["count"] > 0, "Expected at least one available action"

    def test_unpark_available_initially(self):
        """Robot starts parked, so 'unpark' should be available."""
        api = PDDLExplorationAPI(TIDYBOT_DOMAIN, TIDYBOT_PROBLEM)
        result = api.get_available_actions()

        action_names = [a["name"] for a in result["actions"]]
        assert "unpark" in action_names, (
            f"Expected 'unpark' in available actions, got: {action_names}"
        )

    def test_execute_unpark_and_check_state(self):
        """Execute unpark and verify state changes correctly."""
        api = PDDLExplorationAPI(TIDYBOT_DOMAIN, TIDYBOT_PROBLEM)

        result = api.execute_action("unpark", ("r1",))
        assert result["success"], f"unpark failed: {result['message']}"

        # After unpark, park should be available and unpark should not
        actions = api.get_available_actions()
        action_names = [a["name"] for a in actions["actions"]]
        assert "park" in action_names, "Expected 'park' to be available after unpark"

    def test_execute_sequence(self):
        """Execute a short sequence: unpark then move."""
        api = PDDLExplorationAPI(TIDYBOT_DOMAIN, TIDYBOT_PROBLEM)

        # Unpark first
        result = api.execute_action("unpark", ("r1",))
        assert result["success"]

        # Now we should have movement actions available
        actions = api.get_available_actions()
        action_names = [a["name"] for a in actions["actions"]]
        # After unpark with not-pushing, base-movement actions should be available
        # (if there are valid positions to move to)
        assert len(action_names) > 0, "Expected actions to be available after unpark"


# ---------------------------------------------------------------------------
# 3. Edge cases
# ---------------------------------------------------------------------------

class TestEdgeCases:
    """Edge cases for lazy grounding."""

    def test_action_with_no_preconditions(self):
        """Actions with no preconditions should still enumerate all type-compatible args."""
        domain = """
        (define (domain no-prec)
          (:requirements :strips)
          (:predicates (done ?x))
          (:action do-thing
            :parameters (?x)
            :effect (done ?x))
        )
        """
        problem = """
        (define (problem no-prec-prob)
          (:domain no-prec)
          (:objects a b c)
          (:init)
          (:goal (done a))
        )
        """
        model = PDDLExecutionModel(domain, problem, use_cache=False)
        state = model.get_initial_state()

        lazy_result = model.get_executable_actions(state)
        brute_result = brute_force_get_executable_actions(model, state)

        assert set(lazy_result) == set(brute_result)
        # Should have 3 possible groundings (a, b, c)
        assert len(lazy_result) == 3

    def test_action_with_only_negative_preconditions(self):
        """Actions with only negative preconditions (no positive atoms to seed from)."""
        domain = """
        (define (domain neg-only)
          (:requirements :strips)
          (:predicates (blocked ?x) (done ?x))
          (:action do-thing
            :parameters (?x)
            :precondition (not (blocked ?x))
            :effect (done ?x))
        )
        """
        problem = """
        (define (problem neg-only-prob)
          (:domain neg-only)
          (:objects a b c)
          (:init (blocked a))
          (:goal (done b))
        )
        """
        model = PDDLExecutionModel(domain, problem, use_cache=False)
        state = model.get_initial_state()

        lazy_result = model.get_executable_actions(state)
        brute_result = brute_force_get_executable_actions(model, state)

        assert set(lazy_result) == set(brute_result)
        # b and c are not blocked, so 2 groundings
        assert len(lazy_result) == 2

    def test_untyped_domain_all_objects(self):
        """In an untyped domain, all objects should be considered for all params."""
        self._result = None
        model = PDDLExecutionModel(BLOCKSWORLD_DOMAIN, BLOCKSWORLD_PROBLEM, use_cache=False)
        state = model.get_initial_state()

        lazy_result = model.get_executable_actions(state)
        brute_result = brute_force_get_executable_actions(model, state)

        assert set(lazy_result) == set(brute_result)

    def test_parameterless_actions(self):
        """Actions with no parameters (like navigation up/down/left/right)."""
        model = PDDLExecutionModel(NAVIGATION_DOMAIN, NAVIGATION_PROBLEM, use_cache=False)
        state = model.get_initial_state()

        lazy_result = model.get_executable_actions(state)
        # Parameterless actions should appear with empty args
        for action_name, args in lazy_result:
            assert args == (), f"Expected empty args for {action_name}, got {args}"

    def test_typed_domain_respects_types(self):
        """Typed domain should only produce type-compatible groundings."""
        model = PDDLExecutionModel(SATELLITE_DOMAIN, SATELLITE_PROBLEM, use_cache=False)
        state = model.get_initial_state()

        lazy_result = model.get_executable_actions(state)

        # turn_to takes (satellite, direction, direction)
        # Verify no action has a non-direction in direction positions
        objects = model.problem_interpreter.objects
        for action_name, args in lazy_result:
            if action_name == "turn_to":
                assert objects[args[0]] == "satellite", f"turn_to arg0 should be satellite: {args}"
                assert objects[args[1]] == "direction", f"turn_to arg1 should be direction: {args}"
                assert objects[args[2]] == "direction", f"turn_to arg2 should be direction: {args}"

    def test_empty_state(self):
        """Domain with no initial facts (except what's needed for the problem to be valid)."""
        domain = """
        (define (domain empty-test)
          (:requirements :strips)
          (:predicates (p ?x) (q ?x))
          (:action act
            :parameters (?x)
            :precondition (p ?x)
            :effect (q ?x))
        )
        """
        problem = """
        (define (problem empty-prob)
          (:domain empty-test)
          (:objects a b)
          (:init)
          (:goal (q a))
        )
        """
        model = PDDLExecutionModel(domain, problem, use_cache=False)
        state = model.get_initial_state()

        result = model.get_executable_actions(state)
        # No facts in state, so precondition (p ?x) can't be satisfied
        assert len(result) == 0

    def test_multi_param_action_with_equality_constraint(self):
        """Actions with (not (= ?x ?y)) style constraints."""
        model = PDDLExecutionModel(SATELLITE_DOMAIN, SATELLITE_PROBLEM, use_cache=False)
        state = model.get_initial_state()

        lazy_result = model.get_executable_actions(state)

        # turn_to has (not (= ?d_new ?d_old)), so no action should have same direction twice
        for action_name, args in lazy_result:
            if action_name == "turn_to":
                assert args[1] != args[2], f"turn_to should not have same dir: {args}"


# ---------------------------------------------------------------------------
# 4. API-level tests (via PDDLExplorationAPI)
# ---------------------------------------------------------------------------

class TestAPIIntegration:
    """Test that the lazy grounding works correctly through the high-level API."""

    def test_blocksworld_api(self):
        """Blocksworld through the API should return correct actions."""
        api = PDDLExplorationAPI(BLOCKSWORLD_DOMAIN, BLOCKSWORLD_PROBLEM)
        result = api.get_available_actions()

        assert "error" not in result
        assert result["count"] > 0

        # In initial state: both blocks on table, clear, hand empty
        # pick-up(a) and pick-up(b) should be available
        action_readables = [a["readable"] for a in result["actions"]]
        assert "pick-up(a)" in action_readables
        assert "pick-up(b)" in action_readables

    def test_navigation_api(self):
        """Navigation through the API should return parameterless actions."""
        api = PDDLExplorationAPI(NAVIGATION_DOMAIN, NAVIGATION_PROBLEM)
        result = api.get_available_actions()

        assert "error" not in result
        # Parameterless actions available
        action_names = [a["name"] for a in result["actions"]]
        # From x1_y1 with adjacency to x2_y1 (right) and x1_y2 (up)
        assert "right" in action_names or "up" in action_names

    def test_satellite_api_full_plan(self):
        """Execute a full plan in satellite domain through the API."""
        api = PDDLExplorationAPI(SATELLITE_DOMAIN, SATELLITE_PROBLEM)

        # Step 1: turn to calibration target for inst1
        result = api.execute_action("turn_to", ("sat1", "dir2", "dir1"))
        assert result["success"]

        # Step 2: switch on instrument
        result = api.execute_action("switch_on", ("inst1", "sat1"))
        assert result["success"]

        # Step 3: calibrate
        result = api.execute_action("calibrate", ("sat1", "inst1", "dir2"))
        assert result["success"]

        # Step 4: turn to target
        result = api.execute_action("turn_to", ("sat1", "dir1", "dir2"))
        assert result["success"]

        # Step 5: take image
        result = api.execute_action("take_image", ("sat1", "dir1", "inst1", "thermo"))
        assert result["success"]
