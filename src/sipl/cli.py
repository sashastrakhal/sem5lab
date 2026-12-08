from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .interpreter import Interpreter, RuntimeLimitError, SIPLRuntimeError
from .parser import ParseError, parse_sipl


def _parse_vars(var_args: list[str] | None) -> dict[str, int]:
    state: dict[str, int] = {}
    if not var_args:
        return state
    for item in var_args:
        if "=" not in item:
            raise ValueError(f"Invalid --var format '{item}', expected NAME=INT")
        name, raw_val = item.split("=", 1)
        state[name.strip()] = int(raw_val.strip())
    return state


def _output(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for k, v in payload.items():
            print(f"{k}: {v}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sipl", description="SIPL Language Toolkit CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    for cmd in ("parse", "check", "run", "trace"):
        p = sub.add_parser(cmd)
        p.add_argument("file", type=Path, help="Path to .sipl source file")
        p.add_argument("--json", action="store_true", help="Output structured JSON")
        if cmd in ("run", "trace"):
            p.add_argument(
                "--var",
                action="append",
                help="Initial variable value in NAME=INT format (repeatable)",
            )
            p.add_argument(
                "--max-steps",
                type=int,
                default=10_000,
                help="Execution step limit (default: 10000)",
            )

    args = parser.parse_args(argv)

    if not args.file.exists():
        err = {"status": "error", "error_type": "FileNotFound", "message": f"File not found: {args.file}"}
        _output(err, args.json)
        return 2

    source = args.file.read_text(encoding="utf-8")

    try:
        program = parse_sipl(source)
    except ParseError as exc:
        err = {
            "status": "error",
            "error_type": "SyntaxError",
            "message": exc.message,
            "line": exc.span.start.line,
            "column": exc.span.start.column,
        }
        _output(err, args.json)
        return 1

    if args.command == "check":
        _output({"status": "ok", "file": str(args.file)}, args.json)
        return 0

    if args.command == "parse":
        _output({"status": "ok", "ast": program.to_dict()}, args.json)
        return 0

    try:
        init_state = _parse_vars(args.var)
        interp = Interpreter(max_steps=args.max_steps, record_trace=(args.command == "trace"))
        final_state = interp.run(program, init_state)
    except (RuntimeLimitError, SIPLRuntimeError, ValueError) as exc:
        err = {
            "status": "error",
            "error_type": type(exc).__name__,
            "message": str(exc),
        }
        _output(err, args.json)
        return 1

    if args.command == "run":
        _output({"status": "ok", "steps": interp.steps, "state": final_state}, args.json)
        return 0

    if args.command == "trace":
        _output(
            {
                "status": "ok",
                "steps": interp.steps,
                "state": final_state,
                "trace": [ev.to_dict() for ev in interp.trace],
            },
            args.json,
        )
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
