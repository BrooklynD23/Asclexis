"""HC-SMP — state machine over the profile and session lifecycle (AGU-SM-PROFILE).

A Hypothesis rule-based state machine drives two real profiles through create, login,
lock, logout, unlock, recovery-code reissue, backup, restore and delete. Every request
goes over HTTP (`route_client`, real token check, no auth override) against a real
file-backed master DB and two real SQLCipher vaults in a temp data directory.

After every transition it asserts:

* the other profile's vault, sealed keys and backups are byte-identical (SHA-256 of
  every file, not existence), its master row is unchanged and its audit rows are intact;
* the transition committed exactly the audit rows in `AUDIT` (read back from the table);
* every token that was locked, logged out or deleted is refused with 401: on every
  authenticated route of both routers in the step it dies, and on one route per router
  in every later step, and the refused requests wrote nothing;
* a valid token aimed at the other profile's id or backup id is refused (403 / 404);
* a deleted profile leaves no file and no master row, only one anonymous tombstone.

Lock and logout end every session of the profile: a second valid token of the same
profile is dead from then on, and stays dead after the next unlock (owner ruling
2026-12-10, LOCK-REVOKE-ALL; `test_hc_smp_002` pins the same thing without Hypothesis).
Restore closes the vault but ends no session.

The model follows the product in one place a reader might expect otherwise: two
transitions write two audit rows, not one (see `AUDIT`).

Would NOT notice: patient rows leaking between vaults (the vaults hold schema only, so
isolation is judged on bytes and on the plaintext master copy inside a backup); a route
that accepts a dead token only some steps after its death, other than the two swept each
step; wrong-password and rate-limit paths; token expiry; the recover and change-password
routes (other than the sessions they end, `test_hc_smp_006`); deleted bytes left in freed SQLite pages; bcrypt at product cost (this test
runs it at minimum cost for runtime; key sealing and SQLCipher are at product settings).
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from unittest import mock

import pytest
from fastapi import APIRouter
from fastapi.routing import APIRoute
from hypothesis import HealthCheck, settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    rule,
    run_state_machine_as_test,
)
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session as SyncSession
from sqlalchemy.pool import NullPool

import api.backup as backup_api
import api.feedback as feedback_api
import api.profiles as profiles_api
import core.database as core_database
import core.security as core_security
import core.sqlcipher_driver as sqlcipher_driver
from core.config import settings as app_settings
from core.database import Base
from core.profile_database import get_profile_db_manager
from core.token_revocation import TokenRevocationList
from models import BackupSchedule, Profile
from scripts.backup import MASTER_DB_NAME
from tests.support.master_db import MasterDb, audit_rows, use_master
from tests.support.routes import route_client

PASSWORD = "Testing123!"
SQLITE_PLAINTEXT_HEADER = b"SQLite format 3\x00"
SLOTS = ("a", "b")

# Unauthenticated by design: the profile picker, sign-up, the two password entry points
# and recovery. Every other route of both routers must refuse a dead token.
PUBLIC_ROUTES = {
    ("GET", "/profiles/"),
    ("POST", "/profiles/"),
    ("POST", "/profiles/login"),
    ("POST", "/profiles/{profile_id}/unlock"),
    ("POST", "/profiles/{profile_id}/recover"),
}

STILL_DEAD_ROUTES = (("GET", "/profiles/me"), ("GET", "/backup/"))

# The audit rows one successful transition commits, as (event_type, details status).
# Plan §V says "exactly one audit row" per transition. Two transitions write two by
# design and are pinned as such: create also issues the first recovery code
# (SEC-RECOV-001), and restore commits a started/completed intent pair (AUDIT-ORDER D).
AUDIT = {
    "create": [("profile.create", None), ("profile.recovery_code_generated", None)],
    "login": [("profile.login", None)],
    "lock": [("profile.lock", None)],
    "logout": [("profile.logout", None)],
    "unlock": [("profile.unlock", None)],
    "reissue": [("profile.recovery_code_generated", None)],
    "backup": [("backup.create", None)],
    "restore": [("backup.restore", "completed"), ("backup.restore", "started")],
}

# Filled by the machine, read by the test: a bounded, derandomized run that never
# reached delete or restore would pass while checking nothing about them.
SEEN: Counter = Counter()


# The two-profile starting state, built once by the first example (see `two_profiles`).
_TEMPLATE: dict = {}


def _require_sqlcipher() -> None:
    """No skip: without sqlcipher3 the vaults would be plain SQLite and prove nothing."""
    if not sqlcipher_driver.is_sqlcipher_available():
        pytest.fail(
            "AGU-SM-PROFILE needs real SQLCipher vaults, but sqlcipher3 is not importable. "
            "Install it from requirements.txt (sqlcipher3-binary; sqlcipher3 on Windows). "
            "Do not turn this into a skip.",
            pytrace=False,
        )


def _tree(root: Path) -> dict[str, str]:
    """Relative path -> SHA-256 for every file under `root`."""
    if not root.exists():
        return {}
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _room_for_a_token(slot: "Slot") -> bool:
    """Two valid tokens per profile is enough to have a sibling session; more only
    lengthens the per-step token checks."""
    return len(slot.live) < 2


@dataclass
class Slot:
    pid: str
    name: str
    live: list[str] = field(default_factory=list)  # tokens the model expects to work
    open: bool = True  # the vault connection is open
    backups: list[str] = field(default_factory=list)


class ProfileLifecycle(RuleBasedStateMachine):
    def __init__(self) -> None:
        super().__init__()
        _require_sqlcipher()
        self._stack = ExitStack()
        self.root = Path(tempfile.mkdtemp(prefix="hc-smp-"))
        self._stack.callback(shutil.rmtree, self.root, ignore_errors=True)

        patch = lambda *a, **kw: self._stack.enter_context(mock.patch.object(*a, **kw))  # noqa: E731
        patch(type(app_settings), "app_data_path", property(lambda _self: self.root))
        patch(app_settings, "database_encryption_required", True)
        # Runtime only: bcrypt at its minimum cost (it is a quarter second per password
        # check otherwise). Key sealing (PBKDF2) and SQLCipher run at product settings.
        patch(core_security, "PASSWORD_HASH_ROUNDS", 4)
        patch(core_security, "_jwt_secret_cache", "hc-smp-secret-" + "x" * 32)
        patch(
            core_security,
            "_jwt_revocation_list",
            TokenRevocationList(self.root / ".jwt_revoked_tokens.json"),
        )
        patch(feedback_api, "_DEFAULT_EXPORT_DIR", self.root / "rl_exports")

        # The master DB sits where the backup script looks for it, so backup and
        # restore copy and re-apply real master rows.
        path = self.root / MASTER_DB_NAME
        engine = create_engine(f"sqlite:///{path}", poolclass=NullPool)
        Base.metadata.create_all(engine)
        engine.dispose()
        self.master = MasterDb(
            path=path,
            maker=async_sessionmaker(
                create_async_engine(f"sqlite+aiosqlite:///{path}", poolclass=NullPool),
                expire_on_commit=False,
            ),
        )
        # GATE-12: code that opens its own master session (the 403 denial audit).
        patch(core_database, "async_session_maker", self.master.maker)

        for limiter in (profiles_api.auth_rate_limiter, profiles_api.recovery_rate_limiter):
            self._stack.enter_context(mock.patch.dict(limiter._attempts, clear=True))

        router = APIRouter()
        router.include_router(profiles_api.router, prefix="/profiles")
        router.include_router(backup_api.router, prefix="/backup")
        # One client for the whole example: every vault engine lives on its event loop.
        self.client = self._stack.enter_context(route_client(router, "", real_auth=True))
        use_master(self.client, self.master)
        self._stack.callback(
            lambda: self.client.portal.call(get_profile_db_manager().close_all)
        )
        self.protected = sorted(
            (method, prefix + route.path)
            for prefix, source in (("/profiles", profiles_api.router), ("/backup", backup_api.router))
            for route in source.routes
            if isinstance(route, APIRoute)
            for method in route.methods
            if (method, prefix + route.path) not in PUBLIC_ROUTES
        )
        # 8 profile routes and 8 backup routes today; an empty list would check nothing.
        assert len(self.protected) >= 16, self.protected
        assert set(STILL_DEAD_ROUTES) <= set(self.protected)

        self.slots: dict[str, Optional[Slot]] = {s: None for s in SLOTS}
        self.dead: list[tuple[str, str, str]] = []  # (token, profile id, a backup id)
        self.swept: set[str] = set()  # dead tokens already tried on every route
        self.created = 0

    def teardown(self) -> None:
        self._stack.close()

    # ------------------------------------------------------------------ evidence

    def _row(self, pid: str) -> Optional[dict]:
        with SyncSession(self.master.sync_engine()) as session:
            row = session.get(Profile, pid)
            if row is None:
                return None
            return {c.name: getattr(row, c.name) for c in Profile.__table__.columns}

    def _bytes(self, pid: str) -> dict:
        return {
            "vault": _tree(self.root / "vaults" / pid),
            "backups": _tree(self.root / "backups" / pid),
        }

    def _evidence(self, slot: Slot) -> dict:
        evidence = self._bytes(slot.pid)
        evidence["row"] = self._row(slot.pid)
        evidence["audit"] = sorted(r.id for r in audit_rows(self.master) if r.profile_id == slot.pid)
        evidence["open"] = get_profile_db_manager().is_profile_connected(slot.pid)
        return evidence

    def _others(self, actor: Optional[Slot]) -> list[Slot]:
        return [s for s in self.slots.values() if s is not None and s is not actor]

    def _transition(self, name: str, actor: Optional[Slot], call, status: int):
        """Run one request; check its status, its audit rows and the bystanders."""
        others = [(s, self._evidence(s)) for s in self._others(actor)]
        for slot, evidence in others:
            # Guard against a vacuous comparison: the hashes must cover the real files.
            assert {"vault.db", "key.bin", "key.method"} <= set(evidence["vault"]), evidence
            assert {f"{b}/manifest.json" for b in slot.backups} <= set(evidence["backups"]), evidence
        before = {r.id: r for r in audit_rows(self.master)}

        response = call()
        assert response.status_code == status, (name, response.status_code, response.text)

        after = audit_rows(self.master)
        new = [r for r in after if r.id not in before]
        gone = [r for r in before.values() if r.id not in {a.id for a in after}]
        for slot, evidence in others:
            assert self._evidence(slot) == evidence, (
                f"{name} on another profile changed profile {slot.pid}"
            )
        SEEN[name] += 1
        return response, new, gone

    def _check_audit(self, name: str, pid: str, new, gone) -> None:
        got = sorted(
            (r.event_type, (json.loads(r.details_json or "{}")).get("status")) for r in new
        )
        assert got == AUDIT[name], (name, got)
        assert {r.profile_id for r in new} == {pid}, (name, [r.profile_id for r in new])
        assert gone == [], (name, [r.event_type for r in gone])

    def _kill(self, slot: Slot, token: str) -> None:
        slot.live.remove(token)
        self.dead.append((token, slot.pid, slot.backups[-1] if slot.backups else "backup_none"))

    def _end_sessions(self, slot: Slot) -> None:
        """Lock and logout end every session of the profile, not only the caller's
        (owner ruling 2026-12-10, LOCK-REVOKE-ALL)."""
        if len(slot.live) > 1:
            SEEN["sibling token ended"] += 1
        for token in list(slot.live):
            self._kill(slot, token)
        slot.open = False

    def _pick(self, data, predicate) -> Slot:
        return data.draw(
            st.sampled_from([s for s in self.slots.values() if s is not None and predicate(s)])
        )

    def _some(self, predicate) -> bool:
        return any(s is not None and predicate(s) for s in self.slots.values())

    # --------------------------------------------------------------------- rules

    def _create(self, key: str) -> None:
        self.created += 1
        name = f"SM Patient {key.upper()} {self.created}"
        response, new, gone = self._transition(
            "create",
            None,
            lambda: self.client.post(
                "/profiles/", json={"display_name": name, "password": PASSWORD}
            ),
            201,
        )
        body = response.json()
        slot = Slot(pid=body["profile_id"], name=name, live=[body["access_token"]])
        self._check_audit("create", slot.pid, new, gone)
        assert body["recovery_code"]
        self.slots[key] = slot

    @initialize()
    def two_profiles(self) -> None:
        """Start with two profiles, each with one valid token and one backup, vaults
        closed (an app restart).

        Each profile starts with a backup so that every transition has a bystander whose
        backup bytes can change: without one, a delete that swept every profile's
        backups passed. The first example builds this over HTTP and keeps a copy of the
        data directory; later examples start from that copy. A create costs most of a
        second (a fresh vault runs every migration), a third of the runtime at two per
        example.
        """
        if not _TEMPLATE:
            for key in SLOTS:
                self._create(key)
            for slot in self._others(None):
                self._backup(slot, slot.live[0])
            self.client.portal.call(get_profile_db_manager().close_all)
            _TEMPLATE["dir"] = Path(tempfile.mkdtemp(prefix="hc-smp-template-"))
            shutil.copytree(self.root, _TEMPLATE["dir"], dirs_exist_ok=True)
            _TEMPLATE["slots"] = {
                k: (s.pid, s.name, s.live[0], s.backups[0]) for k, s in self.slots.items()
            }
        else:
            shutil.copytree(_TEMPLATE["dir"], self.root, dirs_exist_ok=True)
        for key, (pid, name, token, backup_id) in _TEMPLATE["slots"].items():
            self.slots[key] = Slot(pid=pid, name=name, live=[token], open=False, backups=[backup_id])
        self.created = len(SLOTS)

    def create(self, data) -> None:
        self._create(next(k for k, v in self.slots.items() if v is None))

    def login(self, data) -> None:
        slot = self._pick(data, _room_for_a_token)
        response, new, gone = self._transition(
            "login",
            slot,
            lambda: self.client.post(
                "/profiles/login", json={"profile_id": slot.pid, "password": PASSWORD}
            ),
            200,
        )
        self._check_audit("login", slot.pid, new, gone)
        slot.live.append(response.json()["access_token"])
        slot.open = True

    def unlock(self, data) -> None:
        slot = self._pick(data, _room_for_a_token)
        response, new, gone = self._transition(
            "unlock",
            slot,
            lambda: self.client.post(
                f"/profiles/{slot.pid}/unlock", json={"password": PASSWORD}
            ),
            200,
        )
        self._check_audit("unlock", slot.pid, new, gone)
        slot.live.append(response.json()["access_token"])
        slot.open = True

    def lock(self, data) -> None:
        slot = self._pick(data, lambda s: s.live)
        token = data.draw(st.sampled_from(slot.live))
        response, new, gone = self._transition(
            "lock",
            slot,
            lambda: self.client.post(f"/profiles/{slot.pid}/lock", headers=_auth(token)),
            200,
        )
        self._check_audit("lock", slot.pid, new, gone)
        assert response.json()["is_locked"] is True
        self._end_sessions(slot)

    def logout(self, data) -> None:
        slot = self._pick(data, lambda s: s.live)
        token = data.draw(st.sampled_from(slot.live))
        _, new, gone = self._transition(
            "logout",
            slot,
            lambda: self.client.post("/profiles/logout", headers=_auth(token)),
            200,
        )
        self._check_audit("logout", slot.pid, new, gone)
        self._end_sessions(slot)

    def reissue_recovery_code(self, data) -> None:
        slot = self._pick(data, lambda s: s.live)
        token = data.draw(st.sampled_from(slot.live))
        mine = self._bytes(slot.pid)
        response, new, gone = self._transition(
            "reissue",
            slot,
            lambda: self.client.post(
                f"/profiles/{slot.pid}/recovery-code",
                json={"password": PASSWORD},
                headers=_auth(token),
            ),
            200,
        )
        self._check_audit("reissue", slot.pid, new, gone)
        assert response.json()["replaced_existing"] is True
        now = self._bytes(slot.pid)
        changed = {k for k in now["vault"] if now["vault"][k] != mine["vault"].get(k)}
        # Only the recovery-sealed copy rotates; the vault and its primary key do not.
        recovery = get_profile_db_manager()._get_profile_recovery_key_path(slot.pid).name
        assert recovery in changed and "key.bin" not in changed and "vault.db" not in changed, changed
        assert now["backups"] == mine["backups"]

    def backup(self, data) -> None:
        slot = self._pick(data, lambda s: s.live)
        self._backup(slot, data.draw(st.sampled_from(slot.live)))

    def _backup(self, slot: Slot, token: str) -> None:
        mine = self._bytes(slot.pid)
        response, new, gone = self._transition(
            "backup", slot, lambda: self.client.post("/backup/", headers=_auth(token)), 201
        )
        self._check_audit("backup", slot.pid, new, gone)
        backup_id = response.json()["backup_id"]
        assert new[0].entity_id == backup_id
        slot.backups.append(backup_id)

        now = self._bytes(slot.pid)
        assert now["vault"] == mine["vault"], "taking a backup changed the live vault"
        added = {k for k in now["backups"] if k not in mine["backups"]}
        assert {k: v for k, v in now["backups"].items() if k not in added} == mine["backups"]
        assert {
            f"{backup_id}/manifest.json",
            f"{backup_id}/vaults/{slot.pid}/vault.db",
            f"{backup_id}/vaults/{slot.pid}/key.bin",
        } <= added, added
        # The plaintext master copy inside the backup holds this profile only.
        backup_dir = self.root / "backups" / slot.pid / backup_id
        for other in self._others(slot):
            row = self._row(other.pid)
            for path in (p for p in backup_dir.rglob("*") if p.is_file()):
                blob = path.read_bytes()
                for needle in (other.pid, other.name, row["password_hash"]):
                    assert needle.encode() not in blob, (
                        f"backup file {path.name} of {slot.pid} holds data of {other.pid}"
                    )
            if other.live:
                self._reach_for_backups(other, other.live[0], slot)

    def _reach_for_backups(self, caller: Slot, token: str, owner: Slot) -> None:
        """`caller`'s valid token cannot download, verify or restore `owner`'s backups."""
        # Backup ids are timestamps: an id both profiles hold names the caller's own.
        for backup_id in [b for b in owner.backups if b not in caller.backups]:
            for method, path, body in (
                ("GET", f"/backup/{backup_id}/download", None),
                ("POST", f"/backup/{backup_id}/verify", None),
                (
                    "POST",
                    f"/backup/{backup_id}/restore",
                    {"password": PASSWORD, "confirmation_phrase": "RESTORE MY DATA"},
                ),
            ):
                _, new, gone = self._transition(
                    "cross-profile backup",
                    caller,
                    lambda: self.client.request(method, path, json=body, headers=_auth(token)),
                    404,
                )
                assert (new, gone) == ([], [])

    def restore(self, data) -> None:
        slot = self._pick(data, lambda s: s.live and s.backups)
        token = data.draw(st.sampled_from(slot.live))
        backup_id = data.draw(st.sampled_from(slot.backups))
        backups = self._bytes(slot.pid)["backups"]
        response, new, gone = self._transition(
            "restore",
            slot,
            lambda: self.client.post(
                f"/backup/{backup_id}/restore",
                json={"password": PASSWORD, "confirmation_phrase": "RESTORE MY DATA"},
                headers=_auth(token),
            ),
            200,
        )
        self._check_audit("restore", slot.pid, new, gone)
        assert response.json()["files_restored"] >= 3, response.text
        slot.open = False  # restore closes the vault; the token itself stays valid

        now = self._bytes(slot.pid)
        assert now["backups"] == backups, "restore changed the backups it read from"
        stored = f"{backup_id}/vaults/{slot.pid}/"
        restored = {k[len(stored):]: v for k, v in backups.items() if k.startswith(stored)}
        assert {"vault.db", "key.bin"} <= set(restored), restored
        assert {k: now["vault"][k] for k in restored} == restored, (
            "the live vault and sealed keys are not the backup's bytes"
        )
        assert self._row(slot.pid) is not None

    def delete(self, data) -> None:
        key = data.draw(
            st.sampled_from([k for k, s in self.slots.items() if s is not None and s.live])
        )
        slot = self.slots[key]
        token = data.draw(st.sampled_from(slot.live))
        owned = sorted(r.id for r in audit_rows(self.master) if r.profile_id == slot.pid)
        response, new, gone = self._transition(
            "delete",
            slot,
            lambda: self.client.request(
                "DELETE",
                f"/profiles/{slot.pid}",
                json={
                    "password": PASSWORD,
                    "confirmation_phrase": "DELETE MY HEALTH DATA",
                    "export_acknowledged": True,
                },
                headers=_auth(token),
            ),
            204,
        )
        if any(other.backups for other in self._others(slot)):
            SEEN["delete beside a survivor with backups"] += 1

        # Only the tombstone is left: one anonymous row, nothing on disk, no master row.
        assert len(new) == 1, [r.event_type for r in new]
        tombstone = new[0]
        assert (tombstone.event_type, tombstone.profile_id, tombstone.entity_id) == (
            "profile.delete", None, None,
        )
        # Every row the profile owned is purged, plus the delete's own "started" row.
        assert sorted(r.id for r in gone) == owned
        assert json.loads(tombstone.details_json) == {"audit_rows_purged": len(owned) + 1}
        assert slot.pid not in (tombstone.details_json + tombstone.action + (tombstone.client_info or ""))
        assert [r for r in audit_rows(self.master) if r.profile_id == slot.pid] == []
        assert self._row(slot.pid) is None
        with SyncSession(self.master.sync_engine()) as session:
            assert session.query(BackupSchedule).filter_by(profile_id=slot.pid).count() == 0
        left = [str(p.relative_to(self.root)) for p in self.root.rglob("*") if slot.pid in p.name]
        assert left == [], left
        assert not get_profile_db_manager().is_profile_connected(slot.pid)

        for live in list(slot.live):
            self._kill(slot, live)
        self.slots[key] = None

    def reach_for_the_other_profile(self, data) -> None:
        """A valid token aimed at the other profile's id or backup is refused."""
        slot = self._pick(data, lambda s: s.live)
        token = data.draw(st.sampled_from(slot.live))
        (other,) = self._others(slot)
        mine = self._evidence(slot)

        for method, path in self.protected:
            if "{profile_id}" not in path:
                continue
            _, new, gone = self._transition(
                "cross-profile path",
                slot,
                lambda: self.client.request(
                    method,
                    path.format(profile_id=other.pid),
                    json={
                        "password": PASSWORD,
                        "confirmation_phrase": "DELETE MY HEALTH DATA",
                        "export_acknowledged": True,
                        "current_password": PASSWORD,
                        "new_password": "Changed-" + PASSWORD,
                    },
                    headers=_auth(token),
                ),
                403,
            )
            assert {(r.event_type.split(".")[0], r.profile_id) for r in new} <= {
                ("denial", slot.pid)
            }, [(r.event_type, r.profile_id) for r in new]
            assert gone == []

        self._reach_for_backups(slot, token, other)

        now = self._evidence(slot)
        now["audit"] = mine["audit"] = None  # the caller's own denial rows are expected
        assert now == mine, "a refused cross-profile request changed the caller's own profile"

    STEPS = (
        (create, lambda self: None in self.slots.values()),
        (login, lambda self: self._some(_room_for_a_token)),
        (unlock, lambda self: self._some(_room_for_a_token)),
        (lock, lambda self: self._some(lambda s: s.live)),
        (logout, lambda self: self._some(lambda s: s.live)),
        (reissue_recovery_code, lambda self: self._some(lambda s: s.live)),
        (backup, lambda self: self._some(lambda s: s.live)),
        (restore, lambda self: self._some(lambda s: s.live and s.backups)),
        (delete, lambda self: self._some(lambda s: s.live)),
        (
            reach_for_the_other_profile,
            lambda self: self._some(lambda s: s.live) and None not in self.slots.values(),
        ),
    )

    @rule(data=st.data())
    def step(self, data) -> None:
        """One transition, drawn from those the model allows in this state.

        One rule on purpose. Hypothesis switches a random subset of rules off for each
        example (swarm testing); with the handful of examples this test can afford,
        separate rules left whole transitions unexercised.
        """
        ready = [fn.__name__ for fn, allowed in self.STEPS if allowed(self)]
        getattr(self, data.draw(st.sampled_from(ready), label="transition"))(data)

    # ---------------------------------------------------------------- invariants

    @invariant()
    def dead_tokens_are_refused_everywhere(self) -> None:
        if not self.dead:
            return
        before = (len(audit_rows(self.master)), _tree(self.root / "vaults"), _tree(self.root / "backups"))
        for token, pid, backup_id in self.dead:
            # Every protected route in the step the token dies; after that one route per
            # router, which is where a later transition reviving the token would show.
            routes = STILL_DEAD_ROUTES if token in self.swept else self.protected
            self.swept.add(token)
            for method, path in routes:
                response = self.client.request(
                    method,
                    path.format(profile_id=pid, backup_id=backup_id),
                    json={},
                    headers=_auth(token),
                )
                assert response.status_code == 401, (
                    "a locked, logged-out or deleted token was not refused",
                    method, path, response.status_code, response.text,
                )
                SEEN["dead token refused"] += 1
        after = (len(audit_rows(self.master)), _tree(self.root / "vaults"), _tree(self.root / "backups"))
        assert after == before, "a refused request wrote an audit row or changed a file"

    @invariant()
    def live_tokens_still_work(self) -> None:
        # Without this, a product that refused everything would satisfy the 401 check.
        for slot in self._others(None):
            for token in slot.live:
                response = self.client.get("/profiles/me", headers=_auth(token))
                assert response.status_code == 200, (response.status_code, response.text)
                assert response.json()["id"] == slot.pid

    @invariant()
    def disk_and_master_match_the_model(self) -> None:
        alive = {s.pid: s for s in self._others(None)}
        vaults = self.root / "vaults"
        assert {p.name for p in vaults.iterdir()} == set(alive)
        backups = self.root / "backups"
        if backups.exists():
            assert {p.name for p in backups.iterdir()} <= set(alive)
        with SyncSession(self.master.sync_engine()) as session:
            assert {p.id for p in session.query(Profile).all()} == set(alive)
        for pid, slot in alive.items():
            assert (vaults / pid / "vault.db").read_bytes()[:16] != SQLITE_PLAINTEXT_HEADER, (
                "vault.db has a plaintext SQLite header: this is not a SQLCipher vault"
            )
            assert get_profile_db_manager().is_profile_connected(pid) == slot.open, (pid, slot.open)


def test_hc_smp_001_profile_lifecycle_isolation_state_machine():
    SEEN.clear()
    try:
        run_state_machine_as_test(
            ProfileLifecycle,
            settings=settings(
                derandomize=True,
                database=None,
                deadline=None,
                max_examples=10,
                stateful_step_count=12,
                suppress_health_check=list(HealthCheck),
            ),
        )
    finally:
        if _TEMPLATE:
            shutil.rmtree(_TEMPLATE["dir"], ignore_errors=True)
            _TEMPLATE.clear()
    # The bounded run must have walked every transition and check, or it proved nothing
    # about the ones it missed. The run is derandomized, so a changed rule or Hypothesis
    # version can move it: raise max_examples then, never drop a name from this list.
    for name in (*AUDIT, "delete", "delete beside a survivor with backups", "sibling token ended",
                 "cross-profile path", "cross-profile backup", "dead token refused"):
        assert SEEN[name] > 0, f"the state machine never exercised: {name} ({dict(SEEN)})"



SIBLING_ROUTES = (
    ("GET", "/profiles/me"),
    ("GET", "/backup/"),
    ("POST", "/backup/"),
    ("GET", "/backup/{backup_id}/download"),
    ("GET", "/backup/schedule"),
)


@pytest.fixture
def machine():
    """One environment of the state machine, driven by hand."""
    built = ProfileLifecycle()
    try:
        yield built
    finally:
        built.teardown()
        if _TEMPLATE:
            shutil.rmtree(_TEMPLATE["dir"], ignore_errors=True)
            _TEMPLATE.clear()


def _login(machine: ProfileLifecycle, slot: Slot) -> str:
    response = machine.client.post(
        "/profiles/login", json={"profile_id": slot.pid, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _me(machine: ProfileLifecycle, token: str) -> int:
    return machine.client.get("/profiles/me", headers=_auth(token)).status_code


def _restart(machine: ProfileLifecycle) -> Path:
    """A backend restart as the session store sees it: the in-memory list is gone and
    the next request reads the file again. Returns the file's path."""
    path = machine.root / ".jwt_revoked_tokens.json"
    core_security._jwt_revocation_list = TokenRevocationList(path)  # the machine's patch restores it
    return path


def _damage(path: Path, how: str) -> None:
    if how == "deleted":
        path.unlink()
    elif how == "corrupt":
        path.write_text("{ not json", encoding="utf-8")
    else:
        path.write_text(json.dumps({"schema_version": 99}), encoding="utf-8")


@pytest.mark.parametrize("ending", ["lock", "logout"])
def test_hc_smp_002_lock_and_logout_end_every_session_of_the_profile(machine, ending):
    """LOCK-REVOKE-ALL: after one token locks or logs out, a second valid token of the
    same profile is refused too, the other profile's token is not, and a new unlock or
    login works without reviving the old tokens.
    Would NOT notice: what a restart does to those tokens (HC-SMP-003 and 004 cover it)."""
    machine.two_profiles()
    client, a, b = machine.client, machine.slots["a"], machine.slots["b"]
    first = a.live[0]

    def statuses(token: str, slot: Slot) -> list[int]:
        return [
            client.request(
                method, path.format(backup_id=slot.backups[0]), headers=_auth(token)
            ).status_code
            for method, path in SIBLING_ROUTES
        ]

    sibling, bystander = _login(machine, a), _login(machine, b)
    # Positive control: before the lock, both of A's tokens are accepted.
    assert (_me(machine, first), _me(machine, sibling)) == (200, 200)
    backups_before = _tree(machine.root / "backups")

    path = f"/profiles/{a.pid}/lock" if ending == "lock" else "/profiles/logout"
    assert client.post(path, headers=_auth(first)).status_code == 200

    assert statuses(first, a) == [401] * 5
    assert statuses(sibling, a) == [401] * 5, "a sibling token outlived the " + ending
    assert _tree(machine.root / "backups") == backups_before, "a refused token made a backup"
    # The other profile's session is untouched (its POST makes a backup: 201).
    assert statuses(bystander, b) == [200, 200, 201, 200, 200]

    unlocked = client.post(f"/profiles/{a.pid}/unlock", json={"password": PASSWORD})
    assert unlocked.status_code == 200, unlocked.text
    for token in (unlocked.json()["access_token"], _login(machine, a)):
        assert _me(machine, token) == 200
    # A new session does not bring the ended ones back.
    assert statuses(first, a) == [401] * 5
    assert statuses(sibling, a) == [401] * 5
    assert _me(machine, bystander) == 200


@pytest.mark.parametrize("operation", ["recover", "change-password"])
def test_hc_smp_006_password_recovery_and_change_end_every_session_of_the_profile(
    machine, operation
):
    """SESSIONS-END-ON-PASSWORD: recovering a profile with its code, or changing its
    password, ends every session of the profile, the caller's old token included, and
    hands back a fresh token. The other profile's token is not touched, and a failed
    attempt (wrong code, wrong current password) ends nothing.
    Would NOT notice: a failure after the credential commit (vault open, second commit);
    what a restart does to this bump (HC-SMP-003 and 004 cover the mechanism)."""
    machine.two_profiles()
    client, a, b = machine.client, machine.slots["a"], machine.slots["b"]
    first = a.live[0]
    new_password = "Brand-New-456"

    def statuses(token: str, slot: Slot) -> list[int]:
        return [
            client.request(
                method, path.format(backup_id=slot.backups[0]), headers=_auth(token)
            ).status_code
            for method, path in SIBLING_ROUTES
        ]

    sibling, bystander = _login(machine, a), _login(machine, b)
    # Positive control: before the operation, both of A's tokens are accepted.
    assert (_me(machine, first), _me(machine, sibling)) == (200, 200)

    if operation == "recover":
        issued = client.post(
            f"/profiles/{a.pid}/recovery-code", json={"password": PASSWORD}, headers=_auth(first)
        )
        assert issued.status_code == 200, issued.text
        code = issued.json()["recovery_code"]
        wrong = ("B" if code[0] == "A" else "A") + code[1:]  # well-formed, not the code
        failed = client.post(
            f"/profiles/{a.pid}/recover", json={"recovery_code": wrong, "new_password": new_password}
        )
    else:
        failed = client.post(
            f"/profiles/{a.pid}/change-password",
            json={"current_password": "Not-The-Password-1", "new_password": new_password},
            headers=_auth(first),
        )
    # Negative control: a failed attempt ends nothing. Without it, a product that ended
    # the sessions on every call (open to anyone who can send a wrong code) would pass.
    assert failed.status_code == 401, failed.text
    assert (_me(machine, first), _me(machine, sibling)) == (200, 200)
    backups_before = _tree(machine.root / "backups")

    if operation == "recover":
        done = client.post(
            f"/profiles/{a.pid}/recover", json={"recovery_code": code, "new_password": new_password}
        )
    else:
        done = client.post(
            f"/profiles/{a.pid}/change-password",
            json={"current_password": PASSWORD, "new_password": new_password},
            headers=_auth(first),
        )
        assert done.json().get("status") == "password_changed", done.text
    assert done.status_code == 200, done.text
    fresh = done.json()["access_token"]

    assert statuses(first, a) == [401] * 5, "the caller's old token outlived the " + operation
    assert statuses(sibling, a) == [401] * 5, "a sibling token outlived the " + operation
    assert _me(machine, fresh) == 200
    assert _tree(machine.root / "backups") == backups_before, "a refused token made a backup"
    # The other profile's session is untouched (its POST makes a backup: 201).
    assert statuses(bystander, b) == [200, 200, 201, 200, 200]


@pytest.mark.parametrize("how", ["deleted", "corrupt", "schema mismatch"])
def test_hc_smp_003_lost_session_file_refuses_every_earlier_token(machine, how):
    """LOCK-REVOKE-ALL fail-closed: if the session file is lost, unreadable or not ours
    when the backend starts, every token minted before that is refused, and a new login
    works. Without this a token ended by a lock came back to life until it expired.
    Would NOT notice: a file replaced by an older but valid copy of itself."""
    machine.two_profiles()
    a, b = machine.slots["a"], machine.slots["b"]
    caller, sibling, bystander = _login(machine, a), _login(machine, a), _login(machine, b)
    assert machine.client.post(f"/profiles/{a.pid}/lock", headers=_auth(caller)).status_code == 200
    assert (_me(machine, sibling), _me(machine, bystander)) == (401, 200)

    _damage(_restart(machine), how)

    assert _me(machine, sibling) == 401, f"a locked-out token came back after the file was {how}"
    assert _me(machine, caller) == 401
    # The cost of failing closed: the other profile signs in again too.
    assert _me(machine, bystander) == 401
    for slot in (a, b):
        assert _me(machine, _login(machine, slot)) == 200
    # The new state is on disk: one more restart keeps the new sessions and the refusals.
    fresh = _login(machine, a)
    _restart(machine)
    assert (_me(machine, fresh), _me(machine, sibling)) == (200, 401)


def test_hc_smp_004_failed_save_of_a_lock_cannot_revive_tokens_after_restart(machine):
    """If the lock's write to the session file fails, the file must not survive as a
    valid older copy: after a restart the tokens the lock ended are still refused.
    Would NOT notice: a disk where neither the write nor the delete of the file works."""
    machine.two_profiles()
    a = machine.slots["a"]
    caller, sibling = _login(machine, a), _login(machine, a)

    with mock.patch.object(Path, "replace", side_effect=OSError("sharing violation")):
        locked = machine.client.post(f"/profiles/{a.pid}/lock", headers=_auth(caller))
    assert locked.status_code == 200, locked.text
    assert (_me(machine, caller), _me(machine, sibling)) == (401, 401)  # same process

    _restart(machine)

    assert _me(machine, sibling) == 401, "a failed save let a locked-out token back in"
    assert _me(machine, caller) == 401
    assert _me(machine, _login(machine, a)) == 200


def test_hc_smp_005_fresh_install_can_sign_in(machine):
    """No session file yet is the normal first run, not a failure: create and login work,
    and the tokens survive a restart."""
    path = machine.root / ".jwt_revoked_tokens.json"
    assert not path.exists()
    created = machine.client.post(
        "/profiles/", json={"display_name": "SM First Run", "password": PASSWORD}
    )
    assert created.status_code == 201, created.text
    slot = Slot(pid=created.json()["profile_id"], name="SM First Run")
    tokens = [created.json()["access_token"], _login(machine, slot)]
    assert [_me(machine, t) for t in tokens] == [200, 200]
    _restart(machine)
    assert [_me(machine, t) for t in tokens] == [200, 200]
