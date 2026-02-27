from __future__ import annotations

from ...parser.pddl_ast import GDNode, AtomicFormulaNode, EffectNode, TypedListNode
from ...execution.execution_components.ground_atom import GroundAtom
from ...execution.execution_components.state import State
from ...exceptions import PreconditionNotMetError, PDDLExecutionError


class Action:
    def __init__(
        self,
        name: str,
        parameters: list[str],
        precondition: GDNode | AtomicFormulaNode | None,
        effect: EffectNode | AtomicFormulaNode | None,
    ) -> None:
        self.name: str = name
        self.parameters: list[str] = parameters
        self.precondition: GDNode | AtomicFormulaNode | None = precondition
        self.effect: EffectNode | AtomicFormulaNode | None = effect
        # Injected by PDDLExecutionModel after construction
        self.objects: dict[str, str] = {}  # object_name -> type_name
        self.type_hierarchy: dict[str, str] = {}  # type_name -> parent_type_name
        # Lazy grounding caches (populated on first use)
        self._typed_params_cache: list[tuple[str, str]] | None = None
        self._positive_preconditions_cache: list[AtomicFormulaNode] | None = None
        self._negative_preconditions_cache: list[AtomicFormulaNode] | None = None

    def _build_parameter_mapping(self, args: tuple[str, ...]) -> dict[str, str]:
        """Build a mapping from parameter names to argument values, filtering out type tuples."""
        return {param: arg for param, arg in zip(self.parameters, args)
                if isinstance(param, str)}

    def get_typed_parameters(self) -> list[tuple[str, str]]:
        """Return [(param_name, type_name), ...] for this action's parameters.
        Uses the parameter_types_node if available, otherwise defaults to 'object'."""
        if self._typed_params_cache is not None:
            return self._typed_params_cache
        if hasattr(self, 'parameter_types_node') and self.parameter_types_node is not None:
            self._typed_params_cache = self._extract_typed_variables(self.parameter_types_node)
        else:
            self._typed_params_cache = [(p, 'object') for p in self.parameters]
        return self._typed_params_cache

    def get_positive_preconditions(self) -> list[AtomicFormulaNode]:
        """Extract positive atomic preconditions suitable for join-based binding.
        Only collects AtomicFormulaNode from AND conjunctions and top-level atoms.
        Skips NOT, OR, EXISTS, FORALL, EQ, IMPLY branches."""
        if self._positive_preconditions_cache is not None:
            return self._positive_preconditions_cache
        result: list[AtomicFormulaNode] = []
        self._collect_positive_preconditions(self.precondition, result)
        self._positive_preconditions_cache = result
        return self._positive_preconditions_cache

    def _collect_positive_preconditions(
        self,
        node: GDNode | AtomicFormulaNode | None,
        result: list[AtomicFormulaNode],
    ) -> None:
        """Walk the precondition tree collecting positive atomic formulas."""
        if node is None:
            return
        if isinstance(node, AtomicFormulaNode):
            result.append(node)
        elif isinstance(node, GDNode):
            if node.gd_type == "AND":
                for child in node.children:
                    self._collect_positive_preconditions(child, result)
            # Skip NOT, OR, EXISTS, FORALL, EQ, IMPLY — can't use for positive binding

    def get_negative_preconditions(self) -> list[AtomicFormulaNode]:
        """Extract atomic formulas inside NOT nodes from precondition AND tree."""
        if self._negative_preconditions_cache is not None:
            return self._negative_preconditions_cache
        result: list[AtomicFormulaNode] = []
        self._collect_negative_preconditions(self.precondition, result)
        self._negative_preconditions_cache = result
        return self._negative_preconditions_cache

    def _collect_negative_preconditions(
        self,
        node: GDNode | AtomicFormulaNode | None,
        result: list[AtomicFormulaNode],
    ) -> None:
        """Walk the precondition tree collecting negated atomic formulas."""
        if node is None:
            return
        if isinstance(node, GDNode):
            if node.gd_type == "AND":
                for child in node.children:
                    self._collect_negative_preconditions(child, result)
            elif node.gd_type == "NOT":
                child = node.children[0]
                if isinstance(child, AtomicFormulaNode):
                    result.append(child)

    def _is_subtype(self, child_type: str, parent_type: str) -> bool:
        """Check if child_type is the same as or a subtype of parent_type."""
        if child_type == parent_type:
            return True
        if parent_type == 'object':
            return True
        current = child_type
        visited: set[str] = {current}
        while current in self.type_hierarchy:
            current = self.type_hierarchy[current]
            if current == parent_type:
                return True
            if current in visited:
                break
            visited.add(current)
        return False

    def _get_objects_of_type(self, type_name: str) -> list[str]:
        """Return all objects whose type matches or is a subtype of the given type."""
        if type_name == 'object' or not self.type_hierarchy:
            return list(self.objects.keys())
        return [name for name, obj_type in self.objects.items()
                if self._is_subtype(obj_type, type_name)]

    def _extract_typed_variables(self, typed_list: TypedListNode) -> list[tuple[str, str]]:
        """Extract (variable_name, type_name) pairs from a TypedListNode."""
        result: list[tuple[str, str]] = []
        pending: list[str] = []
        for elem in typed_list.elements:
            if isinstance(elem, tuple) and elem[0] == 'type':
                for var in pending:
                    result.append((var, elem[1]))
                pending = []
            elif isinstance(elem, str):
                pending.append(elem)
        # Remaining variables have implicit type 'object'
        for var in pending:
            result.append((var, 'object'))
        return result

    def is_applicable(self, state: State, args: tuple[str, ...]) -> tuple[bool, str | None]:
        """
        Check if the action's preconditions are met.
        Returns a tuple: (bool, message), where the bool indicates if the action is applicable,
        and the message provides details on why it failed (or None if applicable).
        """
        parameter_mapping = self._build_parameter_mapping(args)

        # If no precondition is specified, action is always applicable
        if self.precondition is None:
            return True, None

        success, failed_precondition = self.evaluate_gd(self.precondition, parameter_mapping, state)
        if success:
            return True, None
        else:
            error_message = f"Action '{self.name}' precondition failed: {failed_precondition} with {parameter_mapping}"
            return False, error_message

    def execute(self, state: State, args: tuple[str, ...]) -> State:
        """
        Apply the action's effects to the current state.
        Raises an exception if the preconditions are not met.
        """
        applicable, failure_message = self.is_applicable(state, args)
        if not applicable:
            raise PreconditionNotMetError(f"Action '{self.name}' cannot be executed: {failure_message}")

        parameter_mapping = self._build_parameter_mapping(args)

        new_state = state.copy()
        self.apply_effect(self.effect, parameter_mapping, new_state)
        return new_state

    def evaluate_gd(
        self,
        gd_node: GDNode | AtomicFormulaNode | None,
        parameter_mapping: dict[str, str],
        state: State,
    ) -> tuple[bool, GDNode | AtomicFormulaNode | None]:
        """
        Evaluate the goal description (GDNode) against the current state.
        Returns a tuple: (bool, failed_precondition) where bool indicates success,
        and failed_precondition gives details about the failing condition if not met.
        """
        if isinstance(gd_node, GDNode):
            if gd_node.gd_type == "AND":
                for child in gd_node.children:
                    success, failed_precondition = self.evaluate_gd(child, parameter_mapping, state)
                    if not success:
                        return False, failed_precondition
                return True, None
            elif gd_node.gd_type == "OR":
                if any(self.evaluate_gd(child, parameter_mapping, state)[0] for child in gd_node.children):
                    return True, None
                return False, gd_node
            elif gd_node.gd_type == "NOT":
                if self.evaluate_gd(gd_node.children[0], parameter_mapping, state)[0]:
                    return False, gd_node.children[0]
                return True, None
            elif gd_node.gd_type == "IMPLY":
                # imply(A, B) = or(not(A), B)
                antecedent_holds = self.evaluate_gd(gd_node.children[0], parameter_mapping, state)[0]
                if not antecedent_holds:
                    return True, None  # Antecedent false → implication is true
                return self.evaluate_gd(gd_node.children[1], parameter_mapping, state)
            elif gd_node.gd_type == "EQ":
                left = parameter_mapping.get(gd_node.children[0], gd_node.children[0])
                right = parameter_mapping.get(gd_node.children[1], gd_node.children[1])
                if left == right:
                    return True, None
                return False, gd_node
            elif gd_node.gd_type == "FORALL":
                typed_list = gd_node.children[0]
                body = gd_node.children[1]
                typed_vars = self._extract_typed_variables(typed_list)
                return self._evaluate_quantifier_forall(typed_vars, body, parameter_mapping, state)
            elif gd_node.gd_type == "EXISTS":
                typed_list = gd_node.children[0]
                body = gd_node.children[1]
                typed_vars = self._extract_typed_variables(typed_list)
                return self._evaluate_quantifier_exists(typed_vars, body, parameter_mapping, state)
            else:
                raise PDDLExecutionError(f"Unknown GD type: {gd_node.gd_type}")

        elif isinstance(gd_node, AtomicFormulaNode):
            substituted_variables = tuple(
                parameter_mapping.get(var, var) for var in gd_node.variables
                if not isinstance(var, tuple)
            )
            atom = GroundAtom(gd_node.predicate, substituted_variables)

            if atom in state.atoms:
                return True, None
            else:
                return False, gd_node

        else:
            raise PDDLExecutionError(f"Unknown GD node type: {type(gd_node)}")

    def _evaluate_quantifier_forall(
        self,
        typed_vars: list[tuple[str, str]],
        body: GDNode | AtomicFormulaNode,
        parameter_mapping: dict[str, str],
        state: State,
    ) -> tuple[bool, GDNode | AtomicFormulaNode | None]:
        """Evaluate forall: body must hold for all combinations of typed variables."""
        if not typed_vars:
            return self.evaluate_gd(body, parameter_mapping, state)

        var_name, var_type = typed_vars[0]
        remaining_vars = typed_vars[1:]
        for obj in self._get_objects_of_type(var_type):
            extended_mapping = {**parameter_mapping, var_name: obj}
            success, failed = self._evaluate_quantifier_forall(
                remaining_vars, body, extended_mapping, state)
            if not success:
                return False, failed
        return True, None

    def _evaluate_quantifier_exists(
        self,
        typed_vars: list[tuple[str, str]],
        body: GDNode | AtomicFormulaNode,
        parameter_mapping: dict[str, str],
        state: State,
    ) -> tuple[bool, GDNode | AtomicFormulaNode | None]:
        """Evaluate exists: body must hold for at least one combination of typed variables."""
        if not typed_vars:
            return self.evaluate_gd(body, parameter_mapping, state)

        var_name, var_type = typed_vars[0]
        remaining_vars = typed_vars[1:]
        for obj in self._get_objects_of_type(var_type):
            extended_mapping = {**parameter_mapping, var_name: obj}
            success, _ = self._evaluate_quantifier_exists(
                remaining_vars, body, extended_mapping, state)
            if success:
                return True, None
        return False, body

    def apply_effect(
        self,
        effect_node: EffectNode | AtomicFormulaNode | None,
        parameter_mapping: dict[str, str],
        state: State,
        eval_state: State | None = None,
    ) -> None:
        """
        Apply the effect to the state.

        Args:
            effect_node: The effect to apply.
            parameter_mapping: Variable-to-object bindings.
            state: The state to modify (effects are applied here).
            eval_state: The state used for evaluating WHEN conditions.
                        If None, uses `state`. Set by FORALL to ensure
                        conditions are evaluated against the pre-forall state
                        (PDDL parallel semantics).
        """
        if isinstance(effect_node, EffectNode):
            if effect_node.effect_type == "AND":
                for child in effect_node.children:
                    self.apply_effect(child, parameter_mapping, state, eval_state)
            elif effect_node.effect_type == "NOT":
                child = effect_node.children[0]
                if isinstance(child, AtomicFormulaNode):
                    substituted_variables = tuple(
                        parameter_mapping.get(var, var) for var in child.variables
                        if not isinstance(var, tuple)
                    )
                    atom = GroundAtom(child.predicate, substituted_variables)
                    state.atoms.discard(atom)
            elif effect_node.effect_type == "WHEN":
                condition = effect_node.children[0]
                effect = effect_node.children[1]
                # Evaluate condition against eval_state (original state in forall context)
                condition_state = eval_state if eval_state is not None else state
                success, _ = self.evaluate_gd(condition, parameter_mapping, condition_state)
                if success:
                    self.apply_effect(effect, parameter_mapping, state, eval_state)
            elif effect_node.effect_type == "FORALL":
                typed_list = effect_node.children[0]
                effect = effect_node.children[1]
                typed_vars = self._extract_typed_variables(typed_list)
                # Snapshot the state before forall iteration so WHEN conditions
                # are evaluated against the original state (PDDL parallel semantics)
                forall_eval_state = state.copy()
                self._apply_forall_effect(typed_vars, effect, parameter_mapping, state, forall_eval_state)
            elif effect_node.effect_type in ("ASSIGN", "INCREASE", "DECREASE", "SCALE_UP", "SCALE_DOWN"):
                self._apply_numeric_effect(effect_node, parameter_mapping, state)
            else:
                raise PDDLExecutionError(f"Unknown effect type: {effect_node.effect_type}")
        elif isinstance(effect_node, AtomicFormulaNode):
            substituted_variables = tuple(
                parameter_mapping.get(var, var) for var in effect_node.variables
                if not isinstance(var, tuple)
            )
            atom = GroundAtom(effect_node.predicate, substituted_variables)
            state.atoms.add(atom)
        else:
            raise PDDLExecutionError(f"Unexpected node type in apply_effect: {type(effect_node)}")

    def _apply_forall_effect(
        self,
        typed_vars: list[tuple[str, str]],
        effect: EffectNode | AtomicFormulaNode,
        parameter_mapping: dict[str, str],
        state: State,
        eval_state: State | None = None,
    ) -> None:
        """Apply an effect for all combinations of typed variables."""
        if not typed_vars:
            self.apply_effect(effect, parameter_mapping, state, eval_state)
            return

        var_name, var_type = typed_vars[0]
        remaining_vars = typed_vars[1:]
        for obj in self._get_objects_of_type(var_type):
            extended_mapping = {**parameter_mapping, var_name: obj}
            self._apply_forall_effect(remaining_vars, effect, extended_mapping, state, eval_state)

    def _build_fluent_key(
        self,
        node: AtomicFormulaNode,
        parameter_mapping: dict[str, str],
    ) -> str:
        """Build a fluent key string from a function term node."""
        parts = [node.predicate]
        for var in node.variables:
            if isinstance(var, tuple):
                continue
            parts.append(parameter_mapping.get(var, var))
        return " ".join(parts)

    def _evaluate_numeric_value(
        self,
        node: AtomicFormulaNode,
        parameter_mapping: dict[str, str],
        state: State,
    ) -> float:
        """Evaluate a numeric value expression (literal or fluent reference)."""
        # Try to parse as a numeric literal first
        try:
            return float(node.predicate)
        except ValueError:
            pass
        # Otherwise treat as a fluent reference
        key = self._build_fluent_key(node, parameter_mapping)
        return state.get_fluent(key)

    def _apply_numeric_effect(
        self,
        effect_node: EffectNode,
        parameter_mapping: dict[str, str],
        state: State,
    ) -> None:
        """Apply a numeric effect (assign/increase/decrease/scale-up/scale-down)."""
        func_node = effect_node.children[0]
        value_node = effect_node.children[1]

        key = self._build_fluent_key(func_node, parameter_mapping)
        value = self._evaluate_numeric_value(value_node, parameter_mapping, state)
        current = state.get_fluent(key)

        op = effect_node.effect_type
        if op == "ASSIGN":
            state.set_fluent(key, value)
        elif op == "INCREASE":
            state.set_fluent(key, current + value)
        elif op == "DECREASE":
            state.set_fluent(key, current - value)
        elif op == "SCALE_UP":
            state.set_fluent(key, current * value)
        elif op == "SCALE_DOWN":
            if value == 0:
                raise PDDLExecutionError("Division by zero in scale-down effect")
            state.set_fluent(key, current / value)
