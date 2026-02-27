from __future__ import annotations

from typing import Any

from .pddl_ast import (
    DomainNode, ProblemNode, RequirementsNode, TypesNode, ConstantsNode,
    PredicatesNode, FunctionsNode, ActionNode, DurativeActionNode,
    AtomicFormulaNode, GDNode, InitNode, GoalNode, TypedListNode, Node
)


SymbolTable = dict[str, Any]


class DomainInstance:
    def __init__(self, domain_ast: DomainNode) -> None:
        self.domain_ast = domain_ast
        self.symbol_table: SymbolTable = {
            'types': {},        # type_name -> parent_type_name
            'constants': {},    # constant_name -> type_name
            'predicates': {},   # predicate_name -> parameter_list
            'functions': {},    # function_name -> parameter_list
            'actions': {},      # action_name -> action_definition
            'requirements': set(),
        }
        self.errors: list[str] = []

    def build(self) -> tuple[SymbolTable, list[str]]:
        # Traverse the domain AST and collect definitions
        self.collect_definitions(self.domain_ast)
        # Return the symbol table and any errors
        return self.symbol_table, self.errors

    def collect_definitions(self, domain_node: DomainNode) -> None:
        for child in domain_node.children:
            if isinstance(child, RequirementsNode):
                self.collect_requirements(child)
            elif isinstance(child, TypesNode):
                self.collect_types(child)
            elif isinstance(child, ConstantsNode):
                self.collect_constants(child)
            elif isinstance(child, PredicatesNode):
                self.collect_predicates(child)
            elif isinstance(child, FunctionsNode):
                self.collect_functions(child)
            elif isinstance(child, (ActionNode, DurativeActionNode)):
                self.collect_action(child)
            else:
                self.errors.append(
                    f"Unknown node type in domain: {type(child)}")

    def collect_requirements(self, requirements_node: RequirementsNode) -> None:
        self.symbol_table['requirements'].update(
            requirements_node.requirements)

    def collect_types(self, types_node: TypesNode) -> None:
        elements = types_node.types.elements  # Assuming this is a TypedListNode
        current_types: list[str] = []
        current_parent_type = 'object'
        for elem in elements:
            if isinstance(elem, tuple) and elem[0] == 'type':
                current_parent_type = elem[1]
                for type_name in current_types:
                    if type_name in self.symbol_table['types']:
                        self.errors.append(
                            f"Duplicate type definition: '{type_name}'")
                    else:
                        self.symbol_table['types'][type_name] = current_parent_type
                current_types = []
            else:
                current_types.append(elem)
        # Add any remaining types
        for type_name in current_types:
            if type_name in self.symbol_table['types']:
                self.errors.append(f"Duplicate type definition: '{type_name}'")
            else:
                self.symbol_table['types'][type_name] = current_parent_type

    def collect_constants(self, constants_node: ConstantsNode) -> None:
        """Collect constants from the domain."""
        elements = constants_node.constants.elements
        current_type = 'object'
        current_constants: list[str] = []
        for elem in elements:
            if isinstance(elem, tuple) and elem[0] == 'type':
                current_type = elem[1]
                for const_name in current_constants:
                    if const_name in self.symbol_table['constants']:
                        self.errors.append(
                            f"Duplicate constant definition: '{const_name}'")
                    else:
                        self.symbol_table['constants'][const_name] = current_type
                current_constants = []
            else:
                current_constants.append(elem)
        # Add any remaining constants
        for const_name in current_constants:
            if const_name in self.symbol_table['constants']:
                self.errors.append(
                    f"Duplicate constant definition: '{const_name}'")
            else:
                self.symbol_table['constants'][const_name] = current_type

    def collect_predicates(self, predicates_node: PredicatesNode) -> None:
        for predicate in predicates_node.predicates:
            predicate_name = predicate.predicate
            if predicate_name in self.symbol_table['predicates']:
                self.errors.append(
                    f"Duplicate predicate definition: '{predicate_name}'")
                continue
            parameter_list: list[tuple[str, str]] = []
            current_type = 'object'
            for var in predicate.variables.elements:
                if isinstance(var, tuple) and var[0] == 'type':
                    current_type = var[1]
                    # Retroactively assign type to preceding untyped parameters
                    for i in range(len(parameter_list) - 1, -1, -1):
                        if parameter_list[i][1] == 'object':
                            parameter_list[i] = (parameter_list[i][0], current_type)
                        else:
                            break
                else:
                    parameter_list.append((var, current_type))
            self.symbol_table['predicates'][predicate_name] = parameter_list

    def collect_functions(self, functions_node: FunctionsNode) -> None:
        for function in functions_node.functions:
            function_name = function.function_symbol
            if function_name in self.symbol_table['functions']:
                self.errors.append(
                    f"Duplicate function definition: '{function_name}'")
                continue
            parameter_list: list[tuple[str, str]] = []
            current_type = 'object'
            for var in function.variables.elements:
                if isinstance(var, tuple) and var[0] == 'type':
                    current_type = var[1]
                    # Retroactively assign type to preceding untyped parameters
                    for i in range(len(parameter_list) - 1, -1, -1):
                        if parameter_list[i][1] == 'object':
                            parameter_list[i] = (parameter_list[i][0], current_type)
                        else:
                            break
                else:
                    parameter_list.append((var, current_type))
            self.symbol_table['functions'][function_name] = parameter_list

    def collect_action(self, action_node: ActionNode | DurativeActionNode) -> None:
        """Collect action definitions from the domain."""
        action_name = action_node.action_name
        if action_name in self.symbol_table['actions']:
            self.errors.append(f"Duplicate action definition: '{action_name}'")
            return
        # Assuming parameters is a TypedListNode
        parameters = action_node.parameters.elements
        action_parameters: dict[str, str] = {}
        current_type = 'object'
        for var in parameters:
            if isinstance(var, tuple) and var[0] == 'type':
                current_type = var[1]
            elif isinstance(var, str):
                if var in action_parameters:
                    self.errors.append(
                        f"Duplicate parameter '{var}' in action '{action_name}'")
                else:
                    action_parameters[var] = current_type
            else:
                self.errors.append(
                    f"Unexpected element in action parameters: {var}")
        # Store action definition
        self.symbol_table['actions'][action_name] = {
            'parameters': action_parameters,
            'precondition': action_node.precondition,
            'effect': action_node.effect
        }


class ProblemInstance:
    def __init__(self, problem_ast: ProblemNode) -> None:
        self.problem_ast = problem_ast
        self.symbol_table: SymbolTable = {
            'objects': {},          # object_name -> type_name
            'initial_state': [],    # List of ground predicates
            'goal': None,           # Goal description
            'requirements': set(),
        }
        self.errors: list[str] = []

    def build(self) -> tuple[SymbolTable, list[str]]:
        # Traverse the problem AST and collect definitions
        self.collect_definitions(self.problem_ast)
        # Return the symbol table and any errors
        return self.symbol_table, self.errors

    def collect_definitions(self, problem_node: ProblemNode) -> None:
        if problem_node.requirements:
            self.collect_requirements(problem_node.requirements)
        if problem_node.objects:
            self.collect_objects(problem_node.objects)
        if problem_node.init:
            self.collect_initial_state(problem_node.init)
        if problem_node.goal:
            self.collect_goal_state(problem_node.goal)
        # Handle metric-spec and length-spec if needed

    def collect_requirements(self, requirements_node: RequirementsNode) -> None:
        self.symbol_table['requirements'].update(
            requirements_node.requirements)

    def collect_objects(self, objects_node: TypedListNode) -> None:
        elements = objects_node.elements
        current_type = 'object'
        current_objects: list[str] = []
        for elem in elements:
            if isinstance(elem, tuple) and elem[0] == 'type':
                current_type = elem[1]
                for obj_name in current_objects:
                    if obj_name in self.symbol_table['objects']:
                        self.errors.append(
                            f"Duplicate object definition: '{obj_name}'")
                    else:
                        self.symbol_table['objects'][obj_name] = current_type
                current_objects = []
            else:
                current_objects.append(elem)
        # Assign any remaining objects
        for obj_name in current_objects:
            if obj_name in self.symbol_table['objects']:
                self.errors.append(
                    f"Duplicate object definition: '{obj_name}'")
            else:
                self.symbol_table['objects'][obj_name] = current_type

    def collect_initial_state(self, init_node: InitNode) -> None:
        for atom in init_node.elements:
            if isinstance(atom, AtomicFormulaNode):
                predicate_name = atom.predicate
                arguments = atom.variables.elements
                self.symbol_table['initial_state'].append(
                    (predicate_name, arguments))
            else:
                # Handle other init elements if necessary
                pass

    def collect_goal_state(self, goal_node: GoalNode) -> None:
        self.symbol_table['goal'] = goal_node.goal


class SemanticValidator:
    def __init__(self, domain_ast: DomainNode, problem_ast: ProblemNode) -> None:

        self.domain_ast = domain_ast
        self.problem_ast = problem_ast

        self.domain_instance = DomainInstance(domain_ast)
        self.problem_instance = ProblemInstance(problem_ast)

        self.domain_instance.build()
        self.problem_instance.build()

        self.domain: SymbolTable = self.domain_instance.symbol_table
        self.problem: SymbolTable = self.problem_instance.symbol_table
        self.errors: list[str] = []

    def validate(self) -> bool:
        # Perform cross-validation between domain and problem
        self.check_requirements()
        self.validate_objects()
        self.validate_predicates_in_state(
            self.problem['initial_state'], 'initial state')
        self.validate_predicates_in_goal(self.problem['goal'])
        # Additional checks as needed

        if self.errors:
            self.report_errors()
            return False
        else:
            return True

    def check_requirements(self) -> None:
        problem_requirements = self.problem['requirements']
        domain_requirements = self.domain['requirements']
        for req in problem_requirements:
            if req not in domain_requirements:
                self.errors.append(
                    f"Requirement '{req}' is used in the problem but not declared in the domain.")

    def validate_objects(self) -> None:
        domain_types = set(self.domain['types'].keys())
        domain_types.add('object')  # Include default type
        for obj_name, obj_type in self.problem['objects'].items():
            if obj_type not in domain_types:
                self.errors.append(
                    f"Type '{obj_type}' of object '{obj_name}' is not defined in the domain.")

    def validate_predicates_in_state(self, state_predicates: list[tuple[str, list[Any]]], context: str) -> None:
        domain_predicates = self.domain['predicates']
        for predicate_name, arguments in state_predicates:
            if predicate_name not in domain_predicates:
                self.errors.append(
                    f"Predicate '{predicate_name}' used in {context} is not defined in the domain.")
            else:
                expected_params = domain_predicates[predicate_name]
                if len(arguments) != len(expected_params):
                    self.errors.append(
                        f"Predicate '{predicate_name}' in {context} has incorrect number of arguments.")
                # Additional type checks can be added here

    def validate_predicates_in_goal(self, goal_node: GDNode | AtomicFormulaNode | None) -> None:
        self.validate_goal_gd(goal_node)

    def validate_goal_gd(self, gd_node: GDNode | AtomicFormulaNode | None) -> None:
        if isinstance(gd_node, AtomicFormulaNode):
            predicate = gd_node.predicate
            if predicate not in self.domain['predicates']:
                self.errors.append(
                    f"Undefined predicate '{predicate}' in goal state")
            variables = gd_node.variables.elements
            self.validate_objects_or_variables_in_atom(variables, 'goal state')
        elif isinstance(gd_node, GDNode):
            for child in gd_node.children:
                self.validate_goal_gd(child)
        else:
            # Handle other GDNode types if necessary
            pass

    def validate_objects_or_variables_in_atom(self, variables: list[Any], context: str) -> None:
        for var in variables:
            if isinstance(var, str):
                if var.startswith('?'):
                    # Variables are allowed in goal conditions
                    pass
                elif var not in self.problem['objects']:
                    self.errors.append(
                        f"Undefined object '{var}' in {context}")
                else:
                    # Object is defined; nothing to do
                    pass
            else:
                self.errors.append(f"Unexpected element '{var}' in {context}")

    def report_errors(self) -> None:
        print("Semantic Analysis Errors:")
        for error in self.errors:
            print(f"- {error}")
