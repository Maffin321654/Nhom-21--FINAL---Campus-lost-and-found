import time

import httpx

# Nhớ trong bộ nhớ của chương trình này. Không ghi sổ.
_failures = {}
_open_until = {}


def reset() -> None:
    _failures.clear()
    _open_until.clear()


def call(name, send, tries=3, pause=0.3, fail_limit=3, rest_seconds=15):
    """Nhắn sang chương trình khác.

    Không trả lời thì thử lại. Hỏng liên tiếp thì nghỉ một lát, không gọi dồn.
    Đã có câu trả lời, kể cả 404 hay 409, thì không thử lại.
    """
    now = time.monotonic()
    if _open_until.get(name, 0) > now:
        raise httpx.ConnectError(f"{name} is resting after repeated failures")
    last_error = None
    for attempt in range(tries):
        try:
            response = send()
        except httpx.RequestError as exc:
            last_error = exc
        else:
            if response.status_code < 500:
                _failures[name] = 0
                return response
            last_error = httpx.ConnectError(f"{name} answered {response.status_code}")
        if attempt < tries - 1 and pause:
            time.sleep(pause)
    count = _failures.get(name, 0) + 1
    if count >= fail_limit:
        _open_until[name] = time.monotonic() + rest_seconds
        _failures[name] = 0
    else:
        _failures[name] = count
    if last_error is None:
        raise httpx.ConnectError(f"{name} did not answer")
    raise last_error
