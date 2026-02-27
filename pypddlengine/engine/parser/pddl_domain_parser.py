from __future__ import annotations

from .pddl_tokens import Token, TOKEN_TYPES
from .pddl_ast import (
    DomainNode, RequirementsNode, TypesNode, ConstantsNode, PredicatesNode,
    FunctionsNode, ActionNode, DurativeActionNode,
    AtomicFormulaNode, AtomicFunctionNode, GDNode, EffectNode,
    DurationConstraintNode, TypedListNode, Node
)
from .pddl_base_parser import BaseParser


class DomainParser(BaseParser):
    def __init__(self, tokens: list[Token]) -> None:
        super().__init__(tokens)

    def parse(self) -> DomainNode:
        if self.current_token.type == TOKEN_TYPES['LPAREN']:
            self.advance()
            if self.current_token.type == TOKEN_TYPES['DEFINE']:
                return self.parse_define()
            else:
                raise Exception("Expected 'define'")
        else:
            raise Exception("Expected '('")

    def parse_define(self) -> DomainNode:
        self.advance()  # skip 'define'
        if self.current_token.type == TOKEN_TYPES['LPAREN']:
            self.advance()
            if self.current_token.type == TOKEN_TYPES['DOMAIN']:
                self.advance()
                name_token = self.current_token
                self.advance()
                self.consume(TOKEN_TYPES['RPAREN'])
                domain_node = DomainNode(name_token.value)

                while self.current_token is not None and self.current_token.type == TOKEN_TYPES['LPAREN']:
                    self.advance()
                    if self.current_token.type == TOKEN_TYPES['REQUIREMENTS']:
                        domain_node.add_child(self.parse_requirements())
                    elif self.current_token.type == TOKEN_TYPES['TYPES']:
                        domain_node.add_child(self.parse_types())
                    elif self.current_token.type == TOKEN_TYPES['CONSTANTS']:
                        domain_node.add_child(self.parse_constants())
                    elif self.current_token.type == TOKEN_TYPES['PREDICATES']:
                        domain_node.add_child(self.parse_predicates())
                    elif self.current_token.type == TOKEN_TYPES['FUNCTIONS']:
                        domain_node.add_child(self.parse_functions())
                    elif self.current_token.type in [TOKEN_TYPES['ACTION'], TOKEN_TYPES['DURATIVE_ACTION']]:
                        domain_node.add_child(self.parse_structure())
                    else:
                        raise Exception(
                            f"Unexpected token '{self.current_token.type}'")

                    self.consume(TOKEN_TYPES['RPAREN'])

                # Consume the final RPAREN of (define ...)
                if self.current_token is not None and self.current_token.type == TOKEN_TYPES['RPAREN']:
                    self.consume(TOKEN_TYPES['RPAREN'])

                return domain_node
            else:
                raise Exception("Expected 'domain'")
        else:
            raise Exception("Expected '('")

    def parse_requirements(self) -> RequirementsNode:
        self.advance()
        requirements: list[str] = []
        while self.current_token.type != TOKEN_TYPES['RPAREN']:
            requirements.append(self.current_token.value)
            self.advance()
        return RequirementsNode(requirements)

    def parse_types(self) -> TypesNode:
        self.advance()
        types = self.parse_typed_list(TOKEN_TYPES['NAME'])
        return TypesNode(types)

    def parse_constants(self) -> ConstantsNode:
        self.advance()
        constants = self.parse_typed_list(TOKEN_TYPES['NAME'])
        return ConstantsNode(constants)

    def parse_predicates(self) -> PredicatesNode:
        self.advance()
        predicates: list[AtomicFormulaNode] = []
        while self.current_token.type != TOKEN_TYPES['RPAREN']:
            predicates.append(self.parse_atomic_formula())
        return PredicatesNode(predicates)

    def parse_functions(self) -> FunctionsNode:
        self.advance()
        functions = self.parse_function_typed_list()
        return FunctionsNode(functions)

    def parse_structure(self) -> ActionNode | DurativeActionNode:
        if self.current_token.type == TOKEN_TYPES['ACTION']:
            return self.parse_action()
        elif self.current_token.type == TOKEN_TYPES['DURATIVE_ACTION']:
            return self.parse_durative_action()
        else:
            raise Exception(f"Unexpected token '{self.current_token.type}'")

    def parse_action(self) -> ActionNode:
        self.advance()
        action_name = self.current_token.value
        self.advance()

        # Parameters are optional - if not present, use empty list
        parameters = TypedListNode([])
        if self.current_token.type == TOKEN_TYPES['PARAMETERS']:
            self.consume(TOKEN_TYPES['PARAMETERS'])
            self.consume(TOKEN_TYPES['LPAREN'])
            parameters = self.parse_typed_list(TOKEN_TYPES['VARIABLE'])
            self.consume(TOKEN_TYPES['RPAREN'])

        precondition: GDNode | AtomicFormulaNode | None = None
        effect: EffectNode | AtomicFormulaNode | None = None
        if self.current_token.type == TOKEN_TYPES['PRECONDITION']:
            self.advance()
            precondition = self.parse_gd()
        if self.current_token.type == TOKEN_TYPES['EFFECT']:
            self.advance()
            effect = self.parse_effect()
        return ActionNode(action_name, parameters, precondition, effect)

    def parse_durative_action(self) -> DurativeActionNode:
        self.advance()
        action_name = self.current_token.value
        self.advance()
        self.consume(TOKEN_TYPES['PARAMETERS'])
        self.consume(TOKEN_TYPES['LPAREN'])
        parameters = self.parse_typed_list(TOKEN_TYPES['VARIABLE'])
        self.consume(TOKEN_TYPES['RPAREN'])
        duration: DurationConstraintNode | None = None
        condition: GDNode | None = None
        effect: EffectNode | None = None
        if self.current_token.type == TOKEN_TYPES['DURATION']:
            self.advance()
            duration = self.parse_duration_constraint()
        if self.current_token.type == TOKEN_TYPES['CONDITION']:
            self.advance()
            condition = self.parse_da_gd()
        if self.current_token.type == TOKEN_TYPES['EFFECT']:
            self.advance()
            effect = self.parse_da_effect()
        return DurativeActionNode(action_name, parameters, duration, condition, effect)

    def parse_function_typed_list(self) -> list[AtomicFunctionNode]:
        elements: list[AtomicFunctionNode] = []
        while self.current_token.type != TOKEN_TYPES['RPAREN']:
            if self.current_token.type == TOKEN_TYPES['LPAREN']:
                self.advance()
                elements.append(self.parse_atomic_function())
                self.consume(TOKEN_TYPES['RPAREN'])
                # Skip optional return type: - number
                if self.current_token.type == TOKEN_TYPES['HYPHEN']:
                    self.advance()  # skip '-'
                    self.advance()  # skip type name (e.g. 'number')
            else:
                raise Exception(
                    f"Unexpected token '{self.current_token.type}'")
        return elements

    def parse_atomic_function(self) -> AtomicFunctionNode:
        function_symbol = self.current_token.value
        self.advance()
        variables = self.parse_typed_list(TOKEN_TYPES['VARIABLE'])
        return AtomicFunctionNode(function_symbol, variables)

    def parse_effect(self) -> EffectNode | AtomicFormulaNode:
        if self.current_token.type == TOKEN_TYPES['LPAREN']:
            self.advance()
            if self.current_token.type == TOKEN_TYPES['AND']:
                effect_type = self.current_token.type
                self.advance()
                children: list[EffectNode | AtomicFormulaNode] = []
                while self.current_token.type != TOKEN_TYPES['RPAREN']:
                    children.append(self.parse_effect())
                self.consume(TOKEN_TYPES['RPAREN'])
                return EffectNode(effect_type, children)
            elif self.current_token.type == TOKEN_TYPES['NOT']:
                effect_type = self.current_token.type
                self.advance()
                child = self.parse_effect()
                self.consume(TOKEN_TYPES['RPAREN'])
                return EffectNode(effect_type, [child])
            elif self.current_token.type in [TOKEN_TYPES['ASSIGN'], TOKEN_TYPES['SCALE_UP'], TOKEN_TYPES['SCALE_DOWN'], TOKEN_TYPES['INCREASE'], TOKEN_TYPES['DECREASE']]:
                effect_type = self.current_token.type
                self.advance()
                children = []
                while self.current_token.type != TOKEN_TYPES['RPAREN']:
                    children.append(self.parse_effect())
                self.consume(TOKEN_TYPES['RPAREN'])
                return EffectNode(effect_type, children)
            elif self.current_token.type == TOKEN_TYPES['WHEN']:
                self.advance()
                condition = self.parse_gd()
                effect = self.parse_effect()
                self.consume(TOKEN_TYPES['RPAREN'])
                return EffectNode('WHEN', [condition, effect])
            elif self.current_token.type == TOKEN_TYPES['FORALL']:
                self.advance()
                self.consume(TOKEN_TYPES['LPAREN'])
                typed_list = self.parse_typed_list(TOKEN_TYPES['VARIABLE'])
                self.consume(TOKEN_TYPES['RPAREN'])
                effect = self.parse_effect()
                self.consume(TOKEN_TYPES['RPAREN'])
                return EffectNode('FORALL', [typed_list, effect])
            else:
                # Any other token with a value is treated as a predicate name
                if self.current_token.value is not None:
                    predicate = self.current_token.value
                    self.advance()
                    variables = self.parse_typed_list(TOKEN_TYPES['VARIABLE'])
                    self.consume(TOKEN_TYPES['RPAREN'])
                    return AtomicFormulaNode(predicate, variables)
                raise Exception(
                    f"Unexpected token '{self.current_token.type}' in effect")
        elif self.current_token.type == TOKEN_TYPES['NUMBER_LITERAL']:
            value = self.current_token.value
            self.advance()
            return AtomicFormulaNode(value, TypedListNode([]))
        else:
            raise Exception("Expected '(' in effect")

    def parse_duration_constraint(self) -> DurationConstraintNode:
        constraints: list[object] = []
        if self.current_token.type == TOKEN_TYPES['LPAREN']:
            self.advance()
            while self.current_token.type != TOKEN_TYPES['RPAREN']:
                constraints.append(self.parse_duration_constraint())
            self.consume(TOKEN_TYPES['RPAREN'])
        else:
            constraints.append(self.current_token.value)
            self.advance()
        return DurationConstraintNode(constraints)

    def parse_da_gd(self) -> GDNode:
        if self.current_token.type == TOKEN_TYPES['LPAREN']:
            self.advance()
            if self.current_token.type in [TOKEN_TYPES['AND']]:
                gd_type = self.current_token.type
                self.advance()
                children: list[GDNode] = []
                while self.current_token.type != TOKEN_TYPES['RPAREN']:
                    children.append(self.parse_da_gd())
                self.consume(TOKEN_TYPES['RPAREN'])
                return GDNode(gd_type, children)
            elif self.current_token.type in [TOKEN_TYPES['AT'], TOKEN_TYPES['OVER']]:
                gd_type = self.current_token.type
                self.advance()
                time_specifier = self.current_token.value
                self.advance()
                gd = self.parse_gd()
                self.consume(TOKEN_TYPES['RPAREN'])
                return GDNode(gd_type, [time_specifier, gd])
            else:
                raise Exception(
                    f"Unexpected token '{self.current_token.type}' in durative action goal description")
        else:
            raise Exception("Expected '(' in durative action goal description")

    def parse_da_effect(self) -> EffectNode:
        if self.current_token.type == TOKEN_TYPES['LPAREN']:
            self.advance()
            if self.current_token.type in [TOKEN_TYPES['AND']]:
                effect_type = self.current_token.type
                self.advance()
                children: list[EffectNode] = []
                while self.current_token.type != TOKEN_TYPES['RPAREN']:
                    children.append(self.parse_da_effect())
                self.consume(TOKEN_TYPES['RPAREN'])
                return EffectNode(effect_type, children)
            elif self.current_token.type in [TOKEN_TYPES['AT'], TOKEN_TYPES['ASSIGN'], TOKEN_TYPES['SCALE_UP'], TOKEN_TYPES['SCALE_DOWN'], TOKEN_TYPES['INCREASE'], TOKEN_TYPES['DECREASE']]:
                effect_type = self.current_token.type
                self.advance()
                time_specifier = self.current_token.value
                self.advance()
                effect = self.parse_effect()
                self.consume(TOKEN_TYPES['RPAREN'])
                return EffectNode(effect_type, [time_specifier, effect])
            else:
                raise Exception(
                    f"Unexpected token '{self.current_token.type}' in durative action effect")
        else:
            raise Exception("Expected '(' in durative action effect")
