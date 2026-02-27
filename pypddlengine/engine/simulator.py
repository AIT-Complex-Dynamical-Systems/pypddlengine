from __future__ import annotations

from .exceptions import PDDLExecutionError
from .execution.pddl_execution_model import PDDLExecutionModel
from .execution.execution_components.state import State
from .parser.pddl_plan_parser import PDDLPlanParser


class Simulator:
    def __init__(self, domain_str: str, problem_str: str, plan_str: str | None = None) -> None:
        """
        Initializes the simulator by setting up the execution model, parsing the plan (if provided),
        and preparing the initial state.
        :param domain_str: PDDL domain string
        :param problem_str: PDDL problem string
        :param plan_str: PDDL plan string (optional)
        """
        # Create the execution model
        self.execution_model: PDDLExecutionModel = PDDLExecutionModel(domain_str, problem_str)

        # If a plan is provided, parse it; otherwise, set plan to None
        self.plan: list[tuple[str, tuple[str, ...]]] | None = (
            PDDLPlanParser(plan_str).parse() if plan_str is not None else None
        )

        # Initialize state tracking
        self.domain_str: str = domain_str
        self.problem_str: str = problem_str

        self.current_step_count: int = 0
        self.current_state: State = self.execution_model.get_initial_state()
        self.plan_finished: bool = self.plan is None  # No plan means manual mode

    def step(self, action: tuple[str, tuple[str, ...]] | None = None) -> bool:
        """
        Executes the next action in the plan, or a manually specified action.

        Parameters:
        - action (tuple): A tuple (action_name, args) representing the action to execute.
                          If None, the next action from the plan will be executed (if provided).

        Returns:
        - bool: True if the action was successfully executed, False otherwise.
        """
        is_plan_step: bool = False

        if action is None:
            if self.plan is None:
                raise PDDLExecutionError("No plan provided and no action passed.")

            if self.plan_finished or self.current_step_count >= len(self.plan):
                self.plan_finished = True
                return False

            action = self.plan[self.current_step_count]
            is_plan_step = True

        action_name, args = action

        # Let exceptions propagate to the caller instead of swallowing them
        new_state = self.execution_model.execute_action(
            self.current_state, action_name, args)

        self.current_state = new_state

        # Only increment step counter for plan steps, not manual actions
        if is_plan_step:
            self.current_step_count += 1

            if self.plan is not None and self.current_step_count >= len(self.plan):
                self.plan_finished = True

        return True

    def step_all(self, actions: list[tuple[str, tuple[str, ...]]] | None = None) -> bool:
        """
        Executes all steps either from the provided list of actions or from the plan.
        :param actions: A list of tuples (action_name, args) to execute (optional).
                        If not provided, the plan will be executed.
        :return: True if all steps were successfully executed, False otherwise.
        """
        if actions is not None:
            # Execute provided actions as manual actions
            for action in actions:
                success = self.step(action)
                if not success:
                    return False
            return True

        # Execute from the plan
        if self.plan is None:
            raise PDDLExecutionError("No plan or action list provided to execute.")

        while not self.plan_finished:
            success = self.step()
            if not success:
                return False

        return True

    def reset(self) -> None:
        """
        Resets the simulator to its initial state.
        """
        self.current_step_count = 0
        self.current_state = self.execution_model.get_initial_state()
        self.plan_finished = self.plan is None

    def get_executable_actions(self) -> list[tuple[str, tuple[str, ...]]]:
        """
        Returns executable actions for the current state.
        """
        return self.execution_model.get_executable_actions(self.current_state)

    def get_current_state(self) -> State:
        return self.current_state

    def get_current_step_count(self) -> int:
        return self.current_step_count

    def is_goal_reached(self) -> bool:
        return self.execution_model.is_goal_reached(self.current_state)

    def is_plan_finished(self) -> bool:
        return self.plan_finished

    def get_total_cost(self) -> float:
        return self.current_state.get_fluent("total-cost")

    def get_fluent(self, name: str) -> float:
        return self.current_state.get_fluent(name)

    def get_metric(self) -> tuple[str, str] | None:
        return self.execution_model.get_metric()
