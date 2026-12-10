"""Exercise the disposable CI container through Nginx, with synthetic input only."""

import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8080"


def request(path, body=None, content_type="application/json"):
    headers = {"Content-Type": content_type} if body is not None else {}
    with urlopen(Request(BASE + path, data=body, headers=headers), timeout=20) as response:
        return response.read()


def main():
    assert json.loads(request("/api/v1/health"))["status"] == "ok"
    caps = json.loads(request("/api/v1/capabilities"))
    assert not caps["inference"]["available"]
    assert not caps["generation"]["configured"]
    assert caps["retrieval"]["mode"] == "lexical"
    assert b'<div id="app">' in request("/graph")
    evidence = json.loads(
        request("/api/v1/knowledge/search", json.dumps({"query": "青光眼"}).encode())
    )
    assert evidence["mode"] == "lexical" and evidence["results"]
    image = (
        Path(__file__).resolve().parents[1] / "frontend/tests/fixtures/synthetic.png"
    ).read_bytes()
    boundary = "retinascope-ci-synthetic"
    body = (
        b"".join(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{eye}"; filename="SYNTHETIC.png"\r\nContent-Type: image/png\r\n\r\n'.encode()
            + image
            + b"\r\n"
            for eye in ("left", "right")
        )
        + f"--{boundary}--\r\n".encode()
    )
    case = json.loads(request("/api/v1/cases", body, f"multipart/form-data; boundary={boundary}"))
    try:
        request(f"/api/v1/cases/{case['id']}/analyses", b"")
    except HTTPError as error:
        assert error.code == 503
    else:
        raise AssertionError("Missing weights must never produce scores")
    assert json.loads(request(f"/api/v1/cases/{case['id']}"))["analyses"] == []
    print("Container basic workflow passed; no clinical or cloud validation performed")


if __name__ == "__main__":
    main()
