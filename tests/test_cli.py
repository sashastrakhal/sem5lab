import json
from pathlib import Path

from sipl.cli import main

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_cli_check_and_parse(capsys) -> None:
    code = main(["check", str(EXAMPLES / "power.sipl"), "--json"])
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "ok"

    code = main(["parse", str(EXAMPLES / "gcd.sipl"), "--json"])
    assert code == 0
    ast_out = json.loads(capsys.readouterr().out)
    assert ast_out["ast"]["node_type"] == "Program"


def test_cli_run_and_trace(capsys) -> None:
    code = main(["run", str(EXAMPLES / "power.sipl"), "--var", "X=2", "--var", "Y=8", "--json"])
    assert code == 0
    run_out = json.loads(capsys.readouterr().out)
    assert run_out["state"]["R"] == 256

    code = main(["trace", str(EXAMPLES / "factorial.sipl"), "--var", "N=4", "--json"])
    assert code == 0
    trace_out = json.loads(capsys.readouterr().out)
    assert trace_out["state"]["RES"] == 24
    assert len(trace_out["trace"]) > 0


def test_cli_syntax_error_exit_code(tmp_path: Path, capsys) -> None:
    bad = tmp_path / "bad.sipl"
    bad.write_text("X := ;", encoding="utf-8")
    code = main(["check", str(bad), "--json"])
    assert code == 1
    err = json.loads(capsys.readouterr().out)
    assert err["error_type"] == "SyntaxError"
