from __future__ import annotations

from ..execution.execution_components.action import Action
from ..parser.pddl_ast import (
    ActionNode,
    ConstantsNode,
    DomainNode,
    DurativeActionNode,
    FunctionsNode,
    Node,
    PredicatesNode,
    RequirementsNode,
    TypesNode,
)
from ..exceptions import PDDLExecutionError


class DomainInterpreter:
    def __init__(self, domain_ast: DomainNode) -> None:
        self.domain_ast: DomainNode = domain_ast
        self.actions: dict[str, Action] = {}
        self.types: dict = {}
        self.constants: dict = {}
        self.requirements: set[str] = set()
        self.predicates: dict = {}

    def interpret(self) -> None:
        """
        Main method to interpret the domain AST and extract the actions.
        """
        for child in self.domain_ast.children:
            if isinstance(child, ActionNode):
                self.handle_action(child)
            elif isinstance(child, RequirementsNode):
                self.handle_requirements(child)
            elif isinstance(child, TypesNode):
                self.handle_types(child)
            elif isinstance(child, ConstantsNode):
                self.handle_constants(child)
            elif isinstance(child, PredicatesNode):
                self.handle_predicates(child)
            elif isinstance(child, FunctionsNode):
                pass  # Parsed but not used in execution (numeric fluents not supported)
            elif isinstance(child, DurativeActionNode):
                raise PDDLExecutionError(
                    f"Durative actions are not supported. "
                    f"Action '{child.action_name}' uses :durative-action which requires temporal planning.")
            else:
                raise PDDLExecutionError(
                    f"Unexpected node type in domain: {type(child)}")

    def handle_action(self, action_node: ActionNode) -> None:
        """
        Convert the ActionNode into an executable Action object.
        """
        name: str = action_node.action_name

        # Filter parameters to exclude the type tuples, keeping only variable names
        parameters: list[str] = [
            param for param in action_node.parameters.elements if not isinstance(param, tuple)]

        precondition = action_node.precondition
        effect = action_node.effect

        action = Action(name, parameters, precondition, effect)
        action.parameter_types_node = action_node.parameters
        self.actions[name] = action

    def get_actions(self) -> dict[str, Action]:
        return self.actions

    def uses_typing(self) -> bool:
        """Check if the domain requires :typing."""
        return ':typing' in self.requirements

    def handle_requirements(self, requirements_node: RequirementsNode) -> None:
        self.requirements.update(requirements_node.requirements)

    def handle_types(self, types_node: TypesNode) -> None:
        self.types = types_node.types
        # Build flat type hierarchy: type_name -> parent_type
        self.type_hierarchy: dict[str, str] = {}
        if types_node.types:
            pending: list[str] = []
            for elem in types_node.types.elements:
                if isinstance(elem, tuple) and elem[0] == 'type':
                    for t in pending:
                        self.type_hierarchy[t] = elem[1]
                    pending = []
                elif isinstance(elem, str):
                    pending.append(elem)
            for t in pending:
                self.type_hierarchy[t] = 'object'

    def get_type_hierarchy(self) -> dict[str, str]:
        return getattr(self, 'type_hierarchy', {})

    def handle_constants(self, constants_node: ConstantsNode) -> None:
        self.constants = constants_node.constants
        # Build flat constants dict: constant_name -> type
        self.constants_dict: dict[str, str] = {}
        if constants_node.constants:
            pending: list[str] = []
            for elem in constants_node.constants.elements:
                if isinstance(elem, tuple) and elem[0] == 'type':
                    for c in pending:
                        self.constants_dict[c] = elem[1]
                    pending = []
                elif isinstance(elem, str):
                    pending.append(elem)
            for c in pending:
                self.constants_dict[c] = 'object'

    def get_constants_dict(self) -> dict[str, str]:
        return getattr(self, 'constants_dict', {})

    def handle_predicates(self, predicates_node: PredicatesNode) -> None:
        self.predicates = predicates_node.predicates
