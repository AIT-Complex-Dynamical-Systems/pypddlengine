"""
Session Logger for PDDL Exploration

Wraps the PDDLExplorationAPI to log all actions and state changes for analysis.
Exports to CSV and JSON formats for research and debugging.
"""

from __future__ import annotations
import csv
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from .api import PDDLExplorationAPI


class PDDLSessionLogger:
    """
    Wrapper around PDDLExplorationAPI that logs all interactions.

    Tracks:
    - Every action executed
    - State before and after each action
    - All query operations (get_state, is_goal_reached, etc.)
    - Return values and success/failure
    - Timestamps

    Exports to CSV and JSON for analysis.
    """

    def __init__(self, domain_str: str, problem_str: str, session_id: str | None = None):
        """
        Initialize a logged PDDL session.

        Args:
            domain_str: PDDL domain definition
            problem_str: PDDL problem definition
            session_id: Optional session identifier (auto-generated if not provided)
        """
        self.api = PDDLExplorationAPI(domain_str, problem_str)
        self.session_id = session_id or self._generate_session_id()
        self.log_entries: list[dict[str, Any]] = []
        self.step_number = 0
        self.session_start_time = time.time()

        # Log initial state
        self._log_entry(
            action_type="init",
            action_name="session_init",
            state_before=self._get_state_snapshot(),
            return_value={"session_id": self.session_id, "status": "initialized"},
            state_after=self._get_state_snapshot(),
            success=True
        )

    def _generate_session_id(self) -> str:
        """Generate a unique session ID based on timestamp"""
        return f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    def _get_state_snapshot(self) -> dict[str, Any]:
        """Get a snapshot of the current state"""
        state_result = self.api.get_current_state()
        return {
            "predicates": state_result.get("predicates", []),
            "predicate_count": state_result.get("predicate_count", 0),
            "goal_reached": state_result.get("goal_reached", False)
        }

    def _log_entry(
        self,
        action_type: str,
        action_name: str,
        state_before: dict[str, Any],
        return_value: dict[str, Any],
        state_after: dict[str, Any],
        success: bool,
        args: list[str] | None = None
    ) -> None:
        """Log an entry for this action"""
        self.step_number += 1

        entry = {
            "session_id": self.session_id,
            "step_number": self.step_number,
            "timestamp": datetime.now().isoformat(),
            "elapsed_seconds": round(time.time() - self.session_start_time, 3),
            "action_type": action_type,  # "action", "query", "reset", "init"
            "action_name": action_name,
            "action_args": args or [],
            "state_before": state_before,
            "state_after": state_after,
            "return_value": return_value,
            "success": success,
            "goal_reached_before": state_before.get("goal_reached", False),
            "goal_reached_after": state_after.get("goal_reached", False),
            "state_changed": state_before != state_after
        }

        self.log_entries.append(entry)

    # Wrapped API methods with logging

    def execute_action(self, action_name: str, args: tuple[str, ...] | list[str] = ()) -> dict[str, Any]:
        """Execute an action and log the interaction"""
        state_before = self._get_state_snapshot()

        result = self.api.execute_action(action_name, args)

        state_after = self._get_state_snapshot()

        self._log_entry(
            action_type="action",
            action_name=action_name,
            args=list(args) if args else [],
            state_before=state_before,
            return_value=result,
            state_after=state_after,
            success=result.get("success", False)
        )

        return result

    def get_available_actions(self) -> dict[str, Any]:
        """Get available actions and log the query"""
        state_before = self._get_state_snapshot()

        result = self.api.get_available_actions()

        self._log_entry(
            action_type="query",
            action_name="get_available_actions",
            state_before=state_before,
            return_value=result,
            state_after=state_before,  # Query doesn't change state
            success=not result.get("error", False)
        )

        return result

    def get_current_state(self) -> dict[str, Any]:
        """Get current state and log the query"""
        state_before = self._get_state_snapshot()

        result = self.api.get_current_state()

        self._log_entry(
            action_type="query",
            action_name="get_current_state",
            state_before=state_before,
            return_value=result,
            state_after=state_before,
            success=not result.get("error", False)
        )

        return result

    def is_goal_reached(self) -> dict[str, Any]:
        """Check goal and log the query"""
        state_before = self._get_state_snapshot()

        result = self.api.is_goal_reached()

        self._log_entry(
            action_type="query",
            action_name="is_goal_reached",
            state_before=state_before,
            return_value=result,
            state_after=state_before,
            success=not result.get("error", False)
        )

        return result

    def reset(self) -> dict[str, Any]:
        """Reset the session and log it"""
        state_before = self._get_state_snapshot()

        result = self.api.reset()

        state_after = self._get_state_snapshot()

        self._log_entry(
            action_type="reset",
            action_name="reset",
            state_before=state_before,
            return_value=result,
            state_after=state_after,
            success=result.get("success", False)
        )

        return result

    def get_action_history(self) -> dict[str, Any]:
        """Get action history and log the query"""
        state_before = self._get_state_snapshot()

        result = self.api.get_action_history()

        self._log_entry(
            action_type="query",
            action_name="get_action_history",
            state_before=state_before,
            return_value=result,
            state_after=state_before,
            success=not result.get("error", False)
        )

        return result

    # Export methods

    def export_to_csv(self, filepath: str | Path) -> None:
        """
        Export session log to CSV file.

        Args:
            filepath: Path to save CSV file
        """
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)

        if not self.log_entries:
            return

        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)

            # Header
            writer.writerow([
                "session_id",
                "step_number",
                "timestamp",
                "elapsed_seconds",
                "action_type",
                "action_name",
                "action_args",
                "state_before_predicates",
                "state_before_predicate_count",
                "goal_reached_before",
                "return_success",
                "return_message",
                "state_after_predicates",
                "state_after_predicate_count",
                "goal_reached_after",
                "state_changed"
            ])

            # Data rows
            for entry in self.log_entries:
                writer.writerow([
                    entry["session_id"],
                    entry["step_number"],
                    entry["timestamp"],
                    entry["elapsed_seconds"],
                    entry["action_type"],
                    entry["action_name"],
                    json.dumps(entry["action_args"]),
                    json.dumps(entry["state_before"]["predicates"][:5]),  # First 5 for readability
                    entry["state_before"]["predicate_count"],
                    entry["goal_reached_before"],
                    entry["return_value"].get("success", "N/A"),
                    entry["return_value"].get("message", ""),
                    json.dumps(entry["state_after"]["predicates"][:5]),
                    entry["state_after"]["predicate_count"],
                    entry["goal_reached_after"],
                    entry["state_changed"]
                ])

    def export_to_json(self, filepath: str | Path) -> None:
        """
        Export complete session log to JSON file.

        Args:
            filepath: Path to save JSON file
        """
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)

        export_data = {
            "session_id": self.session_id,
            "session_start": datetime.fromtimestamp(self.session_start_time).isoformat(),
            "total_steps": self.step_number,
            "total_duration_seconds": round(time.time() - self.session_start_time, 3),
            "final_state": self._get_state_snapshot(),
            "log_entries": self.log_entries
        }

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2)

    def get_summary(self) -> dict[str, Any]:
        """Get a summary of the session"""
        actions_executed = [e for e in self.log_entries if e["action_type"] == "action"]
        successful_actions = [e for e in actions_executed if e["success"]]

        return {
            "session_id": self.session_id,
            "total_steps": self.step_number,
            "duration_seconds": round(time.time() - self.session_start_time, 3),
            "actions_executed": len(actions_executed),
            "successful_actions": len(successful_actions),
            "queries_made": len([e for e in self.log_entries if e["action_type"] == "query"]),
            "resets": len([e for e in self.log_entries if e["action_type"] == "reset"]),
            "goal_reached": self._get_state_snapshot()["goal_reached"],
            "action_types": {
                action_type: len([e for e in self.log_entries if e["action_type"] == action_type])
                for action_type in ["action", "query", "reset", "init"]
            }
        }

    def print_summary(self) -> None:
        """Print a human-readable summary of the session"""
        summary = self.get_summary()

        print("=" * 60)
        print(f"PDDL Session Summary: {summary['session_id']}")
        print("=" * 60)
        print(f"Total Steps: {summary['total_steps']}")
        print(f"Duration: {summary['duration_seconds']:.3f} seconds")
        print(f"Actions Executed: {summary['actions_executed']}")
        print(f"Successful Actions: {summary['successful_actions']}")
        print(f"Queries Made: {summary['queries_made']}")
        print(f"Resets: {summary['resets']}")
        print(f"Goal Reached: {summary['goal_reached']}")
        print("=" * 60)
