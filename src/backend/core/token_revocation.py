"""
JWT token revocation (logout invalidation) support.

HealthCentral uses short-lived JWTs for API authentication. By default JWTs are
stateless, so logging out would not invalidate an already-issued token.

This module provides a lightweight local-first revocation list keyed by token
`jti` claim. Entries are persisted to disk so revocations survive backend restarts.

It also holds one session generation per profile (LOCK-REVOKE-ALL): a session token
carries the generation it was minted under, and lock and logout raise it, which ends
every session of that profile at once.

Fail closed: generations are only meaningful inside one `epoch`, a random id stored
in the file. A file that is missing, unreadable, not ours, or has no epoch gets a
new epoch at load, so every token minted before that is refused and users sign in
again. A missing file needs no special case: on a first run there are no earlier
tokens to refuse. A save that fails deletes the file, so a restart cannot load an
older copy in which an ended session is still current.
"""

from __future__ import annotations

import json
import logging
import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RevokedToken:
    """A revoked JWT token identifier."""

    jti: str
    exp: int  # unix timestamp (seconds)


class TokenRevocationList:
    """
    Persistent revocation list for JWT `jti`s, plus per-profile session generations.

    Storage format:
    {
      "schema_version": 1,
      "epoch": "<random id; a new one refuses every earlier session token>",
      "revoked": [{"jti": "...", "exp": 123}, ...],
      "profile_generations": {"<profile id>": 2, ...}
    }
    """

    _SCHEMA_VERSION = 1

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._loaded = False
        self._revoked: dict[str, int] = {}
        # profile id -> session generation (LOCK-REVOKE-ALL). A session token carries
        # the generation it was minted under; lock and logout raise it.
        self._generations: dict[str, int] = {}
        self._epoch = ""

    def _now_ts(self) -> int:
        return int(datetime.now(timezone.utc).timestamp())

    def _load_if_needed(self) -> None:
        if self._loaded:
            return

        self._loaded = True
        if not self._read_file():
            # Missing, unreadable, not ours or without an epoch: nothing in it can be
            # trusted, so start a new epoch. Every earlier session token is refused.
            self._revoked = {}
            self._generations = {}
            self._epoch = secrets.token_urlsafe(8)
            self._save()

    def _read_file(self) -> bool:
        """Load the file. False when it cannot be trusted as this install's state."""
        if not self._path.exists():
            return False

        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning(f"Failed to read token revocation list at {self._path}: {e}")
            return False

        if not isinstance(data, dict) or data.get("schema_version") != self._SCHEMA_VERSION:
            logger.warning(f"Token revocation list schema mismatch at {self._path}")
            return False

        epoch = data.get("epoch")
        generations = data.get("profile_generations", {})
        revoked = data.get("revoked", [])
        if (
            not isinstance(epoch, str)
            or not epoch
            or not isinstance(generations, dict)
            or not isinstance(revoked, list)
        ):
            logger.warning(f"Token revocation list at {self._path} is incomplete")
            return False

        self._epoch = epoch
        self._generations = {
            k: v for k, v in generations.items() if isinstance(k, str) and isinstance(v, int)
        }
        for entry in revoked:
            if not isinstance(entry, dict):
                continue
            jti = entry.get("jti")
            exp = entry.get("exp")
            if isinstance(jti, str) and isinstance(exp, int):
                self._revoked[jti] = exp

        self._prune_expired(now_ts=self._now_ts())
        return True

    def _save(self) -> None:
        """Persist; if that fails, delete the file so a restart starts a new epoch
        instead of loading an older copy in which an ended session is still current."""
        try:
            self._persist()
        except Exception as e:
            logger.warning(f"Failed to persist revoked token list at {self._path}: {e}")
            try:
                self._path.unlink(missing_ok=True)
            except OSError as unlink_error:
                logger.error(
                    f"Could not remove the stale token revocation list at {self._path}: "
                    f"{unlink_error}. Ended sessions may be accepted again after a restart."
                )

    def _prune_expired(self, now_ts: int) -> None:
        expired = [jti for jti, exp in self._revoked.items() if exp <= now_ts]
        for jti in expired:
            self._revoked.pop(jti, None)

    def _persist(self) -> None:
        payload = {
            "schema_version": self._SCHEMA_VERSION,
            "epoch": self._epoch,
            "revoked": [{"jti": jti, "exp": exp} for jti, exp in self._revoked.items()],
            "profile_generations": self._generations,
        }

        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._path.with_suffix(self._path.suffix + ".tmp")

        tmp_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        tmp_path.replace(self._path)

    def is_revoked(self, jti: str) -> bool:
        """Return True if `jti` is revoked (and not expired)."""
        with self._lock:
            self._load_if_needed()
            now_ts = self._now_ts()
            self._prune_expired(now_ts=now_ts)
            return jti in self._revoked

    def revoke(self, jti: str, exp: int) -> None:
        """
        Revoke a token until its expiration.

        Args:
            jti: Token identifier claim
            exp: Token expiration unix timestamp (seconds)
        """
        with self._lock:
            self._load_if_needed()
            self._revoked[jti] = exp
            self._prune_expired(now_ts=self._now_ts())
            self._save()

    def profile_generation(self, profile_id: str) -> str:
        """The value a session token of this profile must carry: `<epoch>:<generation>`."""
        with self._lock:
            self._load_if_needed()
            return f"{self._epoch}:{self._generations.get(profile_id, 0)}"

    def end_profile_sessions(self, profile_id: str) -> None:
        """Raise the profile's session generation: every token minted before now stops verifying."""
        with self._lock:
            self._load_if_needed()
            self._generations[profile_id] = self._generations.get(profile_id, 0) + 1
            self._save()
