"""Posts a JSON body to the webhook. What the body looks like (Discord embed or generic) is decided in core.py.
No service is built in and no URL is ever hard-coded."""

import json
import urllib.error
import urllib.request
from typing import Any


class NotifyError(Exception):
    """The webhook did not accept the message."""


def send(url: str, body: dict[str, Any], timeout: float = 15) -> None:
    # Discord answers 403 to urllib's default User-Agent, so send our own.
    # S310 is silenced here and below: config.py only accepts http(s) URLs.
    req = urllib.request.Request(  # noqa: S310
        url,
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "lombo-wrapped"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout):  # noqa: S310
            pass
    except urllib.error.HTTPError as e:
        e.close()
        raise NotifyError(f"webhook failed: HTTP {e.code}") from e
    except (urllib.error.URLError, OSError) as e:
        raise NotifyError(f"webhook failed: {e}") from e
