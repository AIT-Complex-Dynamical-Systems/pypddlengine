from __future__ import annotations

from collections.abc import Callable

from ..execution.execution_components.state import State
from ..execution.execution_components.ground_atom import GroundAtom
from ..parser.pddl_ast import (
    AtomicFormulaNode,
    EffectNode,
    GDNode,
    GoalNode,
    InitNode,
    MetricNode,
    ProblemNode,
    TypedListNode,
)
from ..exceptions import PDDLExecutionError


class ProblemInterpreter:
    def __init__(self, problem_ast: ProblemNode, uses_typing: bool = False) -> None:
        self.problem_ast: ProblemNode = problem_ast
        self.uses_typing: bool = uses_typing

        self.objects: dict[str, str] = {}  # Maps object name -> type (or 'object' if untyped)
        self.initial_state: State | None = None
        self.goal_function: Callable[[State], bool] | None = None
        self.unique_arguments: set[str] = set()
        self.metric: tuple[str, str] | None = None  # e.g. ("minimize", "total-cost")

    def interpret(self) -> None:
        """
        Main method to interpret the problem AST.
        """
        self.handle_objects(self.problem_ast.objects)
        self.handle_init(self.problem_ast.init)
        self.goal_function = self.handle_goal(self.problem_ast.goal)
        self.handle_metric(self.problem_ast.metric)

        # Ensure unique_arguments includes all declared objects, not just those in init
        self.unique_arguments.update(self.objects.keys())

    def handle_objects(self, objects_node: TypedListNode | None) -> None:
        """
        Interpret the objects section from the problem file.
        Handles both typed and untyped objects, filtering out type tuples.
        """
        if not objects_node:
            return

        current_objects: list[str] = []
        for element in objects_node.elements:
            if isinstance(element, tuple):
                # This is a type marker tuple like ('type', 'typename')
                if len(element) == 2 and element[0] == 'type':
                    current_type = element[1]
                    for obj in current_objects:
                        self.objects[obj] = current_type
                    current_objects = []
                # Skip other tuples (shouldn't occur, but be safe)
            else:
                current_objects.append(element)

        # Add any remaining objects (no type annotation followed them)
        for obj in current_objects:
            self.objects[obj] = 'object'

    def handle_init(self, init_node: InitNode) -> None:
        """
        Convert the InitNode into an initial state and extract unique arguments.
        """
        atoms: list[GroundAtom] = []
        fluents: dict[str, float] = {}
        for element in init_node.elements:
            if isinstance(element, EffectNode) and element.effect_type == "ASSIGN":
                func_node = element.children[0]
                value_node = element.children[1]
                key = self._build_fluent_key(func_node)
                try:
                    value = float(value_node.predicate)
                except ValueError:
                    value = 0.0
                fluents[key] = value
            elif isinstance(element, AtomicFormulaNode):
                atom = self.handle_atomic_formula(element)
                atoms.append(atom)
                self.extract_unique_arguments_from_formula(element)

        self.initial_state = State(atoms)
        self.initial_state.fluents = fluents

    def handle_goal(self, goal_node: GoalNode | None) -> Callable[[State], bool]:
        """
        Builds a function that checks if the given state satisfies the goal conditions.
        """
        objects = self.objects

        def evaluate_gd(gd_node: GDNode | AtomicFormulaNode, state: State) -> bool:
            if isinstance(gd_node, GDNode):
                if gd_node.gd_type == 'AND':
                    return all(evaluate_gd(child, state) for child in gd_node.children)
                elif gd_node.gd_type == 'OR':
                    return any(evaluate_gd(child, state) for child in gd_node.children)
                elif gd_node.gd_type == 'NOT':
                    return not evaluate_gd(gd_node.children[0], state)
                elif gd_node.gd_type == 'IMPLY':
                    if not evaluate_gd(gd_node.children[0], state):
                        return True
                    return evaluate_gd(gd_node.children[1], state)
                elif gd_node.gd_type == 'EQ':
                    return gd_node.children[0] == gd_node.children[1]
                elif gd_node.gd_type in ('FORALL', 'EXISTS'):
                    typed_list = gd_node.children[0]
                    body = gd_node.children[1]
                    typed_vars = _extract_typed_variables(typed_list)
                    if gd_node.gd_type == 'FORALL':
                        return _eval_forall(typed_vars, body, state)
                    else:
                        return _eval_exists(typed_vars, body, state)
                else:
                    raise PDDLExecutionError(
                        f"Unknown goal description type: {gd_node.gd_type}")
            elif isinstance(gd_node, AtomicFormulaNode):
                predicate: str = gd_node.predicate
                args: tuple[str, ...] = tuple(
                    v for v in gd_node.variables.elements
                    if not isinstance(v, tuple)
                )
                atom = GroundAtom(predicate, args)
                return state.has_atom(atom)
            else:
                raise PDDLExecutionError(
                    f"Unexpected node type in goal evaluation: {type(gd_node)}")

        def _extract_typed_variables(typed_list: TypedListNode) -> list[tuple[str, str]]:
            result: list[tuple[str, str]] = []
            pending: list[str] = []
            for elem in typed_list.elements:
                if isinstance(elem, tuple) and elem[0] == 'type':
                    for var in pending:
                        result.append((var, elem[1]))
                    pending = []
                elif isinstance(elem, str):
                    pending.append(elem)
            for var in pending:
                result.append((var, 'object'))
            return result

        def _eval_forall(
            typed_vars: list[tuple[str, str]],
            body: GDNode | AtomicFormulaNode,
            state: State,
        ) -> bool:
            if not typed_vars:
                return evaluate_gd(body, state)
            var_name, var_type = typed_vars[0]
            matching = [n for n, t in objects.items()
                        if t == var_type or var_type == 'object']
            for obj in matching:
                # For goal evaluation, variables in the body are already ground
                # except for quantified variables — but goals typically use ground atoms
                if not _eval_forall(typed_vars[1:], body, state):
                    return False
            return True

        def _eval_exists(
            typed_vars: list[tuple[str, str]],
            body: GDNode | AtomicFormulaNode,
            state: State,
        ) -> bool:
            if not typed_vars:
                return evaluate_gd(body, state)
            var_name, var_type = typed_vars[0]
            matching = [n for n, t in objects.items()
                        if t == var_type or var_type == 'object']
            for obj in matching:
                if _eval_exists(typed_vars[1:], body, state):
                    return True
            return False

        if goal_node is None:
            return lambda state: True
        else:
            return lambda state: evaluate_gd(goal_node.goal, state)

    def handle_metric(self, metric_node: MetricNode | None) -> None:
        """Extract metric info and ensure the referenced fluent is initialized."""
        if metric_node is None:
            return
        optimization = metric_node.optimization
        if isinstance(metric_node.ground_f_exp, AtomicFormulaNode):
            key = self._build_fluent_key(metric_node.ground_f_exp)
        elif isinstance(metric_node.ground_f_exp, str):
            key = metric_node.ground_f_exp
        else:
            return
        self.metric = (optimization, key)
        # Ensure the fluent exists in the initial state
        if self.initial_state is not None and key not in self.initial_state.fluents:
            self.initial_state.set_fluent(key, 0.0)

    def _build_fluent_key(self, node: AtomicFormulaNode) -> str:
        """Build a fluent key string from a function node."""
        parts = [node.predicate]
        for var in node.variables:
            if not isinstance(var, tuple):
                parts.append(var)
        return " ".join(parts)

    def handle_atomic_formula(self, atomic_formula: AtomicFormulaNode) -> GroundAtom:
        """
        Convert an AtomicFormulaNode into a GroundAtom.
        """
        predicate: str = atomic_formula.predicate
        variables: tuple[str, ...] = tuple(
            v for v in atomic_formula.variables.elements
            if not isinstance(v, tuple)
        )
        return GroundAtom(predicate, variables)

    def extract_unique_arguments_from_formula(self, atomic_formula: AtomicFormulaNode) -> None:
        """
        Extracts the arguments from an atomic formula and adds them to the set of unique arguments.
        """
        for arg in atomic_formula.variables.elements:
            if not isinstance(arg, tuple):
                self.unique_arguments.add(arg)

    def get_initial_state(self) -> State:
        return self.initial_state

    def get_goal_function(self) -> Callable[[State], bool]:
        return self.goal_function

    def get_metric(self) -> tuple[str, str] | None:
        return self.metric
