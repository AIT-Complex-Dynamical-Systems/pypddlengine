from __future__ import annotations

import sys
from collections import OrderedDict
from itertools import product
from typing import Any

from ..exceptions import (
    ActionNotFoundError,
    PDDLExecutionError,
    PDDLSemanticError,
    PreconditionNotMetError,
)
from ..interpreter.domain_interpreter import DomainInterpreter
from ..interpreter.problem_interpreter import ProblemInterpreter
from ..parser.pddl_ast import DomainNode, ProblemNode
from ..parser.pddl_domain_parser import DomainParser
from ..parser.pddl_lexer import Lexer
from ..parser.pddl_problem_parser import ProblemParser
from ..parser.pddl_semantic_validator import SemanticValidator
from .execution_components.action import Action
from .execution_components.state import State


class Cache:
    def __init__(self, max_size_mb: float | None = None) -> None:
        """
        Initializes the cache with an optional maximum size in megabytes.
        :param max_size_mb: Maximum size of the cache in megabytes.
        """
        self._cache: OrderedDict[int, Any] = OrderedDict()
        self.max_size: int | None = int(max_size_mb * 1024 * 1024) if max_size_mb else None
        self.current_size: int = 0

    def get(self, key: int) -> Any | None:
        value = self._cache.get(key)
        if value is not None:
            self._cache.move_to_end(key)
        return value

    def set(self, key: int, value: Any) -> None:
        if key in self._cache:
            old_value = self._cache.pop(key)
            old_size = self._estimate_size(old_value)
            self.current_size -= old_size

        self._cache[key] = value
        self._cache.move_to_end(key)
        entry_size = self._estimate_size(value)
        self.current_size += entry_size
        self._evict_if_needed()

    def _evict_if_needed(self) -> None:
        while self.max_size is not None and self.current_size > self.max_size:
            key, value = self._cache.popitem(last=False)
            entry_size = self._estimate_size(value)
            self.current_size -= entry_size

    def _estimate_size(self, obj: Any) -> int:
        return sys.getsizeof(obj)

    def clear(self) -> None:
        self._cache.clear()
        self.current_size = 0


class PDDLExecutionModel:
    def __init__(
        self,
        domain_str: str,
        problem_str: str,
        use_cache: bool = True,
        max_cache_size_mb: float | None = None,
    ) -> None:
        """
        Initializes the PDDLExecutionModel with optional caching.
        :param domain_str: The PDDL domain description as a string.
        :param problem_str: The PDDL problem description as a string.
        :param use_cache: Boolean flag indicating whether caching should be used.
        :param max_cache_size_mb: Maximum size of the cache in megabytes.
        """
        # Parse the domain and problem strings
        domain_ast = self._parse_domain(domain_str)
        problem_ast = self._parse_problem(problem_str)

        validator = SemanticValidator(domain_ast, problem_ast)
        is_valid = validator.validate()
        if not is_valid:
            raise PDDLSemanticError(
                "Semantic validation failed. Check domain and problem definitions.")

        # Interpret the domain and problem
        self.domain_interpreter: DomainInterpreter = DomainInterpreter(domain_ast)
        self.domain_interpreter.interpret()

        # Pass uses_typing flag from domain to problem interpreter
        uses_typing = self.domain_interpreter.uses_typing()
        self.problem_interpreter: ProblemInterpreter = ProblemInterpreter(
            problem_ast, uses_typing=uses_typing
        )
        self.problem_interpreter.interpret()

        # Merge domain constants into problem objects
        constants_dict = self.domain_interpreter.get_constants_dict()
        for const_name, const_type in constants_dict.items():
            if const_name not in self.problem_interpreter.objects:
                self.problem_interpreter.objects[const_name] = const_type
            self.problem_interpreter.unique_arguments.add(const_name)

        # Set up the actions, initial state, and goal function
        self.actions: dict[str, Action] = self.domain_interpreter.get_actions()
        self.initial_state: State = self.problem_interpreter.get_initial_state()
        self.goal_function = self.problem_interpreter.get_goal_function()

        # Inject objects and type hierarchy into actions for exists/forall support
        type_hierarchy = self.domain_interpreter.get_type_hierarchy()
        all_objects = self.problem_interpreter.objects
        for action in self.actions.values():
            action.objects = all_objects
            action.type_hierarchy = type_hierarchy

        # Store metric info
        self.metric: tuple[str, str] | None = self.problem_interpreter.get_metric()

        # Initialize the cache
        self.use_cache: bool = use_cache
        self.cache: Cache | None = Cache(max_size_mb=max_cache_size_mb) if use_cache else None

    def _parse_domain(self, domain_str: str) -> DomainNode:
        lexer = Lexer(domain_str)
        tokens = lexer.generate_tokens()
        parser = DomainParser(tokens)
        return parser.parse()

    def _parse_problem(self, problem_str: str) -> ProblemNode:
        lexer = Lexer(problem_str)
        tokens = lexer.generate_tokens()
        parser = ProblemParser(tokens)
        return parser.parse()

    def execute_action(self, state: State, action_name: str, args: tuple[str, ...]) -> State:
        """
        Executes the given action with the specified arguments and returns the new state.
        :param state: The current state of the world (as a State object).
        :param action_name: Name of the action to execute.
        :param args: List of arguments to pass to the action.
        :return: The new state after applying the action.
        """
        if action_name not in self.actions:
            raise ActionNotFoundError(
                f"Action '{action_name}' not found in available actions.")

        action = self.actions[action_name]

        # Unpack the (bool, message) tuple from is_applicable
        applicable, failure_message = action.is_applicable(state, args)
        if not applicable:
            raise PreconditionNotMetError(
                f"Action '{action_name}' is not applicable with the given arguments: {args}. {failure_message}")

        # Apply the action and return the new state
        new_state = action.execute(state, args)
        return new_state

    def is_goal_reached(self, state: State) -> bool:
        return self.goal_function(state)

    def get_initial_state(self) -> State:
        return self.initial_state.copy()

    def get_executable_actions(self, state: State) -> list[tuple[str, tuple[str, ...]]]:
        """
        Returns a list of executable actions with their applicable arguments based on the current state.
        Uses lazy grounding: binds variables via precondition-driven joins on state atoms.
        """
        if self.use_cache:
            state_key = hash(state)
            cached_result = self.cache.get(state_key)
            if cached_result is not None:
                return cached_result

        # Build predicate index: predicate_name -> list of GroundAtom
        predicate_index: dict[str, list] = {}
        for atom in state.atoms:
            predicate_index.setdefault(atom.predicate, []).append(atom)

        executable_actions: list[tuple[str, tuple[str, ...]]] = []

        for action_name, action in self.actions.items():
            candidates = self._generate_candidates(action, predicate_index, state)
            for args in candidates:
                applicable, _ = action.is_applicable(state, args)
                if applicable:
                    executable_actions.append((action_name, args))

        if self.use_cache:
            self.cache.set(state_key, executable_actions)

        return executable_actions

    def _generate_candidates(
        self,
        action: Action,
        predicate_index: dict[str, list],
        state: State,
    ) -> list[tuple[str, ...]]:
        """Generate candidate argument tuples using precondition-driven variable binding.

        Uses greedy selectivity-ordered joins: at each step, pick the precondition
        with the most already-bound variables (ties broken by fewest matching atoms).
        After each join step, prune bindings using fully-ground negative preconditions.
        """
        typed_params = action.get_typed_parameters()
        positive_preconds = action.get_positive_preconditions()
        negative_preconds = action.get_negative_preconditions()

        if not action.parameters:
            return [()]

        param_type_map: dict[str, str] = {name: typ for name, typ in typed_params}
        param_set: set[str] = set(action.parameters)

        # Pre-compute precondition metadata
        remaining: list[tuple[list[str], str, list]] = []
        for precond in positive_preconds:
            precond_vars = [v for v in precond.variables.elements if isinstance(v, str)]
            pred_name = precond.predicate.lower()
            matching_atoms = predicate_index.get(pred_name, [])
            if not matching_atoms:
                return []
            if any(v in param_set for v in precond_vars):
                remaining.append((precond_vars, pred_name, matching_atoms))

        # Pre-compute negative precondition var lists
        neg_info: list[tuple[list[str], str]] = []
        for precond in negative_preconds:
            precond_vars = [v for v in precond.variables.elements if isinstance(v, str)]
            pred_name = precond.predicate.lower()
            if any(v in param_set for v in precond_vars):
                neg_info.append((precond_vars, pred_name))

        # Build state atom set for fast negative checks
        state_atoms = state.atoms

        bindings: list[dict[str, str]] = [{}]
        seen: set[frozenset[tuple[str, str]]] = {frozenset()}
        bound_vars: set[str] = set()

        # Greedy join ordering: pick precondition with most bound vars, then fewest atoms
        while remaining and bindings:
            best_idx = self._pick_best_precondition(remaining, bound_vars)
            precond_vars, pred_name, matching_atoms = remaining.pop(best_idx)

            new_bindings: list[dict[str, str]] = []
            new_seen: set[frozenset[tuple[str, str]]] = set()

            for binding in bindings:
                for atom in matching_atoms:
                    if len(atom.args) != len(precond_vars):
                        continue
                    extended = self._try_extend_binding(
                        binding, precond_vars, atom.args, param_type_map, action
                    )
                    if extended is not None:
                        key = frozenset(extended.items())
                        if key not in new_seen:
                            new_seen.add(key)
                            new_bindings.append(extended)

            bindings = new_bindings
            seen = new_seen

            # Update bound vars
            for v in precond_vars:
                if v in param_set:
                    bound_vars.add(v)

            # Prune using negative preconditions that are now fully ground
            if neg_info and bindings:
                bindings = self._prune_with_negatives(
                    bindings, neg_info, bound_vars, param_set, state_atoms
                )

        if not bindings:
            return []

        # Fill remaining unbound parameters
        param_names = action.parameters
        result: list[tuple[str, ...]] = []
        for binding in bindings:
            unbound = [p for p in param_names if p not in binding]
            if not unbound:
                args = tuple(binding[p] for p in param_names)
                result.append(args)
            else:
                unbound_domains: list[list[str]] = []
                for p in unbound:
                    p_type = param_type_map.get(p, 'object')
                    unbound_domains.append(action._get_objects_of_type(p_type))
                for combo in product(*unbound_domains):
                    extended = dict(binding)
                    for p, val in zip(unbound, combo):
                        extended[p] = val
                    args = tuple(extended[p] for p in param_names)
                    result.append(args)

        return result

    @staticmethod
    def _pick_best_precondition(
        remaining: list[tuple[list[str], str, list]],
        bound_vars: set[str],
    ) -> int:
        """Pick the precondition index with most already-bound variables,
        breaking ties by fewest matching atoms."""
        best_idx = 0
        best_bound_count = -1
        best_atom_count = float('inf')
        for i, (precond_vars, _, matching_atoms) in enumerate(remaining):
            bound_count = sum(1 for v in precond_vars if v in bound_vars)
            atom_count = len(matching_atoms)
            if bound_count > best_bound_count or (
                bound_count == best_bound_count and atom_count < best_atom_count
            ):
                best_idx = i
                best_bound_count = bound_count
                best_atom_count = atom_count
        return best_idx

    @staticmethod
    def _prune_with_negatives(
        bindings: list[dict[str, str]],
        neg_info: list[tuple[list[str], str]],
        bound_vars: set[str],
        param_set: set[str],
        state_atoms: set,
    ) -> list[dict[str, str]]:
        """Prune bindings using negative preconditions whose variables are all bound."""
        from .execution_components.ground_atom import GroundAtom

        # Find negative preconditions that are now fully ground
        checkable: list[tuple[list[str], str]] = []
        for neg_vars, neg_pred in neg_info:
            param_vars = [v for v in neg_vars if v in param_set]
            if all(v in bound_vars for v in param_vars):
                checkable.append((neg_vars, neg_pred))

        if not checkable:
            return bindings

        pruned: list[dict[str, str]] = []
        for binding in bindings:
            keep = True
            for neg_vars, neg_pred in checkable:
                ground_args = tuple(
                    binding.get(v, v) for v in neg_vars if not isinstance(v, tuple)
                )
                atom = GroundAtom(neg_pred, ground_args)
                if atom in state_atoms:
                    keep = False
                    break
            if keep:
                pruned.append(binding)
        return pruned

    def _try_extend_binding(
        self,
        binding: dict[str, str],
        precond_vars: list[str],
        atom_args: tuple[str, ...],
        param_type_map: dict[str, str],
        action: Action,
    ) -> dict[str, str] | None:
        """Try to extend a binding with new variable assignments from a matching atom.
        Returns the extended binding or None if inconsistent."""
        new_binding = dict(binding)
        for var, val in zip(precond_vars, atom_args):
            if var.startswith('?'):
                # This is a parameter variable
                if var in new_binding:
                    # Already bound — check consistency
                    if new_binding[var] != val:
                        return None
                else:
                    # New binding — check type compatibility
                    if var in param_type_map:
                        expected_type = param_type_map[var]
                        if expected_type != 'object' and action.type_hierarchy:
                            obj_type = action.objects.get(val)
                            if obj_type and not action._is_subtype(obj_type, expected_type):
                                return None
                    new_binding[var] = val
            else:
                # Constant in precondition — must match exactly
                if var.lower() != val:
                    return None
        return new_binding

    def get_metric(self) -> tuple[str, str] | None:
        return self.metric
