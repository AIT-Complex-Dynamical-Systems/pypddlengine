from __future__ import annotations


# TODO: Convert TOKEN_TYPES dict to a proper Enum class in a future refactor.
class Token:
    def __init__(self, type: str, value: str | None = None) -> None:
        self.type = type
        self.value = value

    def __repr__(self) -> str:
        return f'{self.type}:{self.value}' if self.value else f'{self.type}'


# Token types
TOKEN_TYPES = {
    'LPAREN': 'LPAREN',
    'RPAREN': 'RPAREN',
    'DEFINE': 'DEFINE',
    'DOMAIN': 'DOMAIN',
    'PROBLEM': 'PROBLEM',
    'REQUIREMENTS': 'REQUIREMENTS',
    'TYPES': 'TYPES',
    'CONSTANTS': 'CONSTANTS',
    'PREDICATES': 'PREDICATES',
    'FUNCTIONS': 'FUNCTIONS',
    'ACTION': 'ACTION',
    'PARAMETERS': 'PARAMETERS',
    'PRECONDITION': 'PRECONDITION',
    'EFFECT': 'EFFECT',
    'DURATIVE_ACTION': 'DURATIVE_ACTION',
    'NAME': 'NAME',
    'VARIABLE': 'VARIABLE',
    'TYPED_LIST': 'TYPED_LIST',
    'PRIMITIVE_TYPE': 'PRIMITIVE_TYPE',
    'EITHER': 'EITHER',
    'FUNCTION_TYPE': 'FUNCTION_TYPE',
    'NUMBER': 'NUMBER',
    'AND': 'AND',
    'OR': 'OR',
    'NOT': 'NOT',
    'IMPLY': 'IMPLY',
    'EXISTS': 'EXISTS',
    'FORALL': 'FORALL',
    'ASSIGN': 'ASSIGN',
    'SCALE_UP': 'SCALE_UP',
    'SCALE_DOWN': 'SCALE_DOWN',
    'INCREASE': 'INCREASE',
    'DECREASE': 'DECREASE',
    'START': 'START',
    'END': 'END',
    'ALL': 'ALL',
    'LEQ': 'LEQ',
    'GEQ': 'GEQ',
    'EQ': 'EQ',
    'LT': 'LT',
    'GT': 'GT',
    'MINIMIZE': 'MINIMIZE',
    'MAXIMIZE': 'MAXIMIZE',
    'TOTAL_TIME': 'TOTAL_TIME',
    'INIT': 'INIT',
    'GOAL': 'GOAL',
    'METRIC': 'METRIC',
    'LENGTH': 'LENGTH',
    'OBJECTS': 'OBJECTS',
    'HYPHEN': 'HYPHEN',
    'DURATION': 'DURATION',
    'CONDITION': 'CONDITION',
    'AT': 'AT',
    'OVER': 'OVER',
    'NUMBER_LITERAL': 'NUMBER_LITERAL',
    'WHEN': 'WHEN'
}
