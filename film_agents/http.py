"""A small JSON-over-HTTP helper. Keys travel in headers, never in URLs or errors."""

import json
import urllib.error
import urllib.request


class ApiError(Exception):
    def __init__(self, status: int, message: str, details: list | None = None):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status
        self.message = message
        self.details = details or []


def request_json(url: str, key: str, body: dict | None = None, timeout: int = 300) -> dict:
    data = None if body is None else json.dumps(body).encode()
    headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.load(res)
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", "replace")
        try:
            error = json.loads(raw)["error"]
            raise ApiError(err.code, error.get("message", ""), error.get("details")) from None
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ApiError(err.code, raw[:300]) from None
    except (urllib.error.URLError, TimeoutError) as err:
        raise ApiError(0, f"connection failed: {err}") from None
