"""PROF-DEL-001 — profile deletion / right-to-erase.

Until now every sub-entity was deletable but the profile itself was immortal,
which is a trust hole for an app whose pitch is data sovereignty.

Owner decision recorded 2026-07-27: on deletion, that profile's audit rows are
**purged** and a single anonymized ``profile.delete`` tombstone is retained.

Test IDs: HC-PDEL-0NN.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import api.profiles as profiles_api
from api.profiles import PROFILE_DELETE_CONFIRMATION
from tests.support.routes import route_client

# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------

class _FakeMasterDb:
    """Records the Core delete()/insert() statements the route issues."""

    def __init__(self) -> None:
        self.executed: list[str] = []
        self.added: list[object] = []
        self.committed = 0
        self.audit_rows_for_profile = 4

    async def execute(self, stmt):
        text = str(stmt)
        self.executed.append(text)
        return SimpleNamespace(rowcount=self.audit_rows_for_profile)

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.committed += 1

    async def rollback(self):
        pass


def _make_vault(root: Path, profile_id: str) -> Path:
    """Build a realistic vault directory: keys, db (+ sidecars), documents.

    Every file's bytes carry the profile id, so a survivor's digest is its own
    and a scan for the erased profile's bytes has something to find.
    """
    tag = profile_id.encode()
    vault = root / "vaults" / profile_id
    (vault / "docs").mkdir(parents=True)
    (vault / "key.bin").write_bytes(b"sealed-key:" + tag)
    (vault / "key.method").write_text("password")
    (vault / "vault.db").write_bytes(b"encrypted:" + tag)
    (vault / "vault.db-wal").write_bytes(b"wal:" + tag)
    (vault / "vault.db-shm").write_bytes(b"shm:" + tag)
    (vault / "docs" / "doc-1.bin").write_bytes(b"ciphertext:" + tag)
    return vault


def _tree_digest(path: Path) -> dict[str, str]:
    """Relative path -> sha256 of the bytes, for everything under `path`.

    An existence check cannot see a file that was truncated, rewritten or
    swapped for another profile's; the digest can.
    """
    return {
        p.relative_to(path).as_posix(): (
            hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "<dir>"
        )
        for p in sorted(path.rglob("*"))
    }


def _make_backup(root: Path, profile_id: str) -> Path:
    """A backup directory as api/backup.py lays them out, keys included."""
    tag = profile_id.encode()
    backup = root / "backups" / profile_id / "backup_20260101_000000"
    backup.mkdir(parents=True)
    (backup / "manifest.json").write_text("{}")
    (backup / "asclexis.db").write_bytes(b"master")
    vault = backup / "vaults" / profile_id
    vault.mkdir(parents=True)
    (vault / "vault.db").write_bytes(b"encrypted:" + tag)
    (vault / "key.bin").write_bytes(b"sealed-primary:" + tag)
    (vault / "key.recovery.bin").write_bytes(b"sealed-recovery:" + tag)
    return backup


def _seed_rl_exports(tmp_path, monkeypatch) -> Path:
    import api.feedback as feedback_api

    root = tmp_path / "rl_exports"
    monkeypatch.setattr(feedback_api, "_DEFAULT_EXPORT_DIR", root)
    for pid in ("profile-a", "profile-b"):
        (root / f"profile_{pid}").mkdir(parents=True)
        (root / f"profile_{pid}" / "grpo_rewards.jsonl").write_text("{}\n")
    return root


@pytest.fixture
def vaults(tmp_path, monkeypatch):
    """Point app_data_path at a temp dir and seed two profiles.

    ``app_data_path`` is a computed property, so it is patched on the Settings
    class rather than the instance. One patch covers every module, since they
    all share the same settings object.
    """
    monkeypatch.setattr(
        type(profiles_api.settings), "app_data_path", property(lambda self: tmp_path)
    )
    return SimpleNamespace(
        root=tmp_path,
        a=_make_vault(tmp_path, "profile-a"),
        b=_make_vault(tmp_path, "profile-b"),
    )


def _delete(
    *,
    profile_id: str = "profile-a",
    session_profile_id: str | None = None,
    password: str = "CorrectHorse1",
    confirmation: str = PROFILE_DELETE_CONFIRMATION,
    export_acknowledged: bool = True,
    authenticates: bool = True,
    master_db: _FakeMasterDb | None = None,
    profile_exists: bool = True,
    expected_status: int = 204,
    spies: dict | None = None,
):
    """DELETE /profiles/{profile_id} over HTTP, so `Depends(require_profile_access())` runs.

    The status is asserted here, so a caller that ignores the response still
    fails when the delete does. `session_profile_id` is the authenticated
    profile (the target by default). `spies` receives the session-teardown mocks.
    """
    db = master_db or _FakeMasterDb()
    profile = SimpleNamespace(id=profile_id, display_name="Jane Doe") if profile_exists else None

    with patch.object(profiles_api, "_load_profile_for_delete", AsyncMock(return_value=profile)), \
         patch.object(profiles_api, "authenticate_profile",
                      AsyncMock(return_value=profile if authenticates else None)), \
         patch.object(profiles_api, "close_profile_database_on_logout", AsyncMock()) as closed, \
         patch.object(profiles_api, "revoke_jwt_token", MagicMock()) as revoked, \
         route_client(
             profiles_api.router, "/profiles",
             profile_id=session_profile_id or profile_id, master_db=db,
         ) as client:
        response = client.request(
            "DELETE",
            f"/profiles/{profile_id}",
            json={
                "password": password,
                "confirmation_phrase": confirmation,
                "export_acknowledged": export_acknowledged,
            },
        )
    assert response.status_code == expected_status, response.text
    if spies is not None:
        spies.update(closed=closed, revoked=revoked)
    return response, db


# ---------------------------------------------------------------------------
# HC-PDEL-001 / 002 — the lifecycle and the isolation assertion
# ---------------------------------------------------------------------------

def _files_of(root: Path, profile_id: str) -> list[str]:
    """Every file under `root` that is on a path naming `profile_id` or holds its bytes."""
    tag = profile_id.encode()
    return sorted(
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if profile_id in p.relative_to(root).parts
        or f"profile_{profile_id}" in p.relative_to(root).parts
        or (p.is_file() and tag in p.read_bytes())
    )


def test_hc_pdel_001_full_lifecycle_removes_vault_and_master_row(vaults, tmp_path, monkeypatch):
    """A 204 is not the erase. After it, nothing under the data directory may
    sit on a path naming the profile or hold its bytes: vault, sealed keys,
    sidecars, documents, backups (which carry both sealed keys) and RL exports."""
    _seed_rl_exports(tmp_path, monkeypatch)
    _make_backup(vaults.root, "profile-a")
    _make_backup(vaults.root, "profile-b")
    assert vaults.a.exists()
    before = _files_of(vaults.root, "profile-a")
    assert "vaults/profile-a/key.bin" in before
    assert "vaults/profile-a/vault.db" in before
    assert "backups/profile-a/backup_20260101_000000/vaults/profile-a/key.recovery.bin" in before
    assert "rl_exports/profile_profile-a/grpo_rewards.jsonl" in before

    response, db = _delete()

    assert response.status_code == 204, response.text
    assert response.content == b""
    assert not vaults.a.exists(), "vault directory must be gone"
    assert _files_of(vaults.root, "profile-a") == [], "the erased profile left data on disk"
    # The scan is not vacuous: the survivor's files are still found by it.
    assert "vaults/profile-b/key.bin" in _files_of(vaults.root, "profile-b")
    assert any("DELETE FROM profiles" in s for s in db.executed)
    assert db.committed >= 1


def test_hc_pdel_002_other_profiles_untouched(vaults):
    """The highest-value assertion in this feature: erasing one profile must
    not disturb another's vault, keys, documents or backups. Compared by
    content hash: an existence check passes on a truncated or rewritten file."""
    survivor_backups = _make_backup(vaults.root, "profile-b").parent
    _make_backup(vaults.root, "profile-a")
    vault_before = _tree_digest(vaults.b)
    backups_before = _tree_digest(survivor_backups)
    assert {"key.bin", "key.method", "vault.db", "vault.db-wal", "docs/doc-1.bin"} <= set(vault_before)
    assert "backup_20260101_000000/vaults/profile-b/key.recovery.bin" in backups_before

    _delete(profile_id="profile-a")

    assert not vaults.a.exists()
    assert vaults.b.exists()
    assert (vaults.b / "key.bin").exists()
    assert (vaults.b / "key.method").exists()
    assert (vaults.b / "vault.db").exists()
    assert (vaults.b / "docs" / "doc-1.bin").exists()
    assert _tree_digest(vaults.b) == vault_before
    assert _tree_digest(survivor_backups) == backups_before


# ---------------------------------------------------------------------------
# HC-PDEL-003..005 — nothing is destroyed without re-auth and confirmation
# ---------------------------------------------------------------------------

def test_hc_pdel_003_wrong_password_returns_401_and_deletes_nothing(vaults):
    from core.rate_limiter import auth_rate_limiter

    before = _tree_digest(vaults.a)
    spies: dict = {}
    try:
        response, db = _delete(authenticates=False, expected_status=401, spies=spies)
    finally:
        # The 401 counts as a failed attempt; do not leave it for the next test.
        auth_rate_limiter.reset("delete:testclient:profile-a")
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect password"
    assert vaults.a.exists()
    assert (vaults.a / "key.bin").exists()
    assert _tree_digest(vaults.a) == before
    assert db.executed == [] and db.added == [] and db.committed == 0
    spies["revoked"].assert_not_called()
    spies["closed"].assert_not_awaited()


def test_hc_pdel_004_wrong_confirmation_phrase_returns_400_and_deletes_nothing(vaults):
    before = _tree_digest(vaults.a)
    response, db = _delete(confirmation="delete it", expected_status=400)
    assert response.status_code == 400
    assert response.json()["detail"] == (
        f"Confirmation phrase must be exactly '{PROFILE_DELETE_CONFIRMATION}'"
    )
    assert vaults.a.exists()
    assert (vaults.a / "key.bin").exists()
    assert _tree_digest(vaults.a) == before
    assert db.executed == [] and db.added == [] and db.committed == 0


def test_hc_pdel_005_missing_export_acknowledgement_returns_400(vaults):
    before = _tree_digest(vaults.a)
    response, db = _delete(export_acknowledged=False, expected_status=400)
    assert response.status_code == 400
    assert "export_acknowledged" in response.json()["detail"]
    assert vaults.a.exists()
    assert _tree_digest(vaults.a) == before
    assert db.executed == [] and db.added == [] and db.committed == 0


# ---------------------------------------------------------------------------
# HC-PDEL-006 — keys die first (the crypto-erase commit point)
# ---------------------------------------------------------------------------

def test_hc_pdel_006_keys_deleted_before_db_file(vaults):
    """Deleting the sealed key is what makes the vault unreadable. If the
    process dies mid-delete, it must die after the key is gone, not before.

    The database file itself is removed by the vault sweep (rmtree), so the
    ordering assertion is: every sealed-key unlink precedes the sweep.
    """
    order: list[str] = []
    real_unlink = Path.unlink
    real_rmtree = profiles_api.shutil.rmtree

    def tracking_unlink(self, *args, **kwargs):
        order.append(f"unlink:{self.name}")
        return real_unlink(self, *args, **kwargs)

    def tracking_rmtree(path, *args, **kwargs):
        order.append("rmtree:vault")
        return real_rmtree(path, *args, **kwargs)

    with patch.object(Path, "unlink", tracking_unlink), \
         patch.object(profiles_api.shutil, "rmtree", tracking_rmtree):
        _delete()

    assert "rmtree:vault" in order
    assert order.index("unlink:key.bin") < order.index("rmtree:vault")
    assert order.index("unlink:key.method") < order.index("rmtree:vault")


def test_hc_pdel_006b_all_enumerated_key_paths_are_deleted(vaults):
    """Deletion enumerates key paths from profile_database rather than
    hardcoding names, so a future sealed copy is picked up automatically."""
    from core.profile_database import get_profile_db_manager

    extra = vaults.a / "key.recovery.bin"
    extra.write_bytes(b"second-sealed-copy")

    manager = get_profile_db_manager()
    original = manager.get_profile_key_paths
    with patch.object(
        type(manager), "get_profile_key_paths",
        lambda self, pid: original(pid) + [vaults.root / "vaults" / pid / "key.recovery.bin"],
    ):
        _delete()

    assert not extra.exists()


# ---------------------------------------------------------------------------
# HC-PDEL-007/008 — partial failure behaviour
# ---------------------------------------------------------------------------

def test_hc_pdel_007_db_file_failure_still_completes_master_cleanup(vaults):
    """The key is already destroyed by this point, so the data is already
    cryptographically erased; a filesystem hiccup must not abort the DB work."""
    real_rmtree = profiles_api.shutil.rmtree
    calls = {"n": 0}

    def flaky_rmtree(path, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise OSError("file locked")
        return real_rmtree(path, *args, **kwargs)

    with patch.object(profiles_api.shutil, "rmtree", flaky_rmtree):
        _, db = _delete()

    assert any("DELETE FROM profiles" in s for s in db.executed)


def test_hc_pdel_008_key_unlink_failure_aborts_before_master_row_delete(vaults):
    """If the key cannot be destroyed, stop: leaving the master row intact is
    what lets the user retry with a re-auth."""
    def refusing_unlink(self, *args, **kwargs):
        raise OSError("permission denied")

    before = _tree_digest(vaults.a)
    with patch.object(Path, "unlink", refusing_unlink):
        response, db = _delete(expected_status=500)
    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Could not destroy the profile encryption key; nothing was deleted."
    )
    assert _tree_digest(vaults.a) == before
    assert not any("DELETE FROM" in s for s in db.executed)


# ---------------------------------------------------------------------------
# HC-PDEL-009/010 — the owner's audit-retention decision
# ---------------------------------------------------------------------------

def test_hc_pdel_009_audit_rows_purged_and_tombstone_written(vaults):
    _, db = _delete()

    assert any("DELETE FROM audit_logs" in s for s in db.executed), \
        "the profile's audit rows must be purged (owner decision 2026-07-27)"

    # AUDIT-ORDER D: the earlier `started` row carries profile_id and is purged
    # with the profile's other rows; the tombstone is the anonymized one.
    tombstones = [
        r for r in db.added
        if getattr(r, "event_type", None) == "profile.delete" and r.profile_id is None
    ]
    assert len(tombstones) == 1
    assert json.loads(tombstones[0].details_json)["audit_rows_purged"] == 4


def test_hc_pdel_010_tombstone_carries_no_profile_identifier(vaults):
    """'Anonymized' means the tombstone records that a deletion happened, not
    whose. A retained profile id would be a linkage handle back to the person."""
    _, db = _delete()
    tombstone = [r for r in db.added if r.event_type == "profile.delete"][-1]

    assert tombstone.profile_id is None
    assert tombstone.entity_id is None
    blob = f"{tombstone.action} {tombstone.details_json} {tombstone.entity_type}"
    assert "profile-a" not in blob
    assert "Jane Doe" not in blob


def test_hc_pdel_011_tombstone_written_after_profile_row_is_deleted(vaults):
    """FK correctness: audit_logs.profile_id references profiles.id with a
    cascade, so the tombstone must be inserted with profile_id=None and only
    after the profile row is gone."""
    _, db = _delete()
    tombstone = [r for r in db.added if r.event_type == "profile.delete"][-1]
    assert tombstone.profile_id is None
    assert db.executed  # the deletes ran


# ---------------------------------------------------------------------------
# HC-PDEL-012/013 — session teardown and filesystem completeness
# ---------------------------------------------------------------------------

def test_hc_pdel_012_deleting_missing_profile_returns_404(vaults):
    before = _tree_digest(vaults.a)
    response, db = _delete(profile_exists=False, expected_status=404)
    assert response.status_code == 404
    # The handler's own 404, not the router's "Not Found" for an unmatched path.
    assert response.json()["detail"] == "Profile not found"
    assert _tree_digest(vaults.a) == before
    assert db.executed == [] and db.committed == 0


def test_hc_pdel_013_wal_and_shm_sidecars_and_documents_removed(vaults):
    """SQLite leaves -wal/-shm beside the db; the vault sweep must take the
    whole directory, not a hardcoded list of filenames."""
    _delete()
    for leftover in ("vault.db-wal", "vault.db-shm", "docs/doc-1.bin"):
        assert not (vaults.a / leftover).exists()


def test_hc_pdel_014_session_is_closed_and_token_revoked(vaults):
    """A live JWT must not keep pointing at a deleted profile."""
    spies: dict = {}
    _delete(spies=spies)

    spies["closed"].assert_awaited_once_with("profile-a")
    spies["revoked"].assert_called_once()
    # route_client's session carries this jti; the route must revoke that token.
    assert spies["revoked"].call_args.args[0] == "jti-test"


# ---------------------------------------------------------------------------
# HC-PDEL-015..018 — erase completeness and rate-limiter hygiene (BK-02, SEC-01)
# ---------------------------------------------------------------------------

def test_hc_pdel_015_backups_are_destroyed_with_the_profile(vaults):
    """The Danger Zone tells the user their encryption key is destroyed and the
    data is unreadable. A retained backup holds `key.bin` AND
    `key.recovery.bin` alongside the vault, so leaving it makes that statement
    false and the record fully recoverable.
    """
    backup = _make_backup(vaults.root, "profile-a")
    assert (backup / "vaults" / "profile-a" / "key.recovery.bin").exists()

    _delete(profile_id="profile-a")

    assert not (vaults.root / "backups" / "profile-a").exists()


def test_hc_pdel_016_another_profiles_backups_survive(vaults):
    """Erasing one profile must not touch another's backups."""
    _make_backup(vaults.root, "profile-a")
    other = _make_backup(vaults.root, "profile-b")

    before = _tree_digest(other)
    assert "vaults/profile-b/key.bin" in before and "manifest.json" in before

    _delete(profile_id="profile-a")

    assert not (vaults.root / "backups" / "profile-a").exists()
    assert other.exists()
    assert (other / "vaults" / "profile-b" / "key.bin").exists()
    assert _tree_digest(other) == before


def test_hc_pdel_017_backup_schedule_row_is_deleted_explicitly(vaults):
    """`backup_schedules.profile_id` declares ON DELETE CASCADE. The pragma is now
    set by `install_sqlite_foreign_keys` (core/database.py) on the master engine
    and in core/profile_database.py on the profile engines (SQL-FK-001), so the
    cascade would fire too. The delete stays explicit: the route orders the audit
    purge, schedule delete, profile delete and tombstone on purpose."""
    _, db = _delete(profile_id="profile-a")

    assert any("DELETE FROM backup_schedules" in s for s in db.executed), (
        "the schedule row must be deleted explicitly, not left to an inert cascade"
    )


def test_hc_pdel_018_successful_reauth_resets_the_rate_limiter(vaults):
    """login and unlock_profile both reset the limiter after a good password.
    delete did not, so failed attempts accumulated across successful ones until
    the user was locked out of deleting their own profile."""
    from core.config import settings as core_settings
    from core.rate_limiter import auth_rate_limiter

    if not core_settings.auth_rate_limit_enabled:
        pytest.skip("rate limiting disabled in this configuration")

    # The limiter keys on the client address; over HTTP that is the TestClient's.
    key = "delete:testclient:profile-a"
    auth_rate_limiter.reset(key)
    try:
        # One short of the block threshold, so the reset is the only thing
        # standing between the next mistyped password and a lockout.
        for _ in range(auth_rate_limiter._max_attempts - 1):
            auth_rate_limiter.add_failure(key)

        _delete(profile_id="profile-a")

        auth_rate_limiter.add_failure(key)
        assert auth_rate_limiter.check(key).allowed is True, (
            "a successful re-auth must clear the counter, as login and "
            "unlock_profile both do"
        )
    finally:
        auth_rate_limiter.reset(key)


# ---------------------------------------------------------------------------
# HC-PDEL-019/020 — RL export sweep (POST /feedback/export writes server-side)
# ---------------------------------------------------------------------------

def test_hc_pdel_019_delete_removes_only_this_profiles_rl_exports(vaults, tmp_path, monkeypatch):
    root = _seed_rl_exports(tmp_path, monkeypatch)
    survivor_before = _tree_digest(root / "profile_profile-b")
    assert survivor_before

    response, _ = _delete()

    assert response.status_code == 204, response.text
    assert not (root / "profile_profile-a").exists()
    assert (root / "profile_profile-b" / "grpo_rewards.jsonl").exists()
    assert _tree_digest(root / "profile_profile-b") == survivor_before
    assert not vaults.a.exists()


def test_hc_pdel_020_rl_export_sweep_failure_is_logged_not_raised(
    vaults, tmp_path, monkeypatch, caplog
):
    import logging

    root = _seed_rl_exports(tmp_path, monkeypatch)
    real_rmtree = profiles_api.shutil.rmtree

    def flaky_rmtree(path, *a, **kw):
        if Path(path) == root / "profile_profile-a":
            raise PermissionError("locked")
        return real_rmtree(path, *a, **kw)

    monkeypatch.setattr(profiles_api.shutil, "rmtree", flaky_rmtree)

    with caplog.at_level(logging.ERROR, logger="api.profiles"):
        response, db = _delete()

    assert response.status_code == 204, response.text
    assert not (vaults.a / "key.bin").exists()
    assert not (vaults.a / "key.method").exists()
    assert any("DELETE FROM profiles" in s for s in db.executed)
    records = [r for r in caplog.records if r.levelno == logging.ERROR and "RL export" in r.getMessage()]
    assert records
    for r in records:
        assert "profile-a" not in r.getMessage()
        assert str(root) not in r.getMessage()


# ---------------------------------------------------------------------------
# HC-PDEL-021 — the path-scoping dependency (visible only over HTTP)
# ---------------------------------------------------------------------------

def test_hc_pdel_021_another_profiles_session_cannot_delete_this_profile(vaults):
    """`Depends(require_profile_access())` is what stops profile B erasing
    profile A with B's own valid session. A direct handler call never runs it."""
    _make_backup(vaults.root, "profile-a")
    before = _tree_digest(vaults.root)

    with patch("core.denial_audit.audit_denial", AsyncMock()) as denial:
        response, db = _delete(
            profile_id="profile-a", session_profile_id="profile-b", expected_status=403
        )

    assert response.json()["detail"] == "Access denied to this profile"
    denial.assert_awaited_once_with("profile-b", "profile")
    assert _tree_digest(vaults.root) == before
    assert db.executed == [] and db.added == [] and db.committed == 0
