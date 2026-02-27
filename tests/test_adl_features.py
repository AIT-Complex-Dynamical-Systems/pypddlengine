from __future__ import annotations

import pytest
from pypddlengine.engine import Simulator


# -- Domain with imply, equality, conditional effects, forall, exists --

TYPED_DOMAIN: str = """
(define (domain logistics)
  (:requirements :strips :typing :equality :conditional-effects
                 :universal-preconditions :existential-preconditions)
  (:types city location vehicle package - object
          truck - vehicle)
  (:constants depot - location)
  (:predicates
    (at ?v - vehicle ?l - location)
    (in ?p - package ?v - vehicle)
    (delivered ?p - package ?l - location)
    (fragile ?p - package)
    (damaged ?p - package)
    (in-city ?l - location ?c - city)
  )

  (:action drive
    :parameters (?t - truck ?from - location ?to - location)
    :precondition (and (at ?t ?from) (not (= ?from ?to)))
    :effect (and (at ?t ?to) (not (at ?t ?from)))
  )

  (:action load
    :parameters (?p - package ?t - truck ?l - location)
    :precondition (and (at ?t ?l) (delivered ?p ?l))
    :effect (and (in ?p ?t) (not (delivered ?p ?l)))
  )

  (:action unload
    :parameters (?p - package ?t - truck ?l - location)
    :precondition (and (at ?t ?l) (in ?p ?t))
    :effect (and
      (delivered ?p ?l)
      (not (in ?p ?t))
      (when (fragile ?p) (damaged ?p))
    )
  )

  (:action unload-all
    :parameters (?t - truck ?l - location)
    :precondition (at ?t ?l)
    :effect (forall (?p - package)
      (when (in ?p ?t)
        (and (delivered ?p ?l) (not (in ?p ?t)))
      )
    )
  )
)
"""


# -- Simple imply domain --

IMPLY_DOMAIN: str = """
(define (domain imply-test)
  (:predicates (hot) (cooling-on) (comfortable))
  (:action check-comfort
    :parameters ()
    :precondition (imply (hot) (cooling-on))
    :effect (comfortable)
  )
)
"""

IMPLY_PROBLEM: str = """
(define (problem imply-p1)
  (:domain imply-test)
  (:init (cooling-on))
  (:goal (comfortable))
)
"""


class TestImply:
    def test_imply_antecedent_false(self) -> None:
        """When antecedent is false, implication is true regardless."""
        problem = """
        (define (problem imply-p)
          (:domain imply-test)
          (:init (cooling-on))
          (:goal (comfortable))
        )
        """
        sim = Simulator(IMPLY_DOMAIN, problem)
        # hot is false, so (imply (hot) (cooling-on)) is true
        success = sim.step(("check-comfort", ()))
        assert success is True

    def test_imply_both_true(self) -> None:
        """When antecedent and consequent are both true, implication holds."""
        problem = """
        (define (problem imply-p)
          (:domain imply-test)
          (:init (hot) (cooling-on))
          (:goal (comfortable))
        )
        """
        sim = Simulator(IMPLY_DOMAIN, problem)
        success = sim.step(("check-comfort", ()))
        assert success is True

    def test_imply_antecedent_true_consequent_false(self) -> None:
        """When antecedent true but consequent false, implication fails."""
        problem = """
        (define (problem imply-p)
          (:domain imply-test)
          (:init (hot))
          (:goal (comfortable))
        )
        """
        sim = Simulator(IMPLY_DOMAIN, problem)
        with pytest.raises(Exception):
            sim.step(("check-comfort", ()))


# -- Equality tests --

EQUALITY_DOMAIN: str = """
(define (domain eq-test)
  (:predicates (at ?x ?y) (moved ?x))
  (:action move
    :parameters (?x ?from ?to)
    :precondition (and (at ?x ?from) (not (= ?from ?to)))
    :effect (and (at ?x ?to) (not (at ?x ?from)) (moved ?x))
  )
)
"""


class TestEquality:
    def test_equality_blocks_same_location(self) -> None:
        """Cannot move to the same location (= ?from ?to)."""
        problem = """
        (define (problem eq-p)
          (:domain eq-test)
          (:objects a loc1)
          (:init (at a loc1))
          (:goal (moved a))
        )
        """
        sim = Simulator(EQUALITY_DOMAIN, problem)
        with pytest.raises(Exception):
            sim.step(("move", ("a", "loc1", "loc1")))

    def test_equality_allows_different_locations(self) -> None:
        """Can move to a different location."""
        problem = """
        (define (problem eq-p)
          (:domain eq-test)
          (:objects a loc1 loc2)
          (:init (at a loc1))
          (:goal (moved a))
        )
        """
        sim = Simulator(EQUALITY_DOMAIN, problem)
        success = sim.step(("move", ("a", "loc1", "loc2")))
        assert success is True
        assert sim.is_goal_reached()


# -- Conditional effects (when) --

WHEN_DOMAIN: str = """
(define (domain when-test)
  (:predicates (holding ?x) (fragile ?x) (broken ?x) (dropped ?x))
  (:action drop
    :parameters (?x)
    :precondition (holding ?x)
    :effect (and
      (not (holding ?x))
      (dropped ?x)
      (when (fragile ?x) (broken ?x))
    )
  )
)
"""


class TestConditionalEffects:
    def test_when_condition_true(self) -> None:
        """When condition is true, conditional effect applies."""
        problem = """
        (define (problem when-p)
          (:domain when-test)
          (:objects vase)
          (:init (holding vase) (fragile vase))
          (:goal (broken vase))
        )
        """
        sim = Simulator(WHEN_DOMAIN, problem)
        sim.step(("drop", ("vase",)))
        assert sim.is_goal_reached()

    def test_when_condition_false(self) -> None:
        """When condition is false, conditional effect does not apply."""
        problem = """
        (define (problem when-p)
          (:domain when-test)
          (:objects ball)
          (:init (holding ball))
          (:goal (dropped ball))
        )
        """
        sim = Simulator(WHEN_DOMAIN, problem)
        sim.step(("drop", ("ball",)))
        assert sim.is_goal_reached()
        # ball is not fragile, so not broken
        state = sim.get_current_state()
        from pypddlengine.engine.execution.execution_components.ground_atom import GroundAtom
        assert not state.has_atom(GroundAtom("broken", ("ball",)))


# -- Forall in effects --

FORALL_EFFECT_DOMAIN: str = """
(define (domain forall-effect-test)
  (:predicates (on-table ?x) (clear ?x) (swept))
  (:action sweep-all
    :parameters ()
    :precondition (swept)
    :effect (forall (?x)
      (when (on-table ?x) (not (on-table ?x)))
    )
  )
  (:action start-sweep
    :parameters ()
    :precondition ()
    :effect (swept)
  )
)
"""


class TestForallEffect:
    def test_forall_effect_removes_all(self) -> None:
        """Forall effect applies to all objects."""
        problem = """
        (define (problem forall-p)
          (:domain forall-effect-test)
          (:objects a b c)
          (:init (on-table a) (on-table b) (on-table c) (swept))
          (:goal (swept))
        )
        """
        sim = Simulator(FORALL_EFFECT_DOMAIN, problem)
        sim.step(("sweep-all", ()))
        state = sim.get_current_state()
        from pypddlengine.engine.execution.execution_components.ground_atom import GroundAtom
        assert not state.has_atom(GroundAtom("on-table", ("a",)))
        assert not state.has_atom(GroundAtom("on-table", ("b",)))
        assert not state.has_atom(GroundAtom("on-table", ("c",)))


# -- Constants --

CONSTANTS_DOMAIN: str = """
(define (domain constants-test)
  (:constants home)
  (:predicates (at ?x ?loc) (visited ?loc))
  (:action visit
    :parameters (?x ?loc)
    :precondition (at ?x home)
    :effect (and (at ?x ?loc) (visited ?loc) (not (at ?x home)))
  )
  (:action return-home
    :parameters (?x ?loc)
    :precondition (at ?x ?loc)
    :effect (and (at ?x home) (not (at ?x ?loc)))
  )
)
"""


class TestConstants:
    def test_constants_usable_in_init_and_actions(self) -> None:
        """Domain constants should be usable as objects."""
        problem = """
        (define (problem const-p)
          (:domain constants-test)
          (:objects alice park)
          (:init (at alice home))
          (:goal (visited park))
        )
        """
        sim = Simulator(CONSTANTS_DOMAIN, problem)
        sim.step(("visit", ("alice", "park")))
        assert sim.is_goal_reached()

    def test_constants_available_in_executable_actions(self) -> None:
        """Constants should appear in the object universe for action enumeration."""
        problem = """
        (define (problem const-p)
          (:domain constants-test)
          (:objects alice park)
          (:init (at alice home))
          (:goal (visited park))
        )
        """
        sim = Simulator(CONSTANTS_DOMAIN, problem)
        actions = sim.get_executable_actions()
        # Should find at least the visit action with alice and park
        action_names = [a[0] for a in actions]
        assert "visit" in action_names


# -- Exists in preconditions --

EXISTS_DOMAIN: str = """
(define (domain exists-test)
  (:predicates (block ?x) (on-table ?x) (clear ?x) (done))
  (:action finish-if-any-clear
    :parameters ()
    :precondition (exists (?x) (and (block ?x) (clear ?x)))
    :effect (done)
  )
)
"""


class TestExists:
    def test_exists_satisfied(self) -> None:
        """Exists is true when at least one object satisfies the condition."""
        problem = """
        (define (problem exists-p)
          (:domain exists-test)
          (:objects a b)
          (:init (block a) (block b) (on-table a) (on-table b) (clear a))
          (:goal (done))
        )
        """
        sim = Simulator(EXISTS_DOMAIN, problem)
        success = sim.step(("finish-if-any-clear", ()))
        assert success is True

    def test_exists_not_satisfied(self) -> None:
        """Exists is false when no object satisfies the condition."""
        problem = """
        (define (problem exists-p)
          (:domain exists-test)
          (:objects a b)
          (:init (block a) (block b) (on-table a) (on-table b))
          (:goal (done))
        )
        """
        sim = Simulator(EXISTS_DOMAIN, problem)
        with pytest.raises(Exception):
            sim.step(("finish-if-any-clear", ()))


# -- Forall in preconditions --

FORALL_DOMAIN: str = """
(define (domain forall-test)
  (:predicates (block ?x) (on-table ?x) (all-on-table))
  (:action check-all-on-table
    :parameters ()
    :precondition (forall (?x) (imply (block ?x) (on-table ?x)))
    :effect (all-on-table)
  )
)
"""


class TestForall:
    def test_forall_satisfied(self) -> None:
        """Forall holds when condition is true for all objects."""
        problem = """
        (define (problem forall-p)
          (:domain forall-test)
          (:objects a b c)
          (:init (block a) (block b) (on-table a) (on-table b))
          (:goal (all-on-table))
        )
        """
        sim = Simulator(FORALL_DOMAIN, problem)
        # c is not a block, so imply(block(c), on-table(c)) is true
        # a and b are blocks and on-table, so all good
        success = sim.step(("check-all-on-table", ()))
        assert success is True

    def test_forall_not_satisfied(self) -> None:
        """Forall fails when any object violates the condition."""
        problem = """
        (define (problem forall-p)
          (:domain forall-test)
          (:objects a b)
          (:init (block a) (block b) (on-table a))
          (:goal (all-on-table))
        )
        """
        sim = Simulator(FORALL_DOMAIN, problem)
        # b is a block but not on-table → imply fails
        with pytest.raises(Exception):
            sim.step(("check-all-on-table", ()))


# -- Durative action error --

DURATIVE_DOMAIN: str = """
(define (domain durative-test)
  (:durative-action wait
    :parameters ()
    :duration (= ?duration 5)
    :condition (at start (and))
    :effect (at end (and))
  )
)
"""


class TestUnsupportedFeatures:
    def test_durative_action_raises_clear_error(self) -> None:
        """Durative actions should raise a clear error, not silently fail."""
        problem = """
        (define (problem dur-p)
          (:domain durative-test)
          (:init)
          (:goal (and))
        )
        """
        with pytest.raises(Exception, match="[Dd]urative"):
            Simulator(DURATIVE_DOMAIN, problem)
