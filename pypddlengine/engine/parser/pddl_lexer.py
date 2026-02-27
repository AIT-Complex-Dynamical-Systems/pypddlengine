from __future__ import annotations

from .pddl_tokens import Token, TOKEN_TYPES


class Lexer:
    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0
        self.current_char: str | None = self.text[self.pos] if self.text else None

    def advance(self) -> None:
        """Advance the position in the input text and update the current character."""
        self.pos += 1
        self.current_char = self.text[self.pos] if self.pos < len(
            self.text) else None

    def skip_comment(self) -> None:
        """Skip everything from ';' to the end of the line."""
        while self.current_char is not None and self.current_char != '\n':
            self.advance()
        self.advance()  # Skip the newline character as well

    def generate_tokens(self) -> list[Token]:
        """Tokenize the input text, handling comments as well."""
        tokens: list[Token] = []

        while self.current_char is not None:
            if self.current_char.isspace():
                self.advance()  # Skip any whitespace
            elif self.current_char == '(':
                tokens.append(Token(TOKEN_TYPES['LPAREN']))
                self.advance()
            elif self.current_char == ')':
                tokens.append(Token(TOKEN_TYPES['RPAREN']))
                self.advance()
            elif self.current_char == ':':
                tokens.append(self.generate_colon_keyword())
            elif self.current_char == '-':
                tokens.append(Token(TOKEN_TYPES['HYPHEN'], '-'))
                self.advance()
            elif self.current_char.isdigit():
                tokens.append(self.generate_number())
            elif self.current_char == '<':
                self.advance()
                if self.current_char == '=':
                    self.advance()
                    tokens.append(Token(TOKEN_TYPES['LEQ'], '<='))
                else:
                    tokens.append(Token(TOKEN_TYPES['LT'], '<'))
            elif self.current_char == '>':
                self.advance()
                if self.current_char == '=':
                    self.advance()
                    tokens.append(Token(TOKEN_TYPES['GEQ'], '>='))
                else:
                    tokens.append(Token(TOKEN_TYPES['GT'], '>'))
            elif self.current_char == '=':
                tokens.append(Token(TOKEN_TYPES['EQ'], '='))
                self.advance()
            elif self.current_char.isalpha() or self.current_char == '?':
                tokens.append(self.generate_name_or_keyword())
            elif self.current_char == ';':
                self.skip_comment()  # Skip the comment entirely
            else:
                raise Exception(f"Illegal character '{self.current_char}'")

        return tokens

    def generate_number(self) -> Token:
        """Generate a numeric literal token."""
        num_str = ''
        while self.current_char is not None and (self.current_char.isdigit() or self.current_char == '.'):
            num_str += self.current_char
            self.advance()
        return Token(TOKEN_TYPES['NUMBER_LITERAL'], num_str)

    def generate_colon_keyword(self) -> Token:
        """Generate keywords starting with a colon (:) in the input text."""
        keyword_str = ':'
        self.advance()
        while self.current_char is not None and (self.current_char.isalpha() or self.current_char in ['-', '_'] or self.current_char.isdigit()):
            keyword_str += self.current_char
            self.advance()

        token_type = self.match_keyword(keyword_str.lower())
        return Token(token_type, keyword_str.lower())

    def generate_name_or_keyword(self) -> Token:
        """Generate name or keyword tokens from the input text."""
        name_str = ''
        while self.current_char is not None and (self.current_char.isalnum() or self.current_char in ['-', '_', '?']):
            name_str += self.current_char
            self.advance()

        token_type = self.match_keyword(name_str.lower())
        if token_type == TOKEN_TYPES['NAME'] and name_str[0] == '?':
            token_type = TOKEN_TYPES['VARIABLE']
        # PDDL is case-insensitive — normalize all names and variables to lowercase
        return Token(token_type, name_str.lower())

    def match_keyword(self, name: str) -> str:
        """Match recognized keywords or return a NAME or VARIABLE token type."""
        keywords = {
            'define': TOKEN_TYPES['DEFINE'],
            'domain': TOKEN_TYPES['DOMAIN'],
            'problem': TOKEN_TYPES['PROBLEM'],
            ':domain': TOKEN_TYPES['DOMAIN'],
            ':requirements': TOKEN_TYPES['REQUIREMENTS'],
            ':types': TOKEN_TYPES['TYPES'],
            ':constants': TOKEN_TYPES['CONSTANTS'],
            ':predicates': TOKEN_TYPES['PREDICATES'],
            ':functions': TOKEN_TYPES['FUNCTIONS'],
            ':action': TOKEN_TYPES['ACTION'],
            ':parameters': TOKEN_TYPES['PARAMETERS'],
            ':precondition': TOKEN_TYPES['PRECONDITION'],
            ':effect': TOKEN_TYPES['EFFECT'],
            ':durative-action': TOKEN_TYPES['DURATIVE_ACTION'],
            ':duration': TOKEN_TYPES['DURATION'],
            ':condition': TOKEN_TYPES['CONDITION'],
            'either': TOKEN_TYPES['EITHER'],
            'number': TOKEN_TYPES['NUMBER'],
            'and': TOKEN_TYPES['AND'],
            'or': TOKEN_TYPES['OR'],
            'not': TOKEN_TYPES['NOT'],
            'imply': TOKEN_TYPES['IMPLY'],
            'exists': TOKEN_TYPES['EXISTS'],
            'forall': TOKEN_TYPES['FORALL'],
            'when': TOKEN_TYPES['WHEN'],
            'assign': TOKEN_TYPES['ASSIGN'],
            'scale-up': TOKEN_TYPES['SCALE_UP'],
            'scale-down': TOKEN_TYPES['SCALE_DOWN'],
            'increase': TOKEN_TYPES['INCREASE'],
            'decrease': TOKEN_TYPES['DECREASE'],
            'at': TOKEN_TYPES['AT'],
            'over': TOKEN_TYPES['OVER'],
            'start': TOKEN_TYPES['START'],
            'end': TOKEN_TYPES['END'],
            'all': TOKEN_TYPES['ALL'],
            'minimize': TOKEN_TYPES['MINIMIZE'],
            'maximize': TOKEN_TYPES['MAXIMIZE'],
            'total-time': TOKEN_TYPES['TOTAL_TIME'],
            ':init': TOKEN_TYPES['INIT'],
            ':goal': TOKEN_TYPES['GOAL'],
            ':metric': TOKEN_TYPES['METRIC'],
            ':length': TOKEN_TYPES['LENGTH'],
            ':objects': TOKEN_TYPES['OBJECTS'],
        }
        return keywords.get(name, TOKEN_TYPES['NAME'])
