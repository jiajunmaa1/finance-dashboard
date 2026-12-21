"""Small HTTP helper: retries with exponential backoff, secret redaction, stdlib only."""
from __future__ import annotations

import re
import time
import urllib.error
import urllib.request

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


class FetchError(RuntimeError):
    """Raised when a resource could not be downloaded after all retries."""


def redact(text: str) -> str:
    """Strip API keys / crumbs from URLs before they reach logs or status files."""
    return re.sub(r"(api_key|crumb)=[^&\s]+", r"\1=***", str(text))


def get(
    url: str,
    *,
    headers: dict | None = None,
    timeout: float = 60,
    retries: int = 3,
    backoff: float = 2.0,
    opener: urllib.request.OpenerDirector | None = None,
) -> bytes:
    hdrs = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    hdrs.update(headers or {})
    open_fn = opener.open if opener else urllib.request.urlopen
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            with open_fn(urllib.request.Request(url, headers=hdrs), timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code not in RETRYABLE_STATUS:
                break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last_error = exc
        if attempt < retries - 1:
            time.sleep(backoff * (2**attempt))
    raise FetchError(redact(f"{url} -> {last_error}"))
