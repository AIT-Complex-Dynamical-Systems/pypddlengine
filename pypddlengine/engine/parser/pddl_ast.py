from __future__ import annotations

from collections.abc import Iterator
from typing import Any


class Node:
    pass


class DomainNode(Node):
    def __init__(self, name: str) -> None:
        self.name = name
        self.children: list[Node] = []

    def add_child(self, node: Node) -> None:
        self.children.append(node)

    def __repr__(self) -> str:
        return f'Domain({self.name}, {self.children})'


class RequirementsNode(Node):
    def __init__(self, requirements: list[str]) -> None:
        self.requirements = requirements

    def __repr__(self) -> str:
        return f'Requirements({self.requirements})'


class TypesNode(Node):
    def __init__(self, types: TypedListNode) -> None:
        self.types = types

    def __repr__(self) -> str:
        return f'Types({self.types})'


class ConstantsNode(Node):
    def __init__(self, constants: TypedListNode) -> None:
        self.constants = constants

    def __repr__(self) -> str:
        return f'Constants({self.constants})'


class PredicatesNode(Node):
    def __init__(self, predicates: list[AtomicFormulaNode]) -> None:
        self.predicates = predicates

    def __repr__(self) -> str:
        return f'Predicates({self.predicates})'


class FunctionsNode(Node):
    def __init__(self, functions: list[AtomicFunctionNode]) -> None:
        self.functions = functions

    def __repr__(self) -> str:
        return f'Functions({self.functions})'


class ActionNode(Node):
    def __init__(self, action_name: str, parameters: TypedListNode, precondition: GDNode | AtomicFormulaNode | None, effect: EffectNode | AtomicFormulaNode | None) -> None:
        self.action_name = action_name
        self.parameters = parameters
        self.precondition = precondition
        self.effect = effect

    def __repr__(self) -> str:
        return f'Action({self.action_name}, {self.parameters}, {self.precondition}, {self.effect})'


class DurativeActionNode(Node):
    def __init__(self, action_name: str, parameters: TypedListNode, duration: DurationConstraintNode | None, condition: GDNode | None, effect: EffectNode | None) -> None:
        self.action_name = action_name
        self.parameters = parameters
        self.duration = duration
        self.condition = condition
        self.effect = effect

    def __repr__(self) -> str:
        return f'DurativeAction({self.action_name}, {self.parameters}, {self.duration}, {self.condition}, {self.effect})'


class TypedListNode(Node):
    def __init__(self, elements: list[Any]) -> None:
        self.elements = elements

    def __iter__(self) -> Iterator[Any]:
        return iter(self.elements)

    def __repr__(self) -> str:
        return f'TypedList({self.elements})'


class TypeNode(Node):
    def __init__(self, type_name: str) -> None:
        self.type_name = type_name

    def __repr__(self) -> str:
        return f'Type({self.type_name})'


class AtomicFormulaNode(Node):
    def __init__(self, predicate: str, variables: TypedListNode) -> None:
        self.predicate = predicate
        self.variables = variables

    def __repr__(self) -> str:
        return f'AtomicFormula({self.predicate}, {self.variables})'

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, AtomicFormulaNode):
            return NotImplemented
        return self.predicate == other.predicate and self.variables.elements == other.variables.elements

    def __hash__(self) -> int:
        return hash((self.predicate, tuple(self.variables.elements)))


class AtomicFunctionNode(Node):
    def __init__(self, function_symbol: str, variables: TypedListNode) -> None:
        self.function_symbol = function_symbol
        self.variables = variables

    def __repr__(self) -> str:
        return f'AtomicFunction({self.function_symbol}, {self.variables})'


class GDNode(Node):
    def __init__(self, gd_type: str, children: list[Any] | None = None) -> None:
        self.gd_type = gd_type
        self.children: list[Any] = children or []

    def __repr__(self) -> str:
        return f'GD({self.gd_type}, {self.children})'


class EffectNode(Node):
    def __init__(self, effect_type: str, children: list[Any] | None = None) -> None:
        self.effect_type = effect_type
        self.children: list[Any] = children or []

    def __repr__(self) -> str:
        return f'Effect({self.effect_type}, {self.children})'


class DurationConstraintNode(Node):
    def __init__(self, constraints: list[Any]) -> None:
        self.constraints = constraints

    def __repr__(self) -> str:
        return f'DurationConstraint({self.constraints})'


class ProblemNode(Node):
    def __init__(self, name: str, domain: str | None, requirements: RequirementsNode | None = None, objects: TypedListNode | None = None, init: InitNode | None = None, goal: GoalNode | None = None, metric: MetricNode | None = None, length: LengthNode | None = None) -> None:
        self.name = name
        self.domain = domain
        self.requirements = requirements
        self.objects = objects
        self.init = init
        self.goal = goal
        self.metric = metric
        self.length = length

    def __repr__(self) -> str:
        return f'Problem({self.name}, {self.domain}, {self.requirements}, {self.objects}, {self.init}, {self.goal}, {self.metric}, {self.length})'


class InitNode(Node):
    def __init__(self, elements: list[AtomicFormulaNode | EffectNode]) -> None:
        self.elements = elements

    def __repr__(self) -> str:
        return f'Init({self.elements})'


class GoalNode(Node):
    def __init__(self, goal: GDNode | AtomicFormulaNode) -> None:
        self.goal = goal

    def __repr__(self) -> str:
        return f'Goal({self.goal})'


class MetricNode(Node):
    def __init__(self, optimization: str, ground_f_exp: Any) -> None:
        self.optimization = optimization
        self.ground_f_exp = ground_f_exp

    def __repr__(self) -> str:
        return f'Metric({self.optimization}, {self.ground_f_exp})'


class LengthNode(Node):
    def __init__(self, length: list[str]) -> None:
        self.length = length

    def __repr__(self) -> str:
        return f'Length({self.length})'
