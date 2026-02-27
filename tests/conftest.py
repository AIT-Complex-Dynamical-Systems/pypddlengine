from __future__ import annotations

import pytest


BLOCKSWORLD_DOMAIN: str = """
(define (domain blocksworld)
  (:predicates (on ?x ?y) (ontable ?x) (clear ?x) (handempty) (holding ?x))
  (:action pick-up
    :parameters (?x)
    :precondition (and (clear ?x) (ontable ?x) (handempty))
    :effect (and (not (ontable ?x)) (not (clear ?x)) (not (handempty)) (holding ?x)))
  (:action put-down
    :parameters (?x)
    :precondition (holding ?x)
    :effect (and (not (holding ?x)) (ontable ?x) (clear ?x) (handempty)))
  (:action stack
    :parameters (?x ?y)
    :precondition (and (holding ?x) (clear ?y))
    :effect (and (not (holding ?x)) (not (clear ?y)) (on ?x ?y) (clear ?x) (handempty)))
  (:action unstack
    :parameters (?x ?y)
    :precondition (and (on ?x ?y) (clear ?x) (handempty))
    :effect (and (holding ?x) (not (on ?x ?y)) (clear ?y) (not (clear ?x)) (not (handempty))))
)
"""

BLOCKSWORLD_PROBLEM: str = """
(define (problem blocks-2)
  (:domain blocksworld)
  (:objects a b)
  (:init (ontable a) (ontable b) (clear a) (clear b) (handempty))
  (:goal (and (on a b)))
)
"""

BLOCKSWORLD_PLAN: str = """pick-up a
stack a b
"""

BLOCKSWORLD_PLAN_WRONG: str = """pick-up b
stack b a
stack a b
"""


@pytest.fixture
def domain_str() -> str:
    return BLOCKSWORLD_DOMAIN


@pytest.fixture
def problem_str() -> str:
    return BLOCKSWORLD_PROBLEM


@pytest.fixture
def plan_str() -> str:
    return BLOCKSWORLD_PLAN


@pytest.fixture
def wrong_plan_str() -> str:
    return BLOCKSWORLD_PLAN_WRONG
