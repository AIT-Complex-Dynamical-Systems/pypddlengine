from __future__ import annotations

from pypddlengine.engine.parser.pddl_lexer import Lexer
from pypddlengine.engine.parser.pddl_tokens import TOKEN_TYPES


class TestLexer:
    def test_parentheses(self) -> None:
        tokens = Lexer("()").generate_tokens()
        assert tokens[0].type == TOKEN_TYPES["LPAREN"]
        assert tokens[1].type == TOKEN_TYPES["RPAREN"]

    def test_keywords(self) -> None:
        tokens = Lexer("(define (domain test))").generate_tokens()
        types = [t.type for t in tokens]
        assert TOKEN_TYPES["DEFINE"] in types
        assert TOKEN_TYPES["DOMAIN"] in types

    def test_name_token(self) -> None:
        tokens = Lexer("my-predicate").generate_tokens()
        assert tokens[0].type == TOKEN_TYPES["NAME"]
        assert tokens[0].value == "my-predicate"

    def test_variable_token(self) -> None:
        tokens = Lexer("?x").generate_tokens()
        assert tokens[0].type == TOKEN_TYPES["VARIABLE"]
        assert tokens[0].value == "?x"

    def test_colon_keyword(self) -> None:
        tokens = Lexer(":predicates").generate_tokens()
        assert tokens[0].type == TOKEN_TYPES["PREDICATES"]

    def test_comment_skipped(self) -> None:
        tokens = Lexer("; this is a comment\n(define)").generate_tokens()
        types = [t.type for t in tokens]
        assert TOKEN_TYPES["DEFINE"] in types
        # Comments should not produce tokens
        assert all(t.type != TOKEN_TYPES["NAME"] or t.value != "this" for t in tokens)

    def test_whitespace_handling(self) -> None:
        tokens = Lexer("  (  define  )  ").generate_tokens()
        types = [t.type for t in tokens]
        assert types == [TOKEN_TYPES["LPAREN"], TOKEN_TYPES["DEFINE"], TOKEN_TYPES["RPAREN"]]

    def test_hyphen_token(self) -> None:
        tokens = Lexer("- block").generate_tokens()
        assert tokens[0].type == TOKEN_TYPES["HYPHEN"]

    def test_action_keyword(self) -> None:
        tokens = Lexer(":action").generate_tokens()
        assert tokens[0].type == TOKEN_TYPES["ACTION"]

    def test_logical_keywords(self) -> None:
        for kw, expected in [("and", "AND"), ("or", "OR"), ("not", "NOT")]:
            tokens = Lexer(kw).generate_tokens()
            assert tokens[0].type == TOKEN_TYPES[expected]

    def test_empty_input(self) -> None:
        tokens = Lexer("").generate_tokens()
        assert tokens == []

    def test_multiline_with_comments(self) -> None:
        text = """; comment line
(define
  ; another comment
  (domain test)
)"""
        tokens = Lexer(text).generate_tokens()
        types = [t.type for t in tokens]
        assert TOKEN_TYPES["DEFINE"] in types
        assert TOKEN_TYPES["DOMAIN"] in types

    def test_underscore_in_name(self) -> None:
        tokens = Lexer("my_predicate").generate_tokens()
        assert tokens[0].type == TOKEN_TYPES["NAME"]
        assert tokens[0].value == "my_predicate"
