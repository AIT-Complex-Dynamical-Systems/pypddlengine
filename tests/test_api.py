"""Tests for the PDDL Exploration API"""

import pytest
from pypddlengine.api import PDDLExplorationAPI


# Simple test domain and problem
SIMPLE_DOMAIN = """(define (domain simple)
  (:requirements :strips)
  (:predicates (at ?x))
  (:action move
    :parameters ()
    :effect (and (not (at a)) (at b))
  )
)"""

SIMPLE_PROBLEM = """(define (problem simple-prob)
  (:domain simple)
  (:objects a b)
  (:init (at a))
  (:goal (at b))
)"""


def test_api_initialization():
    """Test that API can be initialized"""
    api = PDDLExplorationAPI(SIMPLE_DOMAIN, SIMPLE_PROBLEM)
    assert api is not None
    assert api.simulator is not None


def test_get_available_actions():
    """Test getting available actions"""
    api = PDDLExplorationAPI(SIMPLE_DOMAIN, SIMPLE_PROBLEM)
    result = api.get_available_actions()

    assert "actions" in result
    assert "count" in result
    assert result["count"] >= 0


def test_execute_action():
    """Test executing an action"""
    api = PDDLExplorationAPI(SIMPLE_DOMAIN, SIMPLE_PROBLEM)
    result = api.execute_action("move", ())

    assert "success" in result
    assert "action" in result
    assert "goal_reached" in result


def test_goal_checking():
    """Test goal checking"""
    api = PDDLExplorationAPI(SIMPLE_DOMAIN, SIMPLE_PROBLEM)

    # Initially goal not reached
    result = api.is_goal_reached()
    assert result["goal_reached"] == False

    # Execute action
    api.execute_action("move", ())

    # Now goal should be reached
    result = api.is_goal_reached()
    assert result["goal_reached"] == True


def test_reset():
    """Test reset functionality"""
    api = PDDLExplorationAPI(SIMPLE_DOMAIN, SIMPLE_PROBLEM)

    # Execute action
    api.execute_action("move", ())
    assert api.is_goal_reached()["goal_reached"] == True

    # Reset
    result = api.reset()
    assert result["success"] == True

    # Goal should not be reached after reset
    assert api.is_goal_reached()["goal_reached"] == False


def test_action_history():
    """Test action history tracking"""
    api = PDDLExplorationAPI(SIMPLE_DOMAIN, SIMPLE_PROBLEM)

    # Initially empty
    history = api.get_action_history()
    assert history["count"] == 0

    # Execute action
    api.execute_action("move", ())

    # Should have one action
    history = api.get_action_history()
    assert history["count"] == 1
    assert "move" in history["actions"][0]
