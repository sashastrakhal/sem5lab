from pathlib import Path

import pytest

from sipl.interpreter import Interpreter, RuntimeLimitError, SIPLRuntimeError
from sipl.parser import parse_sipl

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_power_example() -> None:
    prog = parse_sipl((EXAMPLES / "power.sipl").read_text(encoding="utf-8"))
    interp = Interpreter()
    state = interp.run(prog, {"X": 3, "Y": 4})
    assert state["R"] == 81
    assert state["Y"] == 0


def test_factorial_example() -> None:
    prog = parse_sipl((EXAMPLES / "factorial.sipl").read_text(encoding="utf-8"))
    state = Interpreter().run(prog, {"N": 5})
    assert state["RES"] == 120


def test_gcd_example() -> None:
    prog = parse_sipl((EXAMPLES / "gcd.sipl").read_text(encoding="utf-8"))
    state = Interpreter().run(prog, {"A": 48, "B": 18})
    assert state["A"] == 6
    assert state["B"] == 6


def test_infinite_loop_guard() -> None:
    prog = parse_sipl("while true do skip")
    interp = Interpreter(max_steps=50)
    with pytest.raises(RuntimeLimitError):
        interp.run(prog)


def test_division_by_zero() -> None:
    prog = parse_sipl("X := 10 / 0")
    with pytest.raises(SIPLRuntimeError):
        Interpreter().run(prog)


def test_structured_trace_events() -> None:
    prog = parse_sipl("begin X := 2; if X > 1 then X := X + 3 else skip end")
    interp = Interpreter(record_trace=True)
    interp.run(prog)
    kinds = [ev.kind for ev in interp.trace]
    assert "BeforeStatement" in kinds
    assert "VarChanged" in kinds
    assert "ConditionEvaluated" in kinds
    assert kinds[-1] == "Finished"
    serialized = [ev.to_dict() for ev in interp.trace]
    assert serialized[-1]["state"]["X"] == 5
