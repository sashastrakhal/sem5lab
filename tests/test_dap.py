import io
import json
from pathlib import Path

from sipl.dap import SIPLDebugSession

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _encode_dap(msg: dict) -> bytes:
    raw = json.dumps(msg).encode("utf-8")
    return f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw


def _decode_all_dap(buf: bytes) -> list[dict]:
    messages = []
    stream = io.BytesIO(buf)
    while True:
        headers = {}
        while True:
            line = stream.readline()
            if not line:
                return messages
            s = line.decode("ascii").strip()
            if not s:
                break
            k, v = s.split(":", 1)
            headers[k.lower()] = v.strip()
        length = int(headers["content-length"])
        messages.append(json.loads(stream.read(length).decode("utf-8")))


def test_dap_session_breakpoints_and_variables() -> None:
    program_file = str((EXAMPLES / "power.sipl").resolve())
    requests = [
        {"seq": 1, "type": "request", "command": "initialize"},
        {
            "seq": 2,
            "type": "request",
            "command": "setBreakpoints",
            "arguments": {"source": {"path": program_file}, "breakpoints": [{"line": 3}]},
        },
        {
            "seq": 3,
            "type": "request",
            "command": "launch",
            "arguments": {"program": program_file, "vars": {"X": 2, "Y": 3}, "stopOnEntry": False},
        },
    ]
    in_buf = io.BytesIO(b"".join(_encode_dap(r) for r in requests))
    out_buf = io.BytesIO()
    session = SIPLDebugSession(in_buf, out_buf)
    session.serve()

    if session._worker:
        session._worker.join(timeout=2.0)

    # Resume from breakpoint if stopped
    if not session._pause_event.is_set():
        session.handle_request({"seq": 4, "type": "request", "command": "stackTrace"})
        session.handle_request({"seq": 5, "type": "request", "command": "variables"})
        session.handle_request(
            {"seq": 6, "type": "request", "command": "evaluate", "arguments": {"expression": "X * 10"}}
        )
        session.handle_request({"seq": 7, "type": "request", "command": "continue"})
        if session._worker:
            session._worker.join(timeout=2.0)

    msgs = _decode_all_dap(out_buf.getvalue())
    events = [m["event"] for m in msgs if m.get("type") == "event"]
    assert "initialized" in events
    assert "stopped" in events
    assert "terminated" in events

    eval_resps = [m for m in msgs if m.get("type") == "response" and m.get("command") == "evaluate"]
    assert eval_resps[0]["body"]["result"] == "20"
