"""A small scoring service so the detector can be called over HTTP.

    python -m sdn_dos.serve --model models/sdn-random-stats__random_forest.joblib --port 8080

    curl -s localhost:8080/health
    curl -s -X POST localhost:8080/score -H 'Content-Type: application/json' \
         -d '{"flows": [{"pktcount": 113850, "bytecount": 121364100, ...}]}'

Only the Python standard library is used for the server itself. It is a demo of
the serving path, not a hardened production service: no authentication, no TLS.
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

import joblib
import pandas as pd

BUNDLE = None
THRESHOLD = 0.5


class Handler(BaseHTTPRequestHandler):
    def _respond(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._respond(200, {"status": "ok", "model": BUNDLE["experiment"],
                                "features": len(BUNDLE["features"])})
        else:
            self._respond(404, {"error": "unknown path"})

    def do_POST(self) -> None:
        if self.path != "/score":
            self._respond(404, {"error": "unknown path"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
            flows = payload["flows"]
            frame = pd.DataFrame(flows)
        except Exception as error:  # malformed request
            self._respond(400, {"error": f"invalid request: {error}"})
            return
        missing = [column for column in BUNDLE["features"] if column not in frame.columns]
        if missing:
            self._respond(400, {"error": f"missing features: {missing}"})
            return
        probabilities = BUNDLE["pipeline"].predict_proba(frame[BUNDLE["features"]])[:, 1]
        predictions = [
            {"dos_probability": round(float(score), 6), "prediction": int(score >= THRESHOLD)}
            for score in probabilities
        ]
        self._respond(200, {"predictions": predictions,
                            "flagged": int(sum(item["prediction"] for item in predictions)),
                            "threshold": THRESHOLD})

    def log_message(self, format: str, *args) -> None:  # quieter default logging
        return


def main() -> None:
    global BUNDLE, THRESHOLD
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="models/sdn-random-stats__random_forest.joblib")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--threshold", type=float, default=0.5)
    args = parser.parse_args()
    BUNDLE = joblib.load(args.model)
    THRESHOLD = args.threshold
    server = HTTPServer(("127.0.0.1", args.port), Handler)
    print(f"scoring service on http://127.0.0.1:{args.port} (model {BUNDLE['experiment']})")
    server.serve_forever()


if __name__ == "__main__":
    main()
