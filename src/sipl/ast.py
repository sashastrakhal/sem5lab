from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class SourcePos:
    line: int
    column: int
    offset: int


@dataclass(frozen=True)
class SourceSpan:
    start: SourcePos
    end: SourcePos


class ASTNode:
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)  # type: ignore[arg-type]
        data["node_type"] = type(self).__name__
        return data


# --- Arithmetic expressions ---

@dataclass(frozen=True)
class IntLiteral(ASTNode):
    value: int
    span: SourceSpan


@dataclass(frozen=True)
class VarExpr(ASTNode):
    name: str
    span: SourceSpan


@dataclass(frozen=True)
class UnaryArith(ASTNode):
    op: str
    operand: AExp
    span: SourceSpan


@dataclass(frozen=True)
class BinaryArith(ASTNode):
    op: str
    left: AExp
    right: AExp
    span: SourceSpan


AExp = IntLiteral | VarExpr | UnaryArith | BinaryArith


# --- Boolean expressions ---

@dataclass(frozen=True)
class BoolLiteral(ASTNode):
    value: bool
    span: SourceSpan


@dataclass(frozen=True)
class RelExpr(ASTNode):
    op: str
    left: AExp
    right: AExp
    span: SourceSpan


@dataclass(frozen=True)
class NotExpr(ASTNode):
    operand: BExp
    span: SourceSpan


@dataclass(frozen=True)
class BinaryBool(ASTNode):
    op: str
    left: BExp
    right: BExp
    span: SourceSpan


BExp = BoolLiteral | RelExpr | NotExpr | BinaryBool


# --- Statements ---

@dataclass(frozen=True)
class SkipStmt(ASTNode):
    span: SourceSpan


@dataclass(frozen=True)
class AssignStmt(ASTNode):
    target: str
    expr: AExp
    span: SourceSpan


@dataclass(frozen=True)
class SeqStmt(ASTNode):
    statements: list[Stmt]
    span: SourceSpan


@dataclass(frozen=True)
class IfStmt(ASTNode):
    condition: BExp
    then_branch: Stmt
    else_branch: Stmt
    span: SourceSpan


@dataclass(frozen=True)
class WhileStmt(ASTNode):
    condition: BExp
    body: Stmt
    span: SourceSpan


@dataclass(frozen=True)
class BlockStmt(ASTNode):
    body: Stmt
    span: SourceSpan


Stmt = SkipStmt | AssignStmt | SeqStmt | IfStmt | WhileStmt | BlockStmt


@dataclass(frozen=True)
class Program(ASTNode):
    body: Stmt
    span: SourceSpan
