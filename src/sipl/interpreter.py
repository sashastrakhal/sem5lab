from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any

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


class RuntimeLimitError(Exception):
    def __init__(self, max_steps: int, span: SourceSpan | None = None) -> None:
        loc = f"{span.start.line}:{span.start.column}: " if span else ""
        super().__init__(f"{loc}Execution step limit exceeded ({max_steps} steps)")
        self.max_steps = max_steps
        self.span = span


class SIPLRuntimeError(Exception):
    def __init__(self, message: str, span: SourceSpan) -> None:
        super().__init__(f"{span.start.line}:{span.start.column}: {message}")
        self.message = message
        self.span = span


@dataclass(frozen=True)
class TraceEvent:
    step: int
    kind: str  # BeforeStatement | AfterStatement | VarChanged | ConditionEvaluated | Finished
    line: int
    column: int
    details: dict[str, Any]
    state: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class Interpreter:
    def __init__(
        self,
        max_steps: int = 10_000,
        record_trace: bool = True,
        on_before_stmt: Callable[[Stmt, dict[str, int]], None] | None = None,
    ) -> None:
        self.max_steps = max_steps
        self.record_trace = record_trace
        self.on_before_stmt = on_before_stmt
        self.steps = 0
        self.trace: list[TraceEvent] = []
        self.state: dict[str, int] = {}

    def _emit(self, kind: str, span: SourceSpan, details: dict[str, Any]) -> None:
        if not self.record_trace:
            return
        self.trace.append(
            TraceEvent(
                step=self.steps,
                kind=kind,
                line=span.start.line,
                column=span.start.column,
                details=details,
                state=dict(self.state),
            )
        )

    def run(self, program: Program, initial_state: dict[str, int] | None = None) -> dict[str, int]:
        self.steps = 0
        self.trace = []
        self.state = dict(initial_state) if initial_state else {}
        self.exec_stmt(program.body)
        self._emit("Finished", program.span, {"final_state": dict(self.state)})
        return dict(self.state)

    def eval_aexp(self, expr: AExp) -> int:
        if isinstance(expr, IntLiteral):
            return expr.value
        if isinstance(expr, VarExpr):
            # Uninitialized variables default to 0 per standard SIPL convention
            return self.state.get(expr.name, 0)
        if isinstance(expr, UnaryArith):
            return -self.eval_aexp(expr.operand)
        if isinstance(expr, BinaryArith):
            left = self.eval_aexp(expr.left)
            right = self.eval_aexp(expr.right)
            if expr.op == "+":
                return left + right
            if expr.op == "-":
                return left - right
            if expr.op == "*":
                return left * right
            if expr.op == "/":
                if right == 0:
                    raise SIPLRuntimeError("Division by zero", expr.span)
                return int(left / right)
            if expr.op == "%":
                if right == 0:
                    raise SIPLRuntimeError("Modulo by zero", expr.span)
                return left % right
        raise TypeError(f"Unsupported arithmetic node: {expr}")

    def eval_bexp(self, expr: BExp) -> bool:
        if isinstance(expr, BoolLiteral):
            return expr.value
        if isinstance(expr, NotExpr):
            return not self.eval_bexp(expr.operand)
        if isinstance(expr, BinaryBool):
            if expr.op == "and":
                return self.eval_bexp(expr.left) and self.eval_bexp(expr.right)
            if expr.op == "or":
                return self.eval_bexp(expr.left) or self.eval_bexp(expr.right)
        if isinstance(expr, RelExpr):
            left = self.eval_aexp(expr.left)
            right = self.eval_aexp(expr.right)
            ops = {
                "=": left == right,
                "!=": left != right,
                "<": left < right,
                "<=": left <= right,
                ">": left > right,
                ">=": left >= right,
            }
            return ops[expr.op]
        raise TypeError(f"Unsupported boolean node: {expr}")

    def exec_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, SeqStmt):
            for s in stmt.statements:
                self.exec_stmt(s)
            return

        if isinstance(stmt, BlockStmt):
            self.exec_stmt(stmt.body)
            return

        self.steps += 1
        if self.steps > self.max_steps:
            raise RuntimeLimitError(self.max_steps, stmt.span)

        if self.on_before_stmt is not None:
            self.on_before_stmt(stmt, self.state)

        stmt_kind = type(stmt).__name__
        self._emit("BeforeStatement", stmt.span, {"statement": stmt_kind})

        if isinstance(stmt, SkipStmt):
            pass

        elif isinstance(stmt, AssignStmt):
            old_val = self.state.get(stmt.target)
            new_val = self.eval_aexp(stmt.expr)
            self.state[stmt.target] = new_val
            self._emit(
                "VarChanged",
                stmt.span,
                {"variable": stmt.target, "old": old_val, "new": new_val},
            )

        elif isinstance(stmt, IfStmt):
            cond_val = self.eval_bexp(stmt.condition)
            self._emit(
                "ConditionEvaluated",
                stmt.condition.span,
                {"construct": "if", "result": cond_val},
            )
            if cond_val:
                self.exec_stmt(stmt.then_branch)
            else:
                self.exec_stmt(stmt.else_branch)

        elif isinstance(stmt, WhileStmt):
            while True:
                cond_val = self.eval_bexp(stmt.condition)
                self._emit(
                    "ConditionEvaluated",
                    stmt.condition.span,
                    {"construct": "while", "result": cond_val},
                )
                if not cond_val:
                    break
                self.exec_stmt(stmt.body)
                self.steps += 1
                if self.steps > self.max_steps:
                    raise RuntimeLimitError(self.max_steps, stmt.span)

        self._emit("AfterStatement", stmt.span, {"statement": stmt_kind})
