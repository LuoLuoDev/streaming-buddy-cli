#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
streaming-buddy CLI — Universal cross-platform client.

Usage: python3 sb.py <command> [args...]
Zero external dependencies. Calls streaming-buddy HTTP API.

All output is one-line JSON to stdout. Errors go to stderr.
"""

from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

__version__ = "1.0.0"
__all__ = ["main"]

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# DEFAULT_ENDPOINT: Change this to deploy your own streaming-buddy server.
# See https://github.com/LuoLuoDev/riceflower for server setup.
DEFAULT_ENDPOINT = ""  # e.g. "https://your-server.com"
DEFAULT_TIMEOUT = 10
CONFIG_DIR = pathlib.Path.home() / ".config" / "streaming-buddy"
CONFIG_FILE = CONFIG_DIR / "config.json"
MAX_RETRIES = 1

# Available moods for the "mood" command
VALID_MOODS = frozenset({
    "exciting", "relaxing", "thoughtful",
    "scary", "romantic", "funny",
})

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mask_key(key: str) -> str:
    """Mask an API key: show first 4 and last 4 characters."""
    if not key:
        return "(not set)"
    if len(key) <= 8:
        return key[:2] + "****" + key[-2:]
    return key[:4] + "****" + key[-4:]


def _die(message: str, code: int = 1) -> None:
    """Print error JSON to stderr and exit."""
    payload = {"status": "error", "message": message}
    print(json.dumps(payload, ensure_ascii=False), file=sys.stderr)
    sys.exit(code)


def _ok(data=None) -> str:
    """Build a success JSON string."""
    payload = {"status": "ok"}
    if data is not None:
        payload["data"] = data
    return json.dumps(payload, ensure_ascii=False)


def _err(message: str) -> str:
    """Build an error JSON string."""
    return json.dumps(
        {"status": "error", "message": message},
        ensure_ascii=False,
    )


def _read_config_file() -> dict:
    """Read config.json, returning empty dict if not present."""
    if not CONFIG_FILE.is_file():
        return {}
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _write_config_file(config: dict) -> None:
    """Write config dict to config.json, creating parent dirs."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(CONFIG_FILE)
    os.chmod(CONFIG_FILE, 0o600)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


def load_config() -> dict:
    """Load configuration with priority order.

    1. STREAMING_BUDDY_API_ENDPOINT env var
    2. STREAMING_BUDDY_API_KEY env var
    3. ~/.config/streaming-buddy/config.json
    4. Hard-coded default endpoint
    """
    env_endpoint = os.environ.get("STREAMING_BUDDY_API_ENDPOINT", "").strip()
    env_api_key = os.environ.get("STREAMING_BUDDY_API_KEY", "").strip()

    file_cfg = _read_config_file()

    endpoint = env_endpoint or file_cfg.get("api_endpoint", "") or DEFAULT_ENDPOINT
    api_key = env_api_key or file_cfg.get("api_key", "")
    timeout_raw = file_cfg.get("timeout", DEFAULT_TIMEOUT)
    language = file_cfg.get("language", "zh")
    region = file_cfg.get("region", "CN")

    try:
        timeout = int(timeout_raw)
    except (TypeError, ValueError):
        timeout = DEFAULT_TIMEOUT
    if timeout < 1:
        timeout = DEFAULT_TIMEOUT

    return {
        "api_endpoint": endpoint.rstrip("/"),
        "api_key": api_key,
        "timeout": timeout,
        "language": language,
        "region": region,
    }


# ---------------------------------------------------------------------------
# API Client
# ---------------------------------------------------------------------------


class ApiClient:
    """Lightweight HTTP client for the streaming-buddy API.

    Features:
      - 10s timeout (configurable)
      - 1 automatic retry on 5xx / network errors
      - X-API-Key header (when configured)
      - 401 special handling: prints hint about configuring api_key
    """

    @staticmethod
    def _idna_encode(endpoint: str) -> str:
        """Convert internationalized domain name to Punycode (IDNA)."""
        parts = urllib.parse.urlsplit(endpoint)
        hostname = parts.hostname
        if hostname:
            try:
                hostname.encode("ascii")
            except UnicodeEncodeError:
                hostname = hostname.encode("idna").decode("ascii")
        netloc = hostname or ""
        if parts.port:
            netloc += f":{parts.port}"
        encoded = urllib.parse.urlunsplit(
            (parts.scheme, netloc, parts.path, parts.query, parts.fragment)
        )
        return encoded

    def __init__(self, endpoint: str, api_key: str = "", timeout: int = DEFAULT_TIMEOUT):
        self.endpoint = self._idna_encode(endpoint.rstrip("/"))
        self.api_key = api_key
        self.timeout = timeout

    # pylint: disable=too-many-branches
    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        """Issue an HTTP request and return parsed JSON dict.

        The returned dict always has a ``status`` key (``"ok"`` or ``"error"``).
        On success the raw server ``data`` payload is nested under ``data``.
        """
        url = f"{self.endpoint}{path}"
        data_bytes = None
        if body is not None:
            data_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")

        last_error = None
        for attempt in range(1 + MAX_RETRIES):
            try:
                req = urllib.request.Request(
                    url,
                    data=data_bytes,
                    method=method,
                )
                req.add_header("Content-Type", "application/json")
                req.add_header("Accept", "application/json")
                if self.api_key:
                    req.add_header("X-API-Key", self.api_key)

                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read().decode("utf-8")
                    parsed = json.loads(raw) if raw.strip() else {}

                # Server uses {"ok": true, "data": {...}} for success
                if parsed.get("ok"):
                    return {"status": "ok", "data": parsed.get("data", parsed)}
                # Server may return {"error": "..."} on HTTP 200
                if "error" in parsed:
                    return {"status": "error", "message": parsed["error"]}
                return {"status": "ok", "data": parsed}

            except urllib.error.HTTPError as exc:
                last_error = exc
                # Read the error body if possible
                try:
                    raw_body = exc.read().decode("utf-8")
                    server_msg = json.loads(raw_body)
                except Exception:  # pylint: disable=broad-except
                    server_msg = {}

                # 401 — special handling with user guidance
                if exc.code == 401:
                    msg = server_msg.get("error", "Authentication required")
                    msg += " Run 'sb.py config set api_key <your-key>' to configure your API key."
                    return {"status": "error", "message": msg}

                # Don't retry 4xx errors (except maybe 429, but we don't handle that)
                if 400 <= exc.code < 500:
                    return {
                        "status": "error",
                        "message": server_msg.get("error", f"HTTP {exc.code}"),
                    }

                # 5xx — will retry
            except urllib.error.URLError as exc:
                last_error = exc
                # Network-level error
            except (TimeoutError, OSError) as exc:
                last_error = exc
            except json.JSONDecodeError:
                return {"status": "error", "message": "Invalid response from server"}

        # All retries exhausted
        if isinstance(last_error, urllib.error.HTTPError):
            return {"status": "error", "message": f"Server error (HTTP {last_error.code})"}
        return {"status": "error", "message": "API server unreachable"}

    def get(self, path: str) -> dict:
        """Perform a GET request."""
        return self._request("GET", path)

    def post(self, path: str, body: dict | None = None) -> dict:
        """Perform a POST request."""
        return self._request("POST", path, body)

    def delete(self, path: str) -> dict:
        """Perform a DELETE request."""
        return self._request("DELETE", path)


# ---------------------------------------------------------------------------
# Command implementations
# ---------------------------------------------------------------------------


def cmd_status(client: ApiClient, _args: list[str]) -> str:
    """Aggregated status: watching + done + watchlist + stats + profile."""
    resp = client.get("/api/status")
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_search(client: ApiClient, args: list[str]) -> str:
    """Search TMDB for a title."""
    if not args:
        return _err("search requires a query string")
    query = " ".join(args).strip()
    if not query:
        return _err("search query must be 1-200 characters")
    if len(query) > 200:
        return _err("search query must be 1-200 characters")
    qs = urllib.parse.urlencode({"q": query})
    resp = client.get(f"/api/search?{qs}")
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_info(client: ApiClient, args: list[str]) -> str:
    """Get detailed info for a TMDB ID."""
    if not args:
        return _err("info requires a TMDB ID")
    try:
        tmdb_id = int(args[0])
    except ValueError:
        return _err("TMDB ID must be an integer")

    media_type = args[1] if len(args) > 1 else ""
    params = {}
    if media_type in ("movie", "tv"):
        params["type"] = media_type
    qs = urllib.parse.urlencode(params)
    path = f"/api/title/{tmdb_id}"
    if qs:
        path += f"?{qs}"
    resp = client.get(path)
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_watch(client: ApiClient, args: list[str]) -> str:
    """Start watching a title."""
    if not args:
        return _err("watch requires a TMDB ID")
    try:
        tmdb_id = int(args[0])
    except ValueError:
        return _err("TMDB ID must be an integer")

    service = args[1] if len(args) > 1 else ""
    body = {"status": "watching", "season": 1, "episode": 1}
    if service:
        body["service"] = service
    resp = client.post(f"/api/watch/{tmdb_id}/status", body)
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_progress(client: ApiClient, args: list[str]) -> str:
    """Update progress of current watching title."""
    if not args:
        return _err("progress requires a season/episode (e.g. S01E05)")
    progress = args[0].upper().strip()
    if not re.match(r'^S\d+E\d+$', progress):
        return _err("invalid progress format, use S01E05")
    resp = client.post("/api/watch/progress", {"progress": progress})
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_done(client: ApiClient, args: list[str]) -> str:
    """Mark a title as done.

    Two modes:
      done <TMDB_ID> [rating] — mark specific title
      done [rating]          — mark current watching title
    """
    tmdb_id = None
    rating = None

    if not args:
        # No args: get current watching
        pass
    elif len(args) == 1:
        try:
            val = int(args[0])
        except ValueError:
            return _err("arguments must be integers (TMDB ID or rating 1-5)")
        if 1 <= val <= 5:
            rating = val
        else:
            tmdb_id = val
    else:
        try:
            tmdb_id = int(args[0])
            rating = int(args[1])
        except ValueError:
            return _err("TMDB ID and rating must be integers")
        if not (1 <= rating <= 5):
            return _err("rating must be 1-5")

    if tmdb_id is None:
        # Fetch current watching
        resp = client.get("/api/watching")
        if resp.get("status") == "error":
            return json.dumps(resp, ensure_ascii=False)
        watching_list = resp.get("data", [])
        if not watching_list:
            return _err("nothing currently watching, provide a TMDB ID")
        if isinstance(watching_list, dict):
            # API may wrap in extra layer
            items = watching_list.get("data", watching_list)
            if isinstance(items, list):
                watching_list = items
        if isinstance(watching_list, list) and watching_list:
            tmdb_id = watching_list[0].get("tmdbId") or watching_list[0].get("tmdb_id")
        else:
            return _err("could not determine current watching TMDB ID, provide it explicitly")

    if tmdb_id is None:
        return _err("could not determine TMDB ID")

    body: dict = {}
    if rating is not None:
        body["rating"] = rating

    resp = client.post(f"/api/watch/{tmdb_id}/done", body if body else None)
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_like(client: ApiClient, args: list[str]) -> str:
    """Like a title (positive preference signal)."""
    if not args:
        # Like current watching — get it first
        resp = client.get("/api/watching")
        if resp.get("status") == "error":
            return json.dumps(resp, ensure_ascii=False)
        items = resp.get("data", [])
        if isinstance(items, dict):
            items = items.get("data", items)
        if isinstance(items, list) and items:
            tmdb_id = items[0].get("tmdbId") or items[0].get("tmdb_id")
            media_type = items[0].get("type", "tv")
        else:
            return _err("nothing currently watching, provide a TMDB ID")
        if tmdb_id is None:
            return _err("could not determine TMDB ID")
        body = {"tmdb_id": tmdb_id, "action": "like", "type": media_type, "weight": 1.0}
    else:
        try:
            tmdb_id = int(args[0])
        except ValueError:
            return _err("TMDB ID must be an integer")
        media_type = args[1] if len(args) > 1 else "tv"
        if media_type not in ("movie", "tv"):
            return _err("type must be 'movie' or 'tv'")
        body = {"tmdb_id": tmdb_id, "action": "like", "type": media_type, "weight": 1.0}

    resp = client.post("/api/preferences", body)
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_dislike(client: ApiClient, args: list[str]) -> str:
    """Dislike a title (negative preference signal)."""
    if not args:
        return _err("dislike requires a TMDB ID (unlike 'like', there is no default)")

    try:
        tmdb_id = int(args[0])
    except ValueError:
        return _err("TMDB ID must be an integer")

    media_type = args[1] if len(args) > 1 else "tv"
    if media_type not in ("movie", "tv"):
        return _err("type must be 'movie' or 'tv'")

    body = {"tmdb_id": tmdb_id, "action": "dislike", "type": media_type, "weight": -1.0}
    resp = client.post("/api/preferences", body)
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_suggest(client: ApiClient, args: list[str]) -> str:
    """Get smart recommendations."""
    params = {}
    if args:
        if args[0] in ("movie", "tv"):
            params["type"] = args[0]
        if len(args) > 1:
            params["service"] = args[1]
    qs = urllib.parse.urlencode(params)
    path = "/api/recommendations/generate/suggest"
    if qs:
        path += f"?{qs}"
    resp = client.get(path)
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_mood(client: ApiClient, args: list[str]) -> str:
    """Get mood-based recommendations."""
    if not args:
        return _err("mood requires a mood keyword (exciting/relaxing/thoughtful/scary/romantic/funny)")

    mood = args[0].lower()
    if mood not in VALID_MOODS:
        return _err(f"unknown mood '{mood}', try: {', '.join(sorted(VALID_MOODS))}")

    params = {"mood": mood}
    if len(args) > 1 and args[1] in ("movie", "tv"):
        params["type"] = args[1]
    qs = urllib.parse.urlencode(params)
    resp = client.get(f"/api/recommendations/generate/mood?{qs}")
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_surprise(client: ApiClient, _args: list[str]) -> str:
    """Get a random recommendation."""
    resp = client.get("/api/recommendations/generate/surprise")
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_why(client: ApiClient, args: list[str]) -> str:
    """Explain why a title was recommended."""
    if not args:
        return _err("why requires a TMDB ID")
    try:
        tmdb_id = int(args[0])
    except ValueError:
        return _err("TMDB ID must be an integer")

    media_type = args[1] if len(args) > 1 else "tv"
    if media_type not in ("movie", "tv"):
        return _err("type must be 'movie' or 'tv'")
    resp = client.get(f"/api/recommendations/generate/why/{tmdb_id}?type={media_type}")
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_refresh(client: ApiClient, _args: list[str]) -> str:
    """Refresh recommendations snapshot."""
    resp = client.post("/api/recommendations/refresh")
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_history(client: ApiClient, args: list[str]) -> str:
    """Get viewing history, optionally limited to N entries."""
    resp = client.get("/api/done")
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    data = resp.get("data", [])

    # Client-side truncation
    if args:
        try:
            limit = int(args[0])
        except ValueError:
            return _err("history limit must be an integer")
        if isinstance(data, list):
            data = data[:limit]

    return _ok(data)


def cmd_profile(client: ApiClient, _args: list[str]) -> str:
    """Get viewing profile/taste summary."""
    resp = client.get("/api/profile_summary")
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_stats(client: ApiClient, _args: list[str]) -> str:
    """Get viewing statistics."""
    resp = client.get("/api/stats")
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_delete(client: ApiClient, args: list[str]) -> str:
    """Delete a watch entry."""
    if not args:
        return _err("delete requires a TMDB ID")
    try:
        tmdb_id = int(args[0])
    except ValueError:
        return _err("TMDB ID must be an integer")
    resp = client.delete(f"/api/watch/{tmdb_id}")
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_watchlist(client: ApiClient, args: list[str]) -> str:
    """Manage watchlist: list, add <ID>, remove <ID>."""
    if not args:
        return _err("watchlist requires a sub-command: list, add, or remove")

    sub = args[0].lower()
    if sub == "list":
        resp = client.get("/api/watchlist")
        if resp.get("status") == "error":
            return json.dumps(resp, ensure_ascii=False)
        return _ok(resp.get("data"))

    if sub in ("add", "remove"):
        if len(args) < 2:
            return _err(f"watchlist {sub} requires a TMDB ID")
        try:
            tmdb_id = int(args[1])
        except ValueError:
            return _err("TMDB ID must be an integer")
        if sub == "add":
            media_type = args[2] if len(args) > 2 else "tv"
            if media_type not in ("movie", "tv"):
                return _err("type must be 'movie' or 'tv'")
            resp = client.post(f"/api/watchlist/{tmdb_id}?type={media_type}")
        else:
            resp = client.delete(f"/api/watchlist/{tmdb_id}")
        if resp.get("status") == "error":
            return json.dumps(resp, ensure_ascii=False)
        return _ok(resp.get("data"))

    return _err(f"unknown watchlist sub-command: {sub}")


def cmd_services(client: ApiClient, args: list[str]) -> str:
    """Manage streaming services: list, add <name>, remove <name>."""
    if not args:
        return _err("services requires a sub-command: list, add, or remove")

    sub = args[0].lower()
    if sub == "list":
        resp = client.get("/api/services")
        if resp.get("status") == "error":
            return json.dumps(resp, ensure_ascii=False)
        return _ok(resp.get("data"))

    if sub in ("add", "remove"):
        if len(args) < 2:
            return _err(f"services {sub} requires a service name")
        name = args[1].lower()
        resp = client.post("/api/services", {"name": name, "action": sub})
        if resp.get("status") == "error":
            return json.dumps(resp, ensure_ascii=False)
        return _ok(resp.get("data"))

    return _err(f"unknown services sub-command: {sub}")


def cmd_lang(client: ApiClient, args: list[str]) -> str:
    """Get or set language preference."""
    if not args:
        resp = client.get("/api/config/lang")
        if resp.get("status") == "error":
            return json.dumps(resp, ensure_ascii=False)
        return _ok(resp.get("data"))

    lang = args[0].lower()
    if lang not in ("zh", "en"):
        return _err("language must be 'zh' or 'en'")

    # Also update local config
    cfg = _read_config_file()
    cfg["language"] = lang
    _write_config_file(cfg)

    resp = client.post("/api/config/lang", {"lang": lang})
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_setup(client: ApiClient, _args: list[str]) -> str:
    """Run first-time setup flow."""
    # GET setup status
    status_resp = client.get("/api/setup")
    if status_resp.get("status") == "error":
        return json.dumps(status_resp, ensure_ascii=False)

    status_data = status_resp.get("data", {})
    already_configured = status_data.get("configured", False)

    if already_configured:
        return _ok({"status": "already configured", "details": status_data})

    # Not yet configured — tell user how to complete
    return _ok({
        "status": "not configured",
        "available_platforms": status_data.get("platforms", []),
        "current_language": status_data.get("language", "zh"),
        "hint": (
            "To complete setup, run: "
            "sb.py setup-complete <lang> <service1> <service2> ...\n"
            "Example: sb.py setup-complete zh netflix disney+"
        ),
    })


def cmd_setup_complete(client: ApiClient, args: list[str]) -> str:
    """Complete first-time setup with language and services."""
    if not args:
        return _err("setup-complete requires a language (zh/en) and at least one service name")

    language = args[0].lower()
    if language not in ("zh", "en"):
        return _err("language must be 'zh' or 'en'")

    services = args[1:]
    if not services:
        return _err("setup-complete requires at least one service name")

    body = {"services": services, "language": language}
    resp = client.post("/api/setup", body)
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_cleanup(client: ApiClient, args: list[str]) -> str:
    """Clean up orphan title cache entries."""
    dry_run = "--dry-run" in args
    body = {"dry_run": dry_run}
    resp = client.post("/api/cleanup", body)
    if resp.get("status") == "error":
        return json.dumps(resp, ensure_ascii=False)
    return _ok(resp.get("data"))


def cmd_export(_client: ApiClient, _args: list[str]) -> str:
    """Output local configuration diagnostics."""
    cfg = load_config()

    diagnostics = {
        "api_endpoint": cfg["api_endpoint"],
        "api_key_configured": bool(cfg["api_key"]),
        "api_key_masked": _mask_key(cfg["api_key"]),
        "config_file": str(CONFIG_FILE),
        "config_file_exists": CONFIG_FILE.is_file(),
        "env_endpoint_set": bool(os.environ.get("STREAMING_BUDDY_API_ENDPOINT")),
        "env_api_key_set": bool(os.environ.get("STREAMING_BUDDY_API_KEY")),
        "timeout": cfg["timeout"],
        "language": cfg["language"],
        "region": cfg["region"],
        "version": __version__,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }

    return _ok(diagnostics)


def cmd_config(client: ApiClient, args: list[str]) -> str:
    """Show or update local configuration.

    Usage:
      config              — show current config
      config set <k> <v>  — set a config key
    """
    if not args:
        # Display current config
        cfg = load_config()
        return _ok({
            "api_endpoint": cfg["api_endpoint"],
            "api_key": _mask_key(cfg["api_key"]),
            "timeout": cfg["timeout"],
            "language": cfg["language"],
            "region": cfg["region"],
            "config_file": str(CONFIG_FILE),
        })

    if args[0] == "set":
        if len(args) < 3:
            return _err("config set requires a key and value")

        key = args[1]
        value = args[2]

        valid_keys = frozenset({
            "api_endpoint", "api_key", "timeout",
            "language", "region", "api_key_enabled",
        })
        if key not in valid_keys:
            return _err(f"unknown config key '{key}', valid keys: {', '.join(sorted(valid_keys))}")

        # Update local config
        cfg = _read_config_file()
        if key == "timeout":
            try:
                cfg[key] = int(value)
            except ValueError:
                return _err("timeout must be an integer")
        else:
            cfg[key] = value
        _write_config_file(cfg)

        # Sync to remote where applicable
        remote_results = {}
        if key == "language":
            resp = client.post("/api/config/lang", {"lang": value})
            remote_results["lang_sync"] = resp
        elif key == "region":
            # Region is synced via lang endpoint as well
            resp = client.post("/api/config/lang", {"lang": cfg.get("language", "zh"), "region": value})
            remote_results["region_sync"] = resp
        elif key == "api_key_enabled":
            # Requires X-Admin-Password — ask user to provide
            remote_results["api_key_enabled"] = {
                "status": "pending",
                "hint": (
                    "To enable API key on the server, run: "
                    "curl -X POST {endpoint}/api/config "
                    "-H 'Content-Type: application/json' "
                    "-H 'X-Admin-Password: <your-admin-password>' "
                    "-d '{{\"key\": \"api_key_enabled\", \"value\": \"{value}\"}}'"
                ).format(endpoint=cfg.get("api_endpoint", DEFAULT_ENDPOINT), value=value),
            }

        return _ok({
            "local_config": key,
            "value": value if key != "api_key" else _mask_key(value),
            "remote_sync": remote_results if remote_results else "none",
        })

    return _err(f"unknown config sub-command: {args[0]}")


def cmd_help(_client: ApiClient, _args: list[str]) -> str:
    """Print help for all commands."""
    help_text = {
        "name": "streaming-buddy CLI",
        "version": __version__,
        "usage": "python3 sb.py <command> [args...]",
        "commands": {
            # Read-only
            "status": "Aggregated watching status",
            "search <query>": "Search TMDB (query 1-200 chars)",
            "info <TMDB_ID> [type]": "Title details (type: movie/tv)",
            "history [N]": "Viewing history, optionally truncated",
            "profile": "Viewing taste profile",
            "stats": "Viewing statistics",
            # Write
            "watch <TMDB_ID> [service]": "Start watching a title",
            "progress <SxxExx>": "Update progress (e.g. S01E05)",
            "done [TMDB_ID] [rating]": "Mark as done (1-5 rating)",
            "like [TMDB_ID] [type]": "Like a title",
            "dislike <TMDB_ID> [type]": "Dislike a title",
            "delete <TMDB_ID>": "Delete watch entry",
            # Recommendations
            "suggest [type] [service]": "Smart recommendations",
            "mood <mood> [type]": "Mood-based recommendations",
            "surprise": "Random recommendation",
            "why <TMDB_ID> [type]": "Explain why recommended",
            "refresh": "Refresh recommendations",
            # Config/Management
            "setup": "View setup status or get guidance",
            "setup-complete <lang> <svc...>": "Complete first-time setup",
            "cleanup [--dry-run]": "Clean orphan title cache",
            "export": "Configuration diagnostics",
            "watchlist list|add|remove [ID]": "Manage watchlist",
            "services list|add|remove [name]": "Manage streaming services",
            "lang [zh|en]": "Get or set language",
            "config": "Show current config",
            "config set <key> <value>": "Set config key",
            # Meta
            "help": "This help",
            "version": "Show version",
        },
        "moods": sorted(VALID_MOODS),
        "config_keys": sorted(["api_endpoint", "api_key", "timeout", "language", "region"]),
        "env_vars": ["STREAMING_BUDDY_API_ENDPOINT", "STREAMING_BUDDY_API_KEY"],
        "config_file": str(CONFIG_FILE),
    }
    return _ok(help_text)


def cmd_version(_client: ApiClient, _args: list[str]) -> str:
    """Print version."""
    return _ok({"version": __version__, "name": "streaming-buddy-cli"})


# ---------------------------------------------------------------------------
# Command dispatch
# ---------------------------------------------------------------------------

DISPATCH: dict[str, callable] = {
    "status": cmd_status,
    "search": cmd_search,
    "info": cmd_info,
    "watch": cmd_watch,
    "progress": cmd_progress,
    "done": cmd_done,
    "like": cmd_like,
    "dislike": cmd_dislike,
    "suggest": cmd_suggest,
    "mood": cmd_mood,
    "surprise": cmd_surprise,
    "why": cmd_why,
    "refresh": cmd_refresh,
    "history": cmd_history,
    "profile": cmd_profile,
    "stats": cmd_stats,
    "delete": cmd_delete,
    "watchlist": cmd_watchlist,
    "services": cmd_services,
    "lang": cmd_lang,
    "setup": cmd_setup,
    "setup-complete": cmd_setup_complete,
    "cleanup": cmd_cleanup,
    "export": cmd_export,
    "config": cmd_config,
    "help": cmd_help,
    "version": cmd_version,
}


def main(argv: list[str] | None = None) -> None:
    """Entry point — parse args, load config, dispatch command, print result."""
    if argv is None:
        argv = sys.argv[1:]

    if not argv:
        print(cmd_help(None, []))  # type: ignore[arg-type]
        return

    command = argv[0].lower()
    args = argv[1:]

    if command not in DISPATCH:
        print(_err(f"unknown command '{command}'. Run 'sb.py help' for available commands."))
        sys.exit(1)

    # Load config and create API client
    cfg = load_config()
    client = ApiClient(
        endpoint=cfg["api_endpoint"],
        api_key=cfg["api_key"],
        timeout=cfg["timeout"],
    )

    # Dispatch
    try:
        result = DISPATCH[command](client, args)
        print(result)
    except Exception as exc:  # pylint: disable=broad-except
        print(_err(f"unexpected error: {exc}"), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
