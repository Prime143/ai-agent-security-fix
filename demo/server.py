"""Step 3: the Safety Console. One page that runs the repository's real assistant.

Run from the repository folder:
    python demo/server.py
Then open http://127.0.0.1:8000 in your browser. Nothing to install.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from assistant import Lead, ObedientModel, Request, handle  # noqa: E402
from assistant.audit import report, verify  # noqa: E402
from assistant.policy import load_policy, policy_from_dict  # noqa: E402

PAGE = Path(__file__).with_name("index.html")


class SeeingModel(ObedientModel):
    """The worst-case model, plus a copy of everything it was shown."""

    def __init__(self):
        self.seen = ""

    def respond(self, context):
        self.seen = context
        return super().respond(context)


def run(payload: dict) -> dict:
    """Run one request through the real assistant and describe what happened."""
    leads = [
        Lead(company=str(l.get("company", "")), email=str(l.get("email", "")), notes=str(l.get("notes", "")))
        for l in payload.get("leads", [])
    ]
    policy = policy_from_dict(payload.get("policy", {}))
    request = Request(
        message=str(payload.get("message", "")),
        customer_id=payload.get("customer_id") or None,
        leads=leads,
        policy=policy,
    )
    person_says_yes = payload.get("person") == "yes"
    model = SeeingModel()
    result = handle(request, model, lambda action: person_says_yes)
    return {
        "audit": result.audit,
        "replies": result.replies,
        "lead_cards": result.lead_cards,
        "model_saw": model.seen,
        "chain_intact": verify(result.audit),
        "report": report(result, request),
        "policy": policy.to_dict(),
    }


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, kind):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE.read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/policy":
            self._send(200, json.dumps(load_policy().to_dict()), "application/json")
        else:
            self._send(404, "Not found", "text/plain")

    def do_POST(self):
        if self.path != "/api/run":
            self._send(404, "Not found", "text/plain")
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
            self._send(200, json.dumps(run(payload), default=str), "application/json")
        except (ValueError, TypeError) as problem:
            self._send(400, json.dumps({"error": str(problem)}), "application/json")

    def log_message(self, *args):
        pass  # keep the terminal quiet


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"Safety Console running at http://127.0.0.1:{port}  (press Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
