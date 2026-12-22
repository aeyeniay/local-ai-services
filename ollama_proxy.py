#!/usr/bin/env python3
"""
Optional proxy for a remote Ollama server.

Listens on port 11434 and forwards every request, so that containers can use
http://host.docker.internal:11434 when they cannot reach the remote server directly
(for example with Docker Desktop on Windows).

Usage: OLLAMA_SERVER=http://ollama.example.com:11434 python ollama_proxy.py
"""
import os

import requests
from flask import Flask, Response, request

app = Flask(__name__)

# Address of the remote server, without the /api part
OLLAMA_SERVER = os.getenv("OLLAMA_SERVER", "").rstrip("/")
EXCLUDED_HEADERS = {"content-encoding", "content-length", "transfer-encoding", "connection"}


@app.route("/", defaults={"path": ""}, methods=["GET", "POST", "PUT", "DELETE"])
@app.route("/<path:path>", methods=["GET", "POST", "PUT", "DELETE"])
def proxy(path):
    """Forward the request and return the answer"""
    url = f"{OLLAMA_SERVER}/{path}"
    if request.query_string:
        url += f"?{request.query_string.decode()}"
    try:
        resp = requests.request(
            method=request.method,
            url=url,
            headers={k: v for k, v in request.headers if k.lower() != "host"},
            data=request.get_data(),
            allow_redirects=False,
            timeout=120,
        )
    except requests.RequestException as e:
        return {"error": str(e)}, 502
    headers = [(k, v) for k, v in resp.headers.items() if k.lower() not in EXCLUDED_HEADERS]
    return Response(resp.content, resp.status_code, headers)


if __name__ == "__main__":
    if not OLLAMA_SERVER:
        raise SystemExit("Set OLLAMA_SERVER first, e.g. OLLAMA_SERVER=http://ollama.example.com:11434")
    print(f"Forwarding port 11434 to {OLLAMA_SERVER}")
    app.run(host="0.0.0.0", port=11434, debug=False)
