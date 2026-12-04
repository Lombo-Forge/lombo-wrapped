"""Settings, read once from environment variables (see .env.example).

Every setting has a LOMBO_WRAPPED_ prefix so it never collides with another container's variables.
A bad value stops the app at start-up with a message that names the variable.
"""

from dataclasses import dataclass
from urllib.parse import urlparse

PREFIX = "LOMBO_WRAPPED_"

# Every setting, so a test can keep .env.example in sync.
SETTINGS = (
    "JELLYFIN_URL",
    "JELLYFIN_API_KEY",
    "WEBHOOK_URL",
    "WEBHOOK_FORMAT",
    "SHOW_VIEWERS",
    "POST_HOUR",
    "POST_UNTIL_DAY",
    "STATE_FILE",
    "DRY_RUN",
    "INTERVAL_SECONDS",
)
FORMATS = ("discord", "generic")


class ConfigError(Exception):
    """A setting is missing or invalid. The message says which one and what to do."""


@dataclass(frozen=True)
class Config:
    jellyfin_url: str
    jellyfin_api_key: str
    webhook_url: str | None
    webhook_format: str
    show_viewers: bool
    post_hour: int
    post_until_day: int
    state_file: str
    dry_run: bool
    interval_seconds: int


def _truthy(value: str, name: str) -> bool:
    """Strict on/off: a typo such as DRY_RUN=treu is an error, never a silent 'off'."""
    word = value.strip().lower()
    if word in {"1", "true", "yes", "on"}:
        return True
    if word in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"{PREFIX}{name} must be true or false (got {value!r})")


def _number(value: str, name: str, low: int, high: int) -> int:
    try:
        n = int(value)
    except ValueError:
        raise ConfigError(f"{PREFIX}{name} must be a whole number (got {value!r})") from None
    if not low <= n <= high:
        raise ConfigError(f"{PREFIX}{name} must be from {low} to {high} (got {n})")
    return n


def from_env(env: dict[str, str]) -> Config:
    def get(name: str, default: str = "") -> str:
        return (env.get(PREFIX + name) or default).strip()

    url = get("JELLYFIN_URL").rstrip("/")
    if urlparse(url).scheme not in {"http", "https"} or not urlparse(url).netloc:
        raise ConfigError(f"{PREFIX}JELLYFIN_URL must be a full URL such as http://jellyfin:8096 (got {url!r})")

    key = get("JELLYFIN_API_KEY")
    if not key or key == "changeme":
        raise ConfigError(f"{PREFIX}JELLYFIN_API_KEY is not set. Create one in Jellyfin: Dashboard > API Keys.")

    webhook = get("WEBHOOK_URL") or None
    if webhook and (urlparse(webhook).scheme not in {"http", "https"} or not urlparse(webhook).netloc):
        raise ConfigError(f"{PREFIX}WEBHOOK_URL must start with http:// or https:// (or be empty)")

    fmt = get("WEBHOOK_FORMAT", "discord").lower()
    if fmt not in FORMATS:
        raise ConfigError(f"{PREFIX}WEBHOOK_FORMAT must be discord or generic (got {fmt!r})")

    state_file = get("STATE_FILE", "/data/state.json")

    return Config(
        jellyfin_url=url,
        jellyfin_api_key=key,
        webhook_url=webhook,
        webhook_format=fmt,
        show_viewers=_truthy(get("SHOW_VIEWERS", "true"), "SHOW_VIEWERS"),
        post_hour=_number(get("POST_HOUR", "10"), "POST_HOUR", 0, 23),
        post_until_day=_number(get("POST_UNTIL_DAY", "7"), "POST_UNTIL_DAY", 1, 28),
        state_file=state_file,
        # Safe by default: nothing is posted until the person sets DRY_RUN=false.
        dry_run=_truthy(get("DRY_RUN", "true"), "DRY_RUN"),
        interval_seconds=_number(get("INTERVAL_SECONDS", "3600"), "INTERVAL_SECONDS", 60, 86400),
    )
