from __future__ import annotations

from .ast import (
    AExp,
    AssignStmt,
    BExp,
    BinaryArith,
    BinaryBool,
    BlockStmt,
    BoolLiteral,
    IfStmt,
    IntLiteral,
    NotExpr,
    Program,
    RelExpr,
    SeqStmt,
    SkipStmt,
    SourceSpan,
    Stmt,
    UnaryArith,
    VarExpr,
    WhileStmt,
)
from .lexer import LexError, Token, tokenize


class ParseError(Exception):
    def __init__(self, message: str, span: SourceSpan) -> None:
        super().__init__(f"{span.start.line}:{span.start.column}: {message}")
        self.message = message
        self.span = span


class Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.idx = 0

    @property
    def current(self) -> Token:
        return self.tokens[self.idx]

    def match(self, *kinds: str) -> Token | None:
        if self.current.kind in kinds:
            tok = self.current
            self.idx += 1
            return tok
        return None

    def expect(self, kind: str, description: str) -> Token:
        if self.current.kind == kind:
            tok = self.current
            self.idx += 1
            return tok
        raise ParseError(
            f"Expected {description}, got '{self.current.value or self.current.kind}'",
            self.current.span,
        )

    def parse_program(self) -> Program:
        if self.current.kind == "EOF":
            raise ParseError("Empty SIPL program", self.current.span)
        body = self.parse_stmt_list(stop_kinds={"EOF"})
        self.expect("EOF", "end of file")
        return Program(body=body, span=body.span)

    def parse_stmt_list(self, stop_kinds: set[str]) -> Stmt:
        stmts: list[Stmt] = [self.parse_stmt()]
        while self.match("SEMI"):
            if self.current.kind in stop_kinds:
                break
            stmts.append(self.parse_stmt())
        if len(stmts) == 1:
            return stmts[0]
        span = SourceSpan(stmts[0].span.start, stmts[-1].span.end)
        return SeqStmt(statements=stmts, span=span)

    def parse_stmt(self) -> Stmt:
        tok = self.current

        if self.match("SKIP"):
            return SkipStmt(span=tok.span)

        if tok.kind == "IDENT":
            ident = self.expect("IDENT", "variable name")
            self.expect("ASSIGN", "':='")
            expr = self.parse_aexp()
            return AssignStmt(
                target=ident.value,
                expr=expr,
                span=SourceSpan(ident.span.start, expr.span.end),
            )

        if self.match("IF"):
            cond = self.parse_bexp()
            self.expect("THEN", "'then'")
            then_branch = self.parse_stmt()
            self.expect("ELSE", "'else'")
            else_branch = self.parse_stmt()
            return IfStmt(
                condition=cond,
                then_branch=then_branch,
                else_branch=else_branch,
                span=SourceSpan(tok.span.start, else_branch.span.end),
            )

        if self.match("WHILE"):
            cond = self.parse_bexp()
            self.expect("DO", "'do'")
            body = self.parse_stmt()
            return WhileStmt(
                condition=cond,
                body=body,
                span=SourceSpan(tok.span.start, body.span.end),
            )

        if self.match("BEGIN"):
            if self.current.kind == "END":
                raise ParseError("Empty begin/end block is not allowed", self.current.span)
            body = self.parse_stmt_list(stop_kinds={"END"})
            end_tok = self.expect("END", "'end'")
            return BlockStmt(
                body=body,
                span=SourceSpan(tok.span.start, end_tok.span.end),
            )

        raise ParseError(
            f"Expected statement, got '{tok.value or tok.kind}'",
            tok.span,
        )

    # --- Boolean expressions ---

    def parse_bexp(self) -> BExp:
        left = self.parse_bterm()
        while self.match("OR"):
            right = self.parse_bterm()
            left = BinaryBool(
                op="or",
                left=left,
                right=right,
                span=SourceSpan(left.span.start, right.span.end),
            )
        return left

    def parse_bterm(self) -> BExp:
        left = self.parse_bfactor()
        while self.match("AND"):
            right = self.parse_bfactor()
            left = BinaryBool(
                op="and",
                left=left,
                right=right,
                span=SourceSpan(left.span.start, right.span.end),
            )
        return left

    def parse_bfactor(self) -> BExp:
        if tok := self.match("NOT"):
            operand = self.parse_bfactor()
            return NotExpr(
                operand=operand,
                span=SourceSpan(tok.span.start, operand.span.end),
            )

        if tok := self.match("TRUE"):
            return BoolLiteral(value=True, span=tok.span)

        if tok := self.match("FALSE"):
            return BoolLiteral(value=False, span=tok.span)

        if self.match("LPAREN"):
            # Could be (bexp) or (aexp) relop aexp
            saved_idx = self.idx
            try:
                expr = self.parse_bexp()
                self.expect("RPAREN", "')'")
                return expr
            except ParseError:
                self.idx = saved_idx - 1  # rewind to LPAREN

        left = self.parse_aexp()
        rel = self.match("EQ", "NE", "LT", "LE", "GT", "GE")
        if rel is None:
            raise ParseError(
                f"Expected relational operator, got '{self.current.value or self.current.kind}'",
                self.current.span,
            )
        op_map = {"=": "=", "!=": "!=", "<>": "!=", "<": "<", "<=": "<=", ">": ">", ">=": ">="}
        right = self.parse_aexp()
        return RelExpr(
            op=op_map[rel.value],
            left=left,
            right=right,
            span=SourceSpan(left.span.start, right.span.end),
        )

    # --- Arithmetic expressions ---

    def parse_aexp(self) -> AExp:
        left = self.parse_term()
        while op := self.match("PLUS", "MINUS"):
            right = self.parse_term()
            left = BinaryArith(
                op=op.value,
                left=left,
                right=right,
                span=SourceSpan(left.span.start, right.span.end),
            )
        return left

    def parse_term(self) -> AExp:
        left = self.parse_factor()
        while op := self.match("STAR", "SLASH", "MOD"):
            right = self.parse_factor()
            left = BinaryArith(
                op=op.value,
                left=left,
                right=right,
                span=SourceSpan(left.span.start, right.span.end),
            )
        return left

    def parse_factor(self) -> AExp:
        if minus := self.match("MINUS"):
            operand = self.parse_factor()
            return UnaryArith(
                op="-",
                operand=operand,
                span=SourceSpan(minus.span.start, operand.span.end),
            )

        if num := self.match("NUMBER"):
            return IntLiteral(value=int(num.value), span=num.span)

        if ident := self.match("IDENT"):
            return VarExpr(name=ident.value, span=ident.span)

        if self.match("LPAREN"):
            expr = self.parse_aexp()
            self.expect("RPAREN", "')'")
            # Wrap span around parens via re-creating or returning expr
            return expr

        raise ParseError(
            f"Expected arithmetic expression, got '{self.current.value or self.current.kind}'",
            self.current.span,
        )


def parse_sipl(source: str) -> Program:
    try:
        tokens = tokenize(source)
    except LexError as exc:
        raise ParseError(exc.message, exc.span) from exc
    return Parser(tokens).parse_program()
