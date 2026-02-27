"""
PDDL Exploration API for AI Agents

Provides a clean interface for AI agents to interactively explore PDDL planning problems.
The agent can query available actions, execute them, check goal state, and reset to try
different approaches.
"""

from __future__ import annotations
from typing import Any
from .engine import Simulator
from .engine.exceptions import PDDLExecutionError, PreconditionNotMetError


class PDDLExplorationAPI:
    """
    API for interactive PDDL exploration by AI agents.

    Wraps the Simulator to provide a clean, tool-friendly interface for:
    - Discovering available actions
    - Executing actions and seeing results
    - Checking goal state
    - Resetting and trying new paths
    """

    def __init__(self, domain_str: str, problem_str: str):
        """
        Initialize a PDDL exploration session.

        Args:
            domain_str: PDDL domain definition (actions, predicates, types)
            problem_str: PDDL problem instance (objects, initial state, goal)
        """
        self.simulator = Simulator(domain_str, problem_str, plan_str=None)
        self.action_history: list[tuple[str, tuple[str, ...]]] = []

    def get_available_actions(self) -> dict[str, Any]:
        """
        Get all actions that can be executed in the current state.

        Returns:
            {
                "count": int,
                "actions": [
                    {
                        "name": str,
                        "args": tuple[str, ...],
                        "readable": str  # Human-readable format like "move(location1, location2)"
                    },
                    ...
                ]
            }
        """
        try:
            executable_actions = self.simulator.get_executable_actions()

            formatted_actions = []
            for action_name, args in executable_actions:
                formatted_actions.append({
                    "name": action_name,
                    "args": args,
                    "readable": f"{action_name}({', '.join(args)})" if args else action_name
                })

            return {
                "count": len(formatted_actions),
                "actions": formatted_actions
            }
        except Exception as e:
            return {
                "error": True,
                "message": f"Failed to get available actions: {str(e)}",
                "count": 0,
                "actions": []
            }

    def execute_action(self, action_name: str, args: tuple[str, ...] | list[str] = ()) -> dict[str, Any]:
        """
        Execute an action and return the result.

        Args:
            action_name: Name of the action to execute (e.g., "move", "pickup")
            args: Tuple or list of arguments for the action (e.g., ("location1", "location2"))

        Returns:
            {
                "success": bool,
                "action": str,  # Readable action format
                "message": str,
                "goal_reached": bool,
                "state_summary": str,  # Brief summary of new state
                "step_count": int
            }
        """
        # Convert list to tuple if needed
        if isinstance(args, list):
            args = tuple(args)

        action = (action_name, args)
        action_readable = f"{action_name}({', '.join(args)})" if args else action_name

        try:
            # Capture state before execution for change detection
            state_before = self.simulator.get_current_state()

            # Execute the action
            success = self.simulator.step(action)

            if success:
                self.action_history.append(action)

                state_after = self.simulator.get_current_state()
                state_changed = state_before != state_after

                message = f"Action '{action_readable}' executed successfully"
                if not state_changed:
                    message += " but had no effect on the state"

                return {
                    "success": True,
                    "action": action_readable,
                    "message": message,
                    "state_changed": state_changed,
                    "goal_reached": self.simulator.is_goal_reached(),
                    "state_summary": self._format_state_summary(),
                    "step_count": len(self.action_history)
                }
            else:
                return {
                    "success": False,
                    "action": action_readable,
                    "message": f"Action '{action_readable}' failed to execute",
                    "state_changed": False,
                    "goal_reached": False,
                    "state_summary": self._format_state_summary(),
                    "step_count": len(self.action_history)
                }

        except PreconditionNotMetError as e:
            return {
                "success": False,
                "action": action_readable,
                "message": f"Action '{action_readable}' precondition not met: {str(e)}",
                "goal_reached": False,
                "error": "precondition_failed"
            }
        except PDDLExecutionError as e:
            return {
                "success": False,
                "action": action_readable,
                "message": f"Execution error: {str(e)}",
                "goal_reached": False,
                "error": "execution_error"
            }
        except Exception as e:
            return {
                "success": False,
                "action": action_readable,
                "message": f"Unexpected error: {str(e)}",
                "goal_reached": False,
                "error": "unknown_error"
            }

    def get_current_state(self) -> dict[str, Any]:
        """
        Get the current state of the world.

        Returns:
            {
                "predicates": list[str],  # List of true predicates in readable format
                "predicate_count": int,
                "goal_reached": bool,
                "step_count": int
            }
        """
        try:
            state = self.simulator.get_current_state()

            # Format predicates as readable strings
            predicates = []
            for atom in state.atoms:
                if atom.args:
                    predicates.append(f"{atom.predicate}({', '.join(atom.args)})")
                else:
                    predicates.append(atom.predicate)

            return {
                "predicates": predicates,
                "predicate_count": len(predicates),
                "goal_reached": self.simulator.is_goal_reached(),
                "step_count": len(self.action_history)
            }
        except Exception as e:
            return {
                "error": True,
                "message": f"Failed to get current state: {str(e)}",
                "predicates": [],
                "predicate_count": 0
            }

    def is_goal_reached(self) -> dict[str, Any]:
        """
        Check if the goal state has been reached.

        Returns:
            {
                "goal_reached": bool,
                "step_count": int,
                "message": str
            }
        """
        try:
            goal_reached = self.simulator.is_goal_reached()

            return {
                "goal_reached": goal_reached,
                "step_count": len(self.action_history),
                "message": "Goal reached!" if goal_reached else "Goal not yet reached"
            }
        except Exception as e:
            return {
                "error": True,
                "message": f"Failed to check goal: {str(e)}",
                "goal_reached": False
            }

    def reset(self) -> dict[str, Any]:
        """
        Reset to the initial state and clear action history.

        Returns:
            {
                "success": bool,
                "message": str,
                "state_summary": str
            }
        """
        try:
            self.simulator.reset()
            self.action_history = []

            return {
                "success": True,
                "message": "Reset to initial state",
                "state_summary": self._format_state_summary()
            }
        except Exception as e:
            return {
                "success": False,
                "error": True,
                "message": f"Failed to reset: {str(e)}"
            }

    def get_action_history(self) -> dict[str, Any]:
        """
        Get the history of actions taken so far.

        Returns:
            {
                "count": int,
                "actions": list[str],  # Readable action formats
                "goal_reached": bool
            }
        """
        readable_actions = []
        for action_name, args in self.action_history:
            if args:
                readable_actions.append(f"{action_name}({', '.join(args)})")
            else:
                readable_actions.append(action_name)

        return {
            "count": len(readable_actions),
            "actions": readable_actions,
            "goal_reached": self.simulator.is_goal_reached()
        }

    def get_domain(self) -> dict[str, Any]:
        """
        Get the domain PDDL string used to initialize this session.

        Returns:
            {
                "domain": str
            }
        """
        return {"domain": self.simulator.domain_str}

    def get_problem(self) -> dict[str, Any]:
        """
        Get the problem PDDL string used to initialize this session.

        Returns:
            {
                "problem": str
            }
        """
        return {"problem": self.simulator.problem_str}

    def _format_state_summary(self) -> str:
        """
        Format current state as a brief human-readable summary.

        Returns:
            A string summarizing key predicates (limited to avoid overwhelming output)
        """
        try:
            state = self.simulator.get_current_state()

            # Get first few predicates as a sample
            sample_size = 5
            predicates = []
            for i, atom in enumerate(state.atoms):
                if i >= sample_size:
                    predicates.append(f"... and {len(state.atoms) - sample_size} more")
                    break
                if atom.args:
                    predicates.append(f"{atom.predicate}({', '.join(atom.args)})")
                else:
                    predicates.append(atom.predicate)

            return "; ".join(predicates) if predicates else "empty state"
        except Exception:
            return "unable to format state"
