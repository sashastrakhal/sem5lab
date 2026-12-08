import pytest

from sipl.ast import AssignStmt, BlockStmt, IfStmt, Program, SeqStmt, SkipStmt
from sipl.parser import ParseError, parse_sipl

POSITIVE_PROGRAMS = [
    "skip",
    "X := 42",
    "X := 1 + 2 * 3 - 4 / 2",
    "X := -5 + (10 % 3)",
    "begin skip end",
    "begin X := 1; Y := 2; Z := X + Y end",
    "if X > 0 then Y := 1 else Y := -1",
    "if not (X = 0) and Y <= 10 or false then skip else X := 0",
    "while X > 0 do X := X - 1",
    """
    // Комментарий
    (* Блочный комментарий *)
    begin
      R := 1;
      while Y > 0 do
      begin
        R := R * X;
        Y := Y - 1
      end
    end
    """,
]

NEGATIVE_PROGRAMS = [
    "",
    "   // only comment",
    "X = 5",
    "X :=",
    "begin end",
    "begin X := 1",
    "if X > 0 then Y := 1",
    "while X > 0 X := X - 1",
    "X := 1 + * 2",
    "(* unterminated comment",
    "X := @",
]


@pytest.mark.parametrize("code", POSITIVE_PROGRAMS)
def test_positive_programs(code: str) -> None:
    prog = parse_sipl(code)
    assert isinstance(prog, Program)
    assert prog.span.start.line >= 1


@pytest.mark.parametrize("code", NEGATIVE_PROGRAMS)
def test_negative_programs(code: str) -> None:
    with pytest.raises(ParseError) as exc_info:
        parse_sipl(code)
    assert exc_info.value.span.start.line >= 1


def test_ast_node_types_and_spans() -> None:
    prog = parse_sipl("begin\n  X := 10;\n  if X <> 5 then skip else X := 0\nend")
    assert isinstance(prog.body, BlockStmt)
    assert isinstance(prog.body.body, SeqStmt)
    assign, if_stmt = prog.body.body.statements
    assert isinstance(assign, AssignStmt)
    assert assign.span.start.line == 2
    assert isinstance(if_stmt, IfStmt)
    assert isinstance(if_stmt.then_branch, SkipStmt)
