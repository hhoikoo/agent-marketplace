import json, sys, time, os
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT, OUT = int(sys.argv[1]), sys.argv[2]
CALLS = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else []
PROMPT_TOKENS = int(os.environ.get("FAKE_PROMPT_TOKENS", "10"))


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps({"object": "list", "data": [{"id": "m", "object": "model"}]}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers.get("content-length", 0))
        req = json.loads(self.rfile.read(n) or b"{}")
        with open(OUT, "a") as f:
            f.write(json.dumps({"path": self.path, "body": req}) + "\n")
        done = sum(1 for m in req.get("messages", []) if m.get("role") == "tool")
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()

        def ev(d):
            self.wfile.write(b"data: " + json.dumps(d).encode() + b"\n\n")
            self.wfile.flush()

        base = {"id": "c1", "object": "chat.completion.chunk", "created": int(time.time()), "model": "m"}
        usage = {"prompt_tokens": PROMPT_TOKENS, "completion_tokens": 1, "total_tokens": PROMPT_TOKENS + 1}
        if done < len(CALLS):
            call = CALLS[done]
            delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": f"call{done}", "type": "function",
                     "function": {"name": call["name"], "arguments": json.dumps(call["arguments"])}}]}
            ev({**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]})
            ev({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}], "usage": usage})
        else:
            ev({**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": "ok"}, "finish_reason": None}]})
            ev({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": usage})
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


HTTPServer(("127.0.0.1", PORT), H).serve_forever()
