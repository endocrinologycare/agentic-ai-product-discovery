"""Local stand-in for the Azure OpenAI chat completions API.

It returns placeholder text so that the notebook's logic can be tested without Azure.
Nothing it returns is model output.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FRAMEWORKS = ["LangChain", "LangGraph", "Google ADK", "Microsoft-style"]


def from_schema(schema, defs, name="value", index=0):
    """Build a minimal value that satisfies a JSON schema."""
    if "$ref" in schema:
        return from_schema(defs[schema["$ref"].split("/")[-1]], defs, name, index)
    if "allOf" in schema:
        return from_schema(schema["allOf"][0], defs, name, index)
    if "enum" in schema:
        return schema["enum"][index % len(schema["enum"])]
    kind = schema.get("type")
    if kind == "object":
        return {k: from_schema(v, defs, k, index) for k, v in schema["properties"].items()}
    if kind == "array":
        return [from_schema(schema["items"], defs, name, i) for i in range(schema.get("minItems", 1))]
    if kind == "integer":
        return schema.get("minimum", 1)
    return f"STUB {name} {index + 1}"


class StubState:
    """Scenario switches and a record of the requests received."""

    def __init__(self, reviews=("revise", "approve"), bad_first_report=False, fail_marker=None, long_marker=None):
        self.reviews = list(reviews)  # the last entry repeats
        self.bad_first_report = bad_first_report
        self.fail_marker = fail_marker  # requests whose system prompt contains this get HTTP 400
        self.long_marker = long_marker  # these requests get a 500-word answer
        self.requests = []
        self.lock = threading.Lock()

    def structured(self, function):
        name, schema = function["name"], function["parameters"]
        value = from_schema(schema, schema.get("$defs", {}))
        if name == "ProductDiscoveryReport" and self.bad_first_report:
            self.bad_first_report = False
            value["user_personas"].append(value["user_personas"][0])
        elif name == "FeasibilityAssessment":
            for i, item in enumerate(value["items"], start=1):
                item["feature_rank"] = i
        elif name == "Roadmap":
            for phase, ranks in zip(value["phases"], ([1, 2], [3, 4], [5])):
                phase["feature_ranks"] = ranks
        elif name == "ProposalReview":
            decision = self.reviews.pop(0) if len(self.reviews) > 1 else self.reviews[0]
            value.update(decision=decision, score=9 if decision == "approve" else 5)
        elif name == "FrameworkComparison":
            for item, framework in zip(value["evaluations"], FRAMEWORKS):
                item["framework"] = framework
        return value

    def reply(self, body):
        """Return (message, finish_reason) for a chat completions request."""
        tools = body.get("tools") or []
        choice = body.get("tool_choice")
        calls = []
        if isinstance(choice, dict):
            function = next(t["function"] for t in tools if t["function"]["name"] == choice["function"]["name"])
            calls = [(function["name"], self.structured(function))]
        elif tools and not any(m["role"] == "tool" for m in body["messages"]):
            calls = [
                ("get_requirement_field", {"field": "constraints"}),
                ("rank_features_by_value", {"features": [
                    {"name": "A", "impact": 2, "effort": 4}, {"name": "B", "impact": 5, "effort": 1}]}),
                ("rank_features_by_value", {"features": [{"name": "A", "impact": 99, "effort": 1}]}),
            ]
        if not calls:
            system = " ".join(str(m["content"]) for m in body["messages"] if m["role"] in ("system", "developer"))
            if self.long_marker and self.long_marker in system:
                return {"role": "assistant", "content": "STUB " * 500}, "stop"
            if "The text has 500 words" in system:
                return {"role": "assistant", "content": "STUB " * 490}, "stop"
            return {"role": "assistant", "content": "STUB placeholder text, not model output."}, "stop"
        return {"role": "assistant", "content": None, "tool_calls": [
            {"id": f"call_{i}", "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
            for i, (n, a) in enumerate(calls)
        ]}, "tool_calls"


def start(state):
    """Start the stub on a free local port and return the server."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            system = " ".join(str(m["content"]) for m in body["messages"] if m["role"] in ("system", "developer"))
            with state.lock:
                state.requests.append({"path": self.path, "api_key": self.headers.get("api-key"), "body": body})
                if state.fail_marker and state.fail_marker in system:
                    status, payload = 400, {"error": {"message": "stub failure", "code": "400"}}
                else:
                    message, reason = state.reply(body)
                    status, payload = 200, {
                        "id": "stub", "object": "chat.completion", "created": 0, "model": "stub",
                        "choices": [{"index": 0, "message": message, "finish_reason": reason}],
                        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
                    }
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
