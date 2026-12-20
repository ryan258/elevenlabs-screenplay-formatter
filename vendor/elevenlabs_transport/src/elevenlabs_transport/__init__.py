"""Stateless ElevenLabs HTTP transport; no environment, UI, or file ownership."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Iterable, Mapping, Optional, Tuple

__all__ = ["RequestError", "request_bytes", "request_json", "list_voice_records"]
RETRYABLE = frozenset({408, 429, 500, 502, 503, 504})


class RequestError(RuntimeError):
    """Provider or transport failure, with a machine-readable HTTP status."""
    def __init__(self, message: str, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.status = status


def _message(status: int) -> str:
    descriptions = {
        400: "invalid request", 401: "API key rejected", 403: "forbidden",
        404: "not found", 408: "request timeout", 422: "request rejected", 429: "rate limit or quota reached",
    }
    return f"ElevenLabs {status}: {descriptions.get(status, 'provider request failed')}"


def _reason(body: bytes, secrets: Iterable[str]) -> str:
    """Short single-line provider reason from a JSON error body, or "" if there is none.

    ElevenLabs reports causes as detail.message or a detail list of {msg}. Non-JSON bodies are
    dropped whole, and any request header value is masked so a credential can never be echoed.
    """
    try:
        detail = json.loads(body.decode("utf-8", "replace"))
    except ValueError:
        return ""
    detail = detail.get("detail", detail) if isinstance(detail, dict) else detail
    if isinstance(detail, dict):
        detail = detail.get("message") or detail.get("status")
    elif isinstance(detail, list):
        detail = "; ".join(str(row.get("msg")) for row in detail if isinstance(row, dict) and row.get("msg"))
    if not isinstance(detail, str):
        return ""
    text = " ".join(detail.split())
    for secret in secrets:
        if secret:
            text = text.replace(secret, "***")
    return text[:200]


def request_bytes(method: str, url: str, *, headers: Mapping[str, str],
                  body: Optional[bytes] = None, timeout: float = 30,
                  max_retries: int = 0, backoff_cap: float = 5,
                  opener: Optional[Callable[..., Any]] = None,
                  sleep: Optional[Callable[[float], None]] = None) -> Tuple[bytes, dict[str, str]]:
    """Return exact response bytes and lowercase headers; retry one request only.

    Callers retain audio-format and job-resumption policy. Status codes, rather
    than matching error prose, determine retries. Exception messages carry at most a
    short sanitized provider reason (see `_reason`); never credentials or raw bodies.
    """
    if not 0 <= max_retries <= 8 or timeout <= 0 or backoff_cap < 0:
        raise ValueError("Invalid timeout or retry budget")
    send = opener or urllib.request.urlopen
    pause = sleep or time.sleep
    request = urllib.request.Request(url, data=body, headers=dict(headers), method=method)
    for attempt in range(max_retries + 1):
        try:
            with send(request, timeout=timeout) as response:
                return response.read(), {key.lower(): value for key, value in response.headers.items()}
        except urllib.error.HTTPError as error:
            status = error.code
            try:
                reason = _reason(error.read(), [v for _, v in request.header_items()])
            except OSError:
                reason = ""
            error.close()
            if status not in RETRYABLE or attempt == max_retries:
                raise RequestError(_message(status) + (f" ({reason})" if reason else ""), status) from None
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            if attempt == max_retries:
                raise RequestError(f"ElevenLabs network request failed ({type(error).__name__})") from None
        pause(min(backoff_cap, 2 ** attempt))
    raise AssertionError("unreachable")


def request_json(method: str, url: str, **kwargs: Any) -> Any:
    data, _ = request_bytes(method, url, **kwargs)
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RequestError("ElevenLabs returned invalid JSON") from None


def list_voice_records(base_url: str, api_key: str, *, paginated: bool = False,
                       timeout: float = 30, **kwargs: Any) -> list[dict[str, Any]]:
    """Return provider voice records, supporting both existing v1 and v2 callers."""
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    token = ""
    while True:
        path = "/v2/voices?page_size=100" if paginated else "/v1/voices"
        if token:
            path += "&next_page_token=" + urllib.parse.quote(token, safe="")
        data = request_json("GET", base_url.rstrip("/") + path,
                            headers={"xi-api-key": api_key}, timeout=timeout, **kwargs)
        if not isinstance(data, dict) or not isinstance(data.get("voices"), list):
            raise RequestError("ElevenLabs returned an invalid voice list")
        records.extend(row for row in data["voices"] if isinstance(row, dict))
        if not paginated or not data.get("has_more"):
            return records
        next_token = data.get("next_page_token")
        if not isinstance(next_token, str) or not next_token or next_token in seen or len(seen) >= 1000:
            raise RequestError("ElevenLabs voice pagination did not advance")
        token = next_token
        seen.add(token)
