from __future__ import annotations

from typing import Any

from .pddl_tokens import Token, TOKEN_TYPES
from .pddl_ast import (
    ProblemNode, InitNode, GoalNode, MetricNode, LengthNode,
    RequirementsNode, AtomicFormulaNode, EffectNode, TypedListNode, GDNode
)
from .pddl_base_parser import BaseParser


class ProblemParser(BaseParser):
    def __init__(self, tokens: list[Token]) -> None:
        super().__init__(tokens)

    def parse(self) -> ProblemNode:
        if self.current_token.type == TOKEN_TYPES['LPAREN']:
            self.advance()
            if self.current_token.type == TOKEN_TYPES['DEFINE']:
                return self.parse_define()
            else:
                raise Exception("Expected 'define'")
        else:
            raise Exception("Expected '('")

    def parse_define(self) -> ProblemNode:
        self.advance()  # skip 'define'
        if self.current_token.type == TOKEN_TYPES['LPAREN']:
            self.advance()
            if self.current_token.type == TOKEN_TYPES['PROBLEM']:
                return self.parse_problem()
            else:
                raise Exception("Expected 'problem'")
        else:
            raise Exception("Expected '('")

    def parse_problem(self) -> ProblemNode:
        self.advance()  # skip 'problem'
        name_token = self.current_token
        self.advance()
        self.consume(TOKEN_TYPES['RPAREN'])
        domain_name: str | None = None
        requirements: RequirementsNode | None = None
        objects: TypedListNode | None = None
        init: InitNode | None = None
        goal: GoalNode | None = None
        metric: MetricNode | None = None
        length: LengthNode | None = None

        while self.current_token is not None and self.current_token.type == TOKEN_TYPES['LPAREN']:
            self.advance()
            if self.current_token.type == TOKEN_TYPES['DOMAIN']:
                self.advance()
                domain_name = self.current_token.value
                self.advance()
            elif self.current_token.type == TOKEN_TYPES['REQUIREMENTS']:
                requirements = self.parse_requirements()
            elif self.current_token.type == TOKEN_TYPES['OBJECTS']:
                objects = self.parse_objects()
            elif self.current_token.type == TOKEN_TYPES['INIT']:
                init = self.parse_init()
            elif self.current_token.type == TOKEN_TYPES['GOAL']:
                goal = self.parse_goal()
            elif self.current_token.type == TOKEN_TYPES['METRIC']:
                metric = self.parse_metric()
            elif self.current_token.type == TOKEN_TYPES['LENGTH']:
                length = self.parse_length()
            else:
                raise Exception(
                    f"Unexpected token '{self.current_token.type}'")

            self.consume(TOKEN_TYPES['RPAREN'])

        return ProblemNode(name_token.value, domain_name, requirements, objects, init, goal, metric, length)

    def parse_requirements(self) -> RequirementsNode:
        self.advance()
        requirements: list[str] = []
        while self.current_token.type != TOKEN_TYPES['RPAREN']:
            requirements.append(self.current_token.value)
            self.advance()
        return RequirementsNode(requirements)

    def parse_objects(self) -> TypedListNode:
        self.advance()
        return self.parse_typed_list(TOKEN_TYPES['NAME'])

    def parse_init(self) -> InitNode:
        self.advance()
        init_elements: list[AtomicFormulaNode | EffectNode] = []
        while self.current_token.type != TOKEN_TYPES['RPAREN']:
            # Peek ahead: if this is (= ...) it's a numeric init
            if self.current_token.type == TOKEN_TYPES['LPAREN']:
                self.advance()  # consume LPAREN
                if self.current_token.type == TOKEN_TYPES['EQ']:
                    self.advance()  # consume =
                    func_node = self.parse_atomic_formula()
                    # Parse the numeric value
                    if self.current_token.type == TOKEN_TYPES['NUMBER_LITERAL']:
                        value_str = self.current_token.value
                        self.advance()
                        value_node = AtomicFormulaNode(value_str, TypedListNode([]))
                    elif self.current_token.type == TOKEN_TYPES['LPAREN']:
                        value_node = self.parse_atomic_formula()
                    else:
                        raise Exception(
                            f"Unexpected token '{self.current_token.type}' in init numeric assignment")
                    self.consume(TOKEN_TYPES['RPAREN'])
                    init_elements.append(EffectNode('ASSIGN', [func_node, value_node]))
                else:
                    # Regular atomic formula: predicate is current token
                    predicate = self.current_token.value
                    self.advance()
                    variables = self.parse_typed_list(TOKEN_TYPES['VARIABLE'])
                    self.consume(TOKEN_TYPES['RPAREN'])
                    init_elements.append(AtomicFormulaNode(predicate, variables))
            else:
                raise Exception(
                    f"Expected '(' in init, got '{self.current_token.type}'")
        return InitNode(init_elements)

    def parse_goal(self) -> GoalNode:
        self.advance()
        goal = self.parse_gd()
        return GoalNode(goal)

    def parse_metric(self) -> MetricNode:
        self.advance()
        optimization = self.current_token.value
        self.advance()
        ground_f_exp = self.parse_ground_f_exp()
        return MetricNode(optimization, ground_f_exp)

    def parse_length(self) -> LengthNode:
        self.advance()
        length: list[str] = []
        while self.current_token.type != TOKEN_TYPES['RPAREN']:
            length.append(self.current_token.value)
            self.advance()
        return LengthNode(length)

    def parse_ground_f_exp(self) -> AtomicFormulaNode | str:
        """Parse a ground function expression for metric.
        Returns an AtomicFormulaNode for function references like (total-cost),
        or a string for special keywords like total-time.
        """
        if self.current_token.type == TOKEN_TYPES['LPAREN']:
            return self.parse_atomic_formula()
        elif self.current_token.type == TOKEN_TYPES['TOTAL_TIME']:
            value = self.current_token.value
            self.advance()
            return value
        elif self.current_token.type == TOKEN_TYPES['NAME']:
            value = self.current_token.value
            self.advance()
            return value
        else:
            raise Exception(
                f"Unexpected token '{self.current_token.type}' in ground function expression")
