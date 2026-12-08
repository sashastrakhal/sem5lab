from __future__ import annotations

from dataclasses import dataclass

from .ast import SourcePos, SourceSpan

KEYWORDS = {
    "skip": "SKIP",
    "if": "IF",
    "then": "THEN",
    "else": "ELSE",
    "while": "WHILE",
    "do": "DO",
    "begin": "BEGIN",
    "end": "END",
    "and": "AND",
    "or": "OR",
    "not": "NOT",
    "true": "TRUE",
    "false": "FALSE",
}

MULTI_CHAR_OPS = {
    ":=": "ASSIGN",
    "<=": "LE",
    ">=": "GE",
    "!=": "NE",
    "<>": "NE",
}

SINGLE_CHAR_TOKENS = {
    ";": "SEMI",
    "(": "LPAREN",
    ")": "RPAREN",
    "+": "PLUS",
    "-": "MINUS",
    "*": "STAR",
    "/": "SLASH",
    "%": "MOD",
    "=": "EQ",
    "<": "LT",
    ">": "GT",
}


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    span: SourceSpan


class LexError(Exception):
    def __init__(self, message: str, span: SourceSpan) -> None:
        super().__init__(f"{span.start.line}:{span.start.column}: {message}")
        self.message = message
        self.span = span


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    line = 1
    col = 1
    n = len(source)

    def pos() -> SourcePos:
        return SourcePos(line=line, column=col, offset=i)

    def advance(count: int = 1) -> None:
        nonlocal i, line, col
        for _ in range(count):
            if i < n:
                if source[i] == "\n":
                    line += 1
                    col = 1
                else:
                    col += 1
                i += 1

    while i < n:
        ch = source[i]

        # Whitespace
        if ch.isspace():
            advance()
            continue

        # Line comment //
        if source.startswith("//", i):
            while i < n and source[i] != "\n":
                advance()
            continue

        # Block comment (* ... *)
        if source.startswith("(*", i):
            start = pos()
            advance(2)
            while i < n and not source.startswith("*)", i):
                advance()
            if i >= n:
                raise LexError("Unterminated block comment", SourceSpan(start, pos()))
            advance(2)
            continue

        start = pos()

        # Two-character operators
        two = source[i : i + 2]
        if two in MULTI_CHAR_OPS:
            advance(2)
            tokens.append(Token(MULTI_CHAR_OPS[two], two, SourceSpan(start, pos())))
            continue

        # Single-character tokens
        if ch in SINGLE_CHAR_TOKENS:
            advance(1)
            tokens.append(Token(SINGLE_CHAR_TOKENS[ch], ch, SourceSpan(start, pos())))
            continue

        # Numbers
        if ch.isdigit():
            num_start = i
            while i < n and source[i].isdigit():
                advance()
            val = source[num_start:i]
            tokens.append(Token("NUMBER", val, SourceSpan(start, pos())))
            continue

        # Identifiers and keywords
        if ch.isalpha() or ch == "_":
            id_start = i
            while i < n and (source[i].isalnum() or source[i] == "_"):
                advance()
            val = source[id_start:i]
            kind = KEYWORDS.get(val, "IDENT")
            tokens.append(Token(kind, val, SourceSpan(start, pos())))
            continue

        advance(1)
        raise LexError(f"Unexpected character '{ch}'", SourceSpan(start, pos()))

    eof_pos = pos()
    tokens.append(Token("EOF", "", SourceSpan(eof_pos, eof_pos)))
    return tokens
