from __future__ import annotations

from .pddl_tokens import Token, TOKEN_TYPES
from .pddl_ast import TypedListNode, AtomicFormulaNode, GDNode


class BaseParser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.token_index = -1
        self.current_token: Token | None = None
        self.advance()

    def advance(self) -> None:
        self.token_index += 1
        self.current_token = self.tokens[self.token_index] if self.token_index < len(
            self.tokens) else None

    def consume(self, token_type: str) -> None:
        if self.current_token.type == token_type:
            self.advance()
        else:
            raise Exception(
                f"Expected token '{token_type}' but got '{self.current_token.type}'")

    def parse_typed_list(self, type_token: str) -> TypedListNode:
        elements: list[object] = []
        while self.current_token.type != TOKEN_TYPES['RPAREN']:
            if self.current_token.type in [TOKEN_TYPES['NAME'], TOKEN_TYPES['VARIABLE']]:
                elements.append(self.current_token.value)
                self.advance()
            elif self.current_token.type == TOKEN_TYPES['LPAREN']:
                self.advance()
                elements.append(self.parse_typed_list(type_token))
                self.consume(TOKEN_TYPES['RPAREN'])
            elif self.current_token.type == TOKEN_TYPES['HYPHEN']:
                self.advance()
                type_name = self.current_token.value
                self.advance()
                elements.append(('type', type_name))
            elif self.current_token.type == TOKEN_TYPES['EITHER']:
                self.advance()
                either_elements: list[str] = []
                while self.current_token.type != TOKEN_TYPES['RPAREN']:
                    either_elements.append(self.current_token.value)
                    self.advance()
                elements.append(('either', either_elements))
            else:
                raise Exception(
                    f"Unexpected token '{self.current_token.type}' in typed list")
        return TypedListNode(elements)

    def parse_atomic_formula(self) -> AtomicFormulaNode:
        self.advance()
        predicate = self.current_token.value
        self.advance()
        variables = self.parse_typed_list(TOKEN_TYPES['VARIABLE'])
        self.consume(TOKEN_TYPES['RPAREN'])
        return AtomicFormulaNode(predicate, variables)

    def parse_gd(self) -> GDNode | AtomicFormulaNode:
        if self.current_token.type == TOKEN_TYPES['LPAREN']:
            self.advance()
            if self.current_token.type == TOKEN_TYPES['RPAREN']:
                # Empty parentheses () = trivially true precondition
                self.advance()
                return GDNode('AND', [])
            if self.current_token.type in [TOKEN_TYPES['AND'], TOKEN_TYPES['OR']]:
                gd_type = self.current_token.type
                self.advance()
                children: list[GDNode | AtomicFormulaNode] = []
                while self.current_token.type != TOKEN_TYPES['RPAREN']:
                    children.append(self.parse_gd())
                self.consume(TOKEN_TYPES['RPAREN'])
                return GDNode(gd_type, children)
            elif self.current_token.type == TOKEN_TYPES['NOT']:
                gd_type = self.current_token.type
                self.advance()
                child = self.parse_gd()
                self.consume(TOKEN_TYPES['RPAREN'])
                return GDNode(gd_type, [child])
            elif self.current_token.type == TOKEN_TYPES['IMPLY']:
                gd_type = self.current_token.type
                self.advance()
                left = self.parse_gd()
                right = self.parse_gd()
                self.consume(TOKEN_TYPES['RPAREN'])
                return GDNode(gd_type, [left, right])
            elif self.current_token.type in [TOKEN_TYPES['EXISTS'], TOKEN_TYPES['FORALL']]:
                gd_type = self.current_token.type
                self.advance()
                self.consume(TOKEN_TYPES['LPAREN'])
                typed_list = self.parse_typed_list(TOKEN_TYPES['VARIABLE'])
                self.consume(TOKEN_TYPES['RPAREN'])
                body = self.parse_gd()
                self.consume(TOKEN_TYPES['RPAREN'])
                return GDNode(gd_type, [typed_list, body])
            elif self.current_token.type == TOKEN_TYPES['EQ']:
                self.advance()
                left_term = self.current_token.value
                self.advance()
                right_term = self.current_token.value
                self.advance()
                self.consume(TOKEN_TYPES['RPAREN'])
                return GDNode('EQ', [left_term, right_term])
            else:
                # Any other token with a value is treated as a predicate name
                # (handles keywords like 'at' used as predicate names)
                if self.current_token.value is not None:
                    predicate = self.current_token.value
                    self.advance()
                    variables = self.parse_typed_list(TOKEN_TYPES['VARIABLE'])
                    self.consume(TOKEN_TYPES['RPAREN'])
                    return AtomicFormulaNode(predicate, variables)
                raise Exception(
                    f"Unexpected token '{self.current_token.type}' in goal description")
        else:
            raise Exception("Expected '(' in goal description")
