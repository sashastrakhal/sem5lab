from __future__ import annotations

import json
import sys
import threading
from pathlib import Path
from typing import Any, BinaryIO

from .ast import Stmt
from .interpreter import Interpreter, RuntimeLimitError, SIPLRuntimeError
from .lexer import tokenize
from .parser import ParseError, Parser, parse_sipl


class SIPLDebugSession:
    def __init__(self, in_stream: BinaryIO, out_stream: BinaryIO) -> None:
        self.in_stream = in_stream
        self.out_stream = out_stream
        self._seq = 1
        self._write_lock = threading.Lock()

        self.breakpoints: dict[str, set[int]] = {}
        self.program_path: str = ""
        self.initial_state: dict[str, int] = {}
        self.current_stmt: Stmt | None = None
        self.current_state: dict[str, int] = {}
        self.step_mode: bool = False

        self._pause_event = threading.Event()
        self._worker: threading.Thread | None = None
        self._running = True

    def send_message(self, msg: dict[str, Any]) -> None:
        with self._write_lock:
            msg["seq"] = self._seq
            self._seq += 1
            body = json.dumps(msg).encode("utf-8")
            header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
            self.out_stream.write(header + body)
            self.out_stream.flush()

    def send_response(self, request: dict[str, Any], success: bool = True, body: dict[str, Any] | None = None, message: str | None = None) -> None:
        resp: dict[str, Any] = {
            "type": "response",
            "request_seq": request["seq"],
            "success": success,
            "command": request["command"],
        }
        if body is not None:
            resp["body"] = body
        if message is not None:
            resp["message"] = message
        self.send_message(resp)

    def send_event(self, event: str, body: dict[str, Any] | None = None) -> None:
        ev: dict[str, Any] = {"type": "event", "event": event}
        if body is not None:
            ev["body"] = body
        self.send_message(ev)

    def _on_before_stmt(self, stmt: Stmt, state: dict[str, int]) -> None:
        self.current_stmt = stmt
        self.current_state = dict(state)
        line = stmt.span.start.line
        bp_lines = self.breakpoints.get(self.program_path, set())

        if self.step_mode or line in bp_lines:
            reason = "step" if self.step_mode else "breakpoint"
            self.step_mode = False
            self._pause_event.clear()
            self.send_event("stopped", {"reason": reason, "threadId": 1})
            self._pause_event.wait()

    def _run_target(self, stop_on_entry: bool) -> None:
        try:
            source = Path(self.program_path).read_text(encoding="utf-8")
            program = parse_sipl(source)
            self.step_mode = stop_on_entry
            interp = Interpreter(record_trace=False, on_before_stmt=self._on_before_stmt)
            final_state = interp.run(program, self.initial_state)
            self.current_state = final_state
            self.send_event("output", {"category": "stdout", "output": f"Final state: {final_state}\n"})
        except (OSError, ParseError, RuntimeLimitError, SIPLRuntimeError) as exc:
            self.send_event("output", {"category": "stderr", "output": f"Error: {exc}\n"})
        finally:
            self.send_event("terminated")

    def handle_request(self, req: dict[str, Any]) -> None:
        cmd = req.get("command")
        args = req.get("arguments") or {}

        if cmd == "initialize":
            self.send_response(
                req,
                body={
                    "supportsConfigurationDoneRequest": True,
                    "supportsEvaluateForHovers": True,
                },
            )
            self.send_event("initialized")

        elif cmd == "launch":
            self.program_path = str(Path(args["program"]).resolve())
            self.initial_state = {str(k): int(v) for k, v in (args.get("vars") or {}).items()}
            stop_on_entry = bool(args.get("stopOnEntry", False))
            self.send_response(req)
            self._worker = threading.Thread(
                target=self._run_target, args=(stop_on_entry,), daemon=True
            )
            self._worker.start()

        elif cmd == "setBreakpoints":
            src_path = str(Path(args["source"]["path"]).resolve())
            lines = {int(bp["line"]) for bp in args.get("breakpoints", [])}
            self.breakpoints[src_path] = lines
            verified = [{"verified": True, "line": ln} for ln in sorted(lines)]
            self.send_response(req, body={"breakpoints": verified})

        elif cmd == "configurationDone":
            self.send_response(req)

        elif cmd == "threads":
            self.send_response(req, body={"threads": [{"id": 1, "name": "SIPL Main"}]})

        elif cmd == "stackTrace":
            line = self.current_stmt.span.start.line if self.current_stmt else 1
            col = self.current_stmt.span.start.column if self.current_stmt else 1
            frame_name = type(self.current_stmt).__name__ if self.current_stmt else "Program"
            self.send_response(
                req,
                body={
                    "stackFrames": [
                        {
                            "id": 1,
                            "name": frame_name,
                            "source": {"path": self.program_path},
                            "line": line,
                            "column": col,
                        }
                    ],
                    "totalFrames": 1,
                },
            )

        elif cmd == "scopes":
            self.send_response(
                req,
                body={
                    "scopes": [
                        {"name": "Variables", "variablesReference": 1, "expensive": False}
                    ]
                },
            )

        elif cmd == "variables":
            vars_list = [
                {"name": k, "value": str(v), "type": "int", "variablesReference": 0}
                for k, v in sorted(self.current_state.items())
            ]
            self.send_response(req, body={"variables": vars_list})

        elif cmd == "evaluate":
            expr_text = args.get("expression", "")
            try:
                parser = Parser(tokenize(expr_text))
                aexp = parser.parse_aexp()
                interp = Interpreter(record_trace=False)
                interp.state = dict(self.current_state)
                val = interp.eval_aexp(aexp)
                self.send_response(req, body={"result": str(val), "variablesReference": 0})
            except (KeyError, ParseError, SIPLRuntimeError, TypeError, ValueError) as exc:
                self.send_response(req, success=False, message=str(exc))

        elif cmd == "continue":
            self.step_mode = False
            self.send_response(req, body={"allThreadsContinued": True})
            self._pause_event.set()

        elif cmd == "next":
            self.step_mode = True
            self.send_response(req)
            self._pause_event.set()

        elif cmd == "disconnect":
            self.send_response(req)
            self._pause_event.set()
            self._running = False

        else:
            self.send_response(req, success=False, message=f"Unsupported command: {cmd}")

    def serve(self) -> None:
        while self._running:
            headers: dict[str, str] = {}
            while True:
                line_bytes = self.in_stream.readline()
                if not line_bytes:
                    return
                line_str = line_bytes.decode("ascii").strip()
                if not line_str:
                    break
                if ":" in line_str:
                    k, v = line_str.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            length = int(headers.get("content-length", "0"))
            if length <= 0:
                continue
            payload = self.in_stream.read(length)
            if not payload:
                return
            msg = json.loads(payload.decode("utf-8"))
            if msg.get("type") == "request":
                self.handle_request(msg)


def main() -> None:
    session = SIPLDebugSession(sys.stdin.buffer, sys.stdout.buffer)
    session.serve()


if __name__ == "__main__":
    main()
