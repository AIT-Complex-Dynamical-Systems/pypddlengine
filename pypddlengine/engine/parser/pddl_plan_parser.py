from __future__ import annotations

import re


class PDDLPlanParser:
    def __init__(self, plan_str: str) -> None:
        """
        Initializes the PDDLPlanParser with the plan string.
        :param plan_str: The plan as a multi-line string, where each line is an action and its arguments.
        """
        self.plan_str = plan_str

    def parse(self) -> list[tuple[str, tuple[str, ...]]]:
        """
        Parses the plan string into a list of (action_name, arguments) tuples.
        Handles multiple formats:
        - Plain: action_name arg1 arg2
        - Parenthesized: (action_name arg1 arg2)
        - Numbered: 0: (action_name arg1 arg2)
        - Comments starting with ;
        - Blank lines
        - Cost comments at end of plan
        :return: A list of tuples (action_name, (arg1, arg2, ...))
        """
        actions: list[tuple[str, tuple[str, ...]]] = []
        lines = self.plan_str.strip().split("\n")

        for line in lines:
            line = line.strip()

            # Skip blank lines
            if not line:
                continue

            # Skip comment lines
            if line.startswith(';'):
                continue

            # Strip numbered prefix like "0: " or "0.000: "
            line = re.sub(r'^\d+(\.\d+)?\s*:\s*', '', line)

            # Strip parentheses if present
            if line.startswith('(') and line.endswith(')'):
                line = line[1:-1].strip()

            # Strip inline comments
            if ';' in line:
                line = line[:line.index(';')].strip()

            if not line:
                continue

            parts = line.strip().split()
            action_name = parts[0]
            arguments = tuple(parts[1:])
            actions.append((action_name, arguments))

        return actions
