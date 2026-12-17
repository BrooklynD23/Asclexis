"""
Tests for RL-FEED-001/002: feedback CRUD, upsert, pairing logic, redaction, JSONL.

Covers:
- ResponseFeedback model importable with correct fields
- Feedback upsert API (new + update)
- Stats aggregation
- DPO pairing: correction beats positive, fallback to SFT
- Redaction applied on export
- JSONL well-formed
- Export requires confirmed=True
"""

import json
import uuid
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import api.feedback as feedback_api
from core.auth import get_profile_db_session
from tests.support.master_db import audit_rows, make_master_db, use_master
from tests.support.routes import route_client


async def _empty_async_gen():
    """Yield nothing — used to short-circuit audit DB lookups in tests."""
    return
    yield  # make it an async generator




# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _utcnow():
    from core.time import utcnow
    return utcnow()


def _make_fb(
    profile_id="prof-1",
    session_id=None,
    turn_id=None,
    rating=1,
    correction_text=None,
    feedback_tags=None,
    prompt_snapshot="What is glucose?",
    response_text="Glucose is a sugar measured in blood.",
    model_name="gemma-4",
    provider="llama_cpp",
):
    from models.response_feedback import ResponseFeedback
    return ResponseFeedback(
        id=str(uuid.uuid4()),
        profile_id=profile_id,
        session_id=session_id or str(uuid.uuid4()),
        turn_id=turn_id or str(uuid.uuid4()),
        rating=rating,
        correction_text=correction_text,
        feedback_tags=feedback_tags,
        prompt_snapshot=prompt_snapshot,
        response_text=response_text,
        model_name=model_name,
        provider=provider,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )


def _make_record(
    rating=1,
    correction_text=None,
    prompt_snapshot="PROMPT",
    response_text="RESPONSE",
    session_id=None,
    turn_id=None,
    model_name="gemma-4",
    provider="llama_cpp",
):
    from modules.rl_dataset import FeedbackRecord
    return FeedbackRecord(
        id=str(uuid.uuid4()),
        profile_id="prof-1",
        session_id=session_id or str(uuid.uuid4()),
        turn_id=turn_id or str(uuid.uuid4()),
        rating=rating,
        correction_text=correction_text,
        feedback_tags=None,
        prompt_snapshot=prompt_snapshot,
        response_text=response_text,
        model_name=model_name,
        provider=provider,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )


@contextmanager
def _feedback_client(profile_id: str, profile_db):
    """The feedback router over HTTP as `profile_id`, with `profile_db` as its vault session."""
    with route_client(feedback_api.router, "/feedback", profile_id=profile_id) as client:
        async def _pdb():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _pdb
        yield client


def _make_profile_db_with(rows):
    """Build a mock AsyncSession that yields `rows` on execute."""
    scalars_mock = MagicMock()
    scalars_mock.all.return_value = rows
    result_mock = MagicMock()
    result_mock.scalars.return_value = scalars_mock
    result_mock.scalar_one_or_none.return_value = rows[0] if rows else None

    db = AsyncMock()
    db.execute.return_value = result_mock
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    return db


# ---------------------------------------------------------------------------
# Model tests
# ---------------------------------------------------------------------------

class TestResponseFeedbackModel:
    def test_importable(self):
        from models.response_feedback import ResponseFeedback
        assert ResponseFeedback.__tablename__ == "response_feedback"

    def test_fields_exist(self):
        fb = _make_fb()
        assert fb.rating == 1
        assert fb.prompt_snapshot == "What is glucose?"
        assert fb.model_name == "gemma-4"
        assert fb.provider == "llama_cpp"

    def test_negative_rating(self):
        fb = _make_fb(rating=-1, correction_text="Better answer here.")
        assert fb.rating == -1
        assert fb.correction_text == "Better answer here."

    def test_feedback_tags_json(self):
        fb = _make_fb(feedback_tags=["inaccurate", "too_technical"])
        assert fb.feedback_tags == ["inaccurate", "too_technical"]


# ---------------------------------------------------------------------------
# Migration tests
# ---------------------------------------------------------------------------

class TestMigration008:
    def test_importable(self):
        import importlib.util
        import os
        fpath = os.path.normpath(os.path.join(
            os.path.dirname(__file__), "..",
            "migrations", "profile", "versions", "008_response_feedback.py",
        ))
        spec = importlib.util.spec_from_file_location("_mig008", fpath)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert mod.revision == "008_response_feedback"
        assert mod.down_revision == "007_chat_sessions"


# ---------------------------------------------------------------------------
# API: upsert feedback
# ---------------------------------------------------------------------------

class TestUpsertFeedback:
    def test_creates_new_feedback(self):
        db = AsyncMock()
        # No existing row
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        db.execute.return_value = result_mock
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock(side_effect=lambda obj: None)

        turn_id = str(uuid.uuid4())

        # Patch audit log so it doesn't try to open master DB
        with patch("api.feedback._emit_audit", new_callable=AsyncMock), \
                _feedback_client("prof-1", db) as client:
            resp = client.post(
                f"/feedback/turns/{turn_id}",
                json={
                    "session_id": "sess-1",
                    "rating": 1,
                    "response_text": "Good answer",
                    "prompt_snapshot": "What is glucose?",
                },
            )

        assert resp.status_code == 200, resp.text
        assert resp.json()["turn_id"] == turn_id
        assert resp.json()["rating"] == 1
        db.add.assert_called_once()
        added = db.add.call_args.args[0]
        assert added.profile_id == "prof-1"
        assert added.turn_id == turn_id
        db.commit.assert_called_once()

    def test_updates_existing_feedback(self):
        """Second call with same turn_id changes rating in-place (upsert)."""
        turn_id = str(uuid.uuid4())
        existing = _make_fb(turn_id=turn_id, rating=1)

        db = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = existing
        db.execute.return_value = result_mock
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock(side_effect=lambda obj: None)

        with patch("api.feedback._emit_audit", new_callable=AsyncMock), \
                _feedback_client("prof-1", db) as client:
            resp = client.post(
                f"/feedback/turns/{turn_id}",
                json={
                    "session_id": existing.session_id,
                    "rating": -1,
                    "correction_text": "Actually, let me fix this.",
                },
            )

        assert resp.status_code == 200, resp.text
        assert resp.json()["rating"] == -1
        # Existing row should be mutated, not re-added
        db.add.assert_not_called()
        assert existing.rating == -1
        assert existing.correction_text == "Actually, let me fix this."

    def test_invalid_rating_rejected(self):
        import pydantic

        from api.feedback import FeedbackRequest
        with pytest.raises(pydantic.ValidationError):
            FeedbackRequest(session_id="s1", rating=0)

    def test_invalid_tags_rejected(self):
        import pydantic

        from api.feedback import FeedbackRequest
        with pytest.raises(pydantic.ValidationError):
            FeedbackRequest(session_id="s1", rating=1, feedback_tags=["made_up_tag"])


# ---------------------------------------------------------------------------
# FEEDBACK-AUDIT-SWALLOW: the submit and export audit, over HTTP
# ---------------------------------------------------------------------------

def _failing_master():
    """A master session whose commit fails, as a locked or full master DB would."""
    master = AsyncMock()
    master.add = MagicMock()
    master.commit.side_effect = RuntimeError("master DB unavailable")
    return master


class TestFeedbackAuditNotSwallowed:
    """The audit row is committed through the request's own `Depends(get_db)` session and
    is read back through a separate connection, so only a committed row counts.

    Would NOT notice: a vault write that stays committed when the audit then fails (the
    vault here is a mock; order "C" = audit after change), or PHI inside `details`
    (AUDIT-PHI-001 is tested in the audit module's own tests)."""

    def _submit(self, client, turn_id="turn-1"):
        return client.post(
            f"/feedback/turns/{turn_id}",
            json={
                "session_id": "sess-1",
                "rating": -1,
                "correction_text": "a better answer",
                "prompt_snapshot": "What is glucose?",
            },
        )

    def test_hc_fas_001_submit_commits_one_audit_row(self, tmp_path):
        master = make_master_db(tmp_path)
        vault = _make_profile_db_with([])
        with _feedback_client("prof-1", vault) as client:
            use_master(client, master)
            resp = self._submit(client)

        assert resp.status_code == 200, resp.text
        rows = audit_rows(master)
        assert [r.event_type for r in rows] == ["feedback.submit"]
        row = rows[0]
        assert row.profile_id == "prof-1"
        assert row.action == "Recorded response feedback"
        assert row.entity_type == "response_feedback"
        assert row.entity_id == vault.add.call_args.args[0].id
        assert json.loads(row.details_json) == {"rating": -1, "has_correction": True}

    def test_hc_fas_002_submit_fails_when_the_audit_cannot_be_written(self):
        """Positive control: HC-FAS-001 sends the same request with a working master: 200."""
        master = _failing_master()
        with route_client(
            feedback_api.router, "/feedback", profile_id="prof-1",
            master_db=master, raise_server_exceptions=False,
        ) as client:
            async def _pdb():
                return _make_profile_db_with([])

            client.app.dependency_overrides[get_profile_db_session] = _pdb
            resp = self._submit(client)

        assert resp.status_code == 500, resp.text
        master.commit.assert_awaited_once()

    def test_hc_fas_003_export_commits_one_audit_row(self, tmp_path):
        master = make_master_db(tmp_path)
        vault = _make_profile_db_with([_make_fb(rating=1), _make_fb(rating=-1)])
        with patch.object(feedback_api, "_DEFAULT_EXPORT_DIR", tmp_path / "rl"), \
                _feedback_client("prof-1", vault) as client:
            use_master(client, master)
            resp = client.post("/feedback/export", json={"confirmed": True})

        assert resp.status_code == 200, resp.text
        rows = audit_rows(master)
        assert [r.event_type for r in rows] == ["feedback.export"]
        row = rows[0]
        assert row.profile_id == "prof-1"
        assert row.action == "Exported RL dataset"
        assert (row.entity_type, row.entity_id) == ("rl_export", "prof-1")
        body = resp.json()
        assert json.loads(row.details_json) == {
            "dpo_pairs": body["dpo_pairs_count"],
            "sft": body["sft_positives_count"],
            "grpo": body["grpo_rewards_count"],
        }
        assert body["grpo_rewards_count"] == 2

    def test_hc_fas_004_export_fails_when_the_audit_cannot_be_written(self, tmp_path):
        """Positive control: HC-FAS-003 sends the same request with a working master: 200."""
        master = _failing_master()
        vault = _make_profile_db_with([_make_fb(rating=1)])
        with patch.object(feedback_api, "_DEFAULT_EXPORT_DIR", tmp_path / "rl"), \
                route_client(
                    feedback_api.router, "/feedback", profile_id="prof-1",
                    master_db=master, raise_server_exceptions=False,
                ) as client:
            async def _pdb():
                return vault

            client.app.dependency_overrides[get_profile_db_session] = _pdb
            resp = client.post("/feedback/export", json={"confirmed": True})

        assert resp.status_code == 500, resp.text
        master.commit.assert_awaited_once()

    def test_hc_fas_005_a_refused_export_writes_no_audit_row(self, tmp_path):
        master = make_master_db(tmp_path)
        with _feedback_client("prof-1", _make_profile_db_with([])) as client:
            use_master(client, master)
            unconfirmed = client.post("/feedback/export", json={"confirmed": False})
            empty = client.post("/feedback/export", json={"confirmed": True})

        assert (unconfirmed.status_code, empty.status_code) == (400, 404)
        assert audit_rows(master) == []


# ---------------------------------------------------------------------------
# API: stats
# ---------------------------------------------------------------------------

class TestFeedbackStats:
    def test_aggregates_correctly(self):
        rows = [
            _make_fb(rating=1, feedback_tags=["helpful"], model_name="m1"),
            _make_fb(rating=1, feedback_tags=["helpful"], model_name="m1"),
            _make_fb(rating=-1, feedback_tags=["inaccurate"], model_name="m2",
                     correction_text="Better"),
        ]

        db = _make_profile_db_with(rows)

        with _feedback_client("prof-1", db) as client:
            resp = client.get("/feedback/stats")

        assert resp.status_code == 200, resp.text
        stats = resp.json()
        assert stats["total_feedback"] == 3
        assert stats["positive_count"] == 2
        assert stats["negative_count"] == 1
        assert stats["correction_count"] == 1
        assert stats["tag_distribution"].get("helpful") == 2
        assert stats["tag_distribution"].get("inaccurate") == 1
        assert stats["model_distribution"].get("m1") == 2
        assert stats["model_distribution"].get("m2") == 1

    def test_empty_stats(self):
        db = _make_profile_db_with([])

        with _feedback_client("prof-1", db) as client:
            resp = client.get("/feedback/stats")

        assert resp.status_code == 200, resp.text
        assert resp.json()["total_feedback"] == 0


# ---------------------------------------------------------------------------
# Export: confirmation gate
# ---------------------------------------------------------------------------

class TestExportConfirmationGate:
    def test_export_requires_confirmed_true(self):
        db = AsyncMock()

        with _feedback_client("prof-1", db) as client:
            resp = client.post("/feedback/export", json={"confirmed": False})

        assert resp.status_code == 400, resp.text
        assert resp.json()["detail"] == "Export requires confirmed=true in the request body."
        db.execute.assert_not_called()

    def test_export_404_when_no_feedback(self):
        db = _make_profile_db_with([])

        with _feedback_client("prof-1", db) as client:
            resp = client.post("/feedback/export", json={"confirmed": True})

        assert resp.status_code == 404, resp.text
        # The handler's own 404, not the router's "Not Found" for an unmatched path.
        assert resp.json()["detail"] == "No feedback records found for this profile."

    def test_export_rejects_path_traversal(self):
        """HC-RL-PATH: output_dir outside allowed base rejected with 400."""
        db = _make_profile_db_with([])  # empty so we test path check before 404

        with _feedback_client("prof-test-1111-2222-3333", db) as client:
            resp = client.post(
                "/feedback/export",
                json={"confirmed": True, "output_dir": "../../../../etc"},
            )

        assert resp.status_code == 400, resp.text
        assert resp.json()["detail"] == (
            "output_dir must be within the allowed export directory."
        )
        db.execute.assert_not_called()


# ---------------------------------------------------------------------------
# rl_dataset: DPO pairing logic
# ---------------------------------------------------------------------------

class TestDPOPairingLogic:
    def test_correction_beats_positive(self, tmp_path):
        """
        When a negative turn has correction_text, it produces a DPO pair
        with chosen=correction_text (not the other positive response).
        """
        from modules.rl_dataset import export_rl_datasets

        prompt = "What is HbA1c?"
        neg = _make_record(
            rating=-1,
            prompt_snapshot=prompt,
            response_text="Wrong answer",
            correction_text="HbA1c measures average blood glucose over 3 months.",
        )
        pos = _make_record(
            rating=1,
            prompt_snapshot=prompt,
            response_text="Decent answer about HbA1c.",
        )

        result = export_rl_datasets([neg, pos], tmp_path, "prof-1")

        assert result.dpo_pairs_count == 1
        dpo_rows = [json.loads(l) for l in (tmp_path / "dpo_pairs.jsonl").read_text().splitlines()]
        assert len(dpo_rows) == 1
        assert dpo_rows[0]["chosen_source"] == "correction"
        assert "HbA1c measures" in dpo_rows[0]["chosen"]
        assert "Wrong answer" in dpo_rows[0]["rejected"]

    def test_positive_paired_with_negative_fallback(self, tmp_path):
        """
        When no correction exists, a positive and negative on the same prompt
        are paired together.
        """
        from modules.rl_dataset import export_rl_datasets

        prompt = "What is LDL?"
        pos = _make_record(rating=1, prompt_snapshot=prompt, response_text="LDL is bad cholesterol.")
        neg = _make_record(rating=-1, prompt_snapshot=prompt, response_text="LDL is good.")

        result = export_rl_datasets([pos, neg], tmp_path, "prof-1")

        assert result.dpo_pairs_count == 1
        row = json.loads((tmp_path / "dpo_pairs.jsonl").read_text().splitlines()[0])
        assert row["chosen_source"] == "positive_response"
        assert "bad cholesterol" in row["chosen"]
        assert "good" in row["rejected"]

    def test_positive_only_goes_to_sft(self, tmp_path):
        """
        A positive rating with no pairable negative should appear in sft_positives.jsonl.
        """
        from modules.rl_dataset import export_rl_datasets

        pos = _make_record(rating=1, prompt_snapshot="Unique prompt A", response_text="Great explanation.")
        result = export_rl_datasets([pos], tmp_path, "prof-1")

        assert result.dpo_pairs_count == 0
        assert result.sft_positives_count == 1
        row = json.loads((tmp_path / "sft_positives.jsonl").read_text().splitlines()[0])
        assert row["prompt"] == "Unique prompt A"
        assert "Great explanation" in row["completion"]

    def test_grpo_contains_all_records(self, tmp_path):
        """GRPO file should have one row per feedback record."""
        from modules.rl_dataset import export_rl_datasets

        records = [
            _make_record(rating=1, prompt_snapshot="P1", response_text="R1"),
            _make_record(rating=-1, prompt_snapshot="P2", response_text="R2"),
            _make_record(rating=1, prompt_snapshot="P3", response_text="R3"),
        ]
        result = export_rl_datasets(records, tmp_path, "prof-1")

        assert result.grpo_rewards_count == 3
        grpo_rows = [json.loads(l) for l in (tmp_path / "grpo_rewards.jsonl").read_text().splitlines()]
        rewards = [r["reward"] for r in grpo_rows]
        assert 1 in rewards
        assert -1 in rewards


# ---------------------------------------------------------------------------
# rl_dataset: redaction applied on export
# ---------------------------------------------------------------------------

class TestRedactionOnExport:
    def test_ssn_redacted_in_prompt(self, tmp_path):
        """SSN in prompt_snapshot must be scrubbed before writing."""
        from modules.rl_dataset import export_rl_datasets

        pos = _make_record(
            rating=1,
            prompt_snapshot="Patient SSN 123-45-6789 asked: What is glucose?",
            response_text="Glucose is blood sugar.",
        )
        export_rl_datasets([pos], tmp_path, "prof-1")

        sft_content = (tmp_path / "sft_positives.jsonl").read_text()
        assert "123-45-6789" not in sft_content
        assert "[SSN-REDACTED]" in sft_content

    def test_email_redacted_in_correction(self, tmp_path):
        """Email in correction_text must be scrubbed."""
        from modules.rl_dataset import export_rl_datasets

        neg = _make_record(
            rating=-1,
            prompt_snapshot="What is LDL?",
            response_text="LDL is cholesterol.",
            correction_text="Contact doctor@example.com for more info on LDL.",
        )
        export_rl_datasets([neg], tmp_path, "prof-1")

        dpo_content = (tmp_path / "dpo_pairs.jsonl").read_text()
        assert "doctor@example.com" not in dpo_content
        assert "[EMAIL-REDACTED]" in dpo_content

    def test_dob_redacted_in_prompt(self, tmp_path):
        """RL-REDACT-001: exports use the STRICT policy, so DOB (a strict-only
        rule the old 'standard' export missed) must be scrubbed. This test is
        the downgrade tripwire — it fails if anyone weakens the export policy
        back below strict."""
        from modules.rl_dataset import export_rl_datasets

        pos = _make_record(
            rating=1,
            prompt_snapshot="Patient DOB: 03/15/1985 asked: What is TSH?",
            response_text="TSH is thyroid-stimulating hormone.",
        )
        export_rl_datasets([pos], tmp_path, "prof-1")

        sft_content = (tmp_path / "sft_positives.jsonl").read_text()
        assert "03/15/1985" not in sft_content
        assert "REDACTED" in sft_content

    def test_address_redacted_in_response(self, tmp_path):
        """RL-REDACT-001: street addresses (strict-only rule) must be scrubbed."""
        from modules.rl_dataset import export_rl_datasets

        pos = _make_record(
            rating=1,
            prompt_snapshot="What is LDL?",
            response_text="Visit the lab at 456 Oak Ave. for a retest of LDL.",
        )
        export_rl_datasets([pos], tmp_path, "prof-1")

        sft_content = (tmp_path / "sft_positives.jsonl").read_text()
        assert "456 Oak Ave" not in sft_content
        assert "[ADDRESS-REDACTED]" in sft_content

    def test_mrn_redacted_in_prompt(self, tmp_path):
        """RL-REDACT-001: MRN identifiers must be scrubbed from exports."""
        from modules.rl_dataset import export_rl_datasets

        pos = _make_record(
            rating=1,
            prompt_snapshot="MRN: 8834412 asked about glucose",
            response_text="Glucose is blood sugar.",
        )
        export_rl_datasets([pos], tmp_path, "prof-1")

        sft_content = (tmp_path / "sft_positives.jsonl").read_text()
        assert "8834412" not in sft_content
        assert "[MRN-REDACTED]" in sft_content

    def test_iso_collection_dates_preserved(self, tmp_path):
        """ISO-8601 collection timestamps are the clinical signal — strict
        export redaction must NOT strip them."""
        from modules.rl_dataset import export_rl_datasets

        pos = _make_record(
            rating=1,
            prompt_snapshot="What was my glucose on 2025-05-01?",
            response_text="Your glucose collected 2025-05-01 was 95 mg/dL.",
        )
        export_rl_datasets([pos], tmp_path, "prof-1")

        sft_content = (tmp_path / "sft_positives.jsonl").read_text()
        assert "2025-05-01" in sft_content

    def test_redaction_count_reported(self, tmp_path):
        from modules.rl_dataset import export_rl_datasets

        rec = _make_record(
            rating=1,
            prompt_snapshot="SSN 111-22-3333 asks about TSH",
            response_text="TSH is thyroid-stimulating hormone.",
        )
        result = export_rl_datasets([rec], tmp_path, "prof-1")
        assert result.redacted_fields >= 1


# ---------------------------------------------------------------------------
# JSONL well-formedness
# ---------------------------------------------------------------------------

class TestJSONLWellFormed:
    def test_all_jsonl_files_parseable(self, tmp_path):
        from modules.rl_dataset import export_rl_datasets

        records = [
            _make_record(rating=1, prompt_snapshot="P1", response_text="R1"),
            _make_record(rating=-1, prompt_snapshot="P1", response_text="R2",
                         correction_text="Better R2"),
            _make_record(rating=1, prompt_snapshot="P2", response_text="R3"),
        ]
        result = export_rl_datasets(records, tmp_path, "prof-1")

        for jsonl_path in [result.dpo_path, result.sft_path, result.grpo_path]:
            content = Path(jsonl_path).read_text()
            for line in content.splitlines():
                if line.strip():
                    obj = json.loads(line)
                    assert isinstance(obj, dict)

    def test_metadata_json_valid(self, tmp_path):
        from modules.rl_dataset import export_rl_datasets

        rec = _make_record(rating=1, prompt_snapshot="P1", response_text="R1")
        result = export_rl_datasets([rec], tmp_path, "prof-1")

        meta = json.loads(Path(result.metadata_path).read_text())
        assert meta["schema_version"] == "1.0"
        assert "exported_at" in meta
        assert "total_feedback_records" in meta
        assert meta["total_feedback_records"] == 1

    def test_dpo_required_fields(self, tmp_path):
        from modules.rl_dataset import export_rl_datasets

        pos = _make_record(rating=1, prompt_snapshot="PROMPT", response_text="GOOD")
        neg = _make_record(rating=-1, prompt_snapshot="PROMPT", response_text="BAD")
        export_rl_datasets([pos, neg], tmp_path, "prof-1")

        row = json.loads((tmp_path / "dpo_pairs.jsonl").read_text().splitlines()[0])
        assert "prompt" in row
        assert "chosen" in row
        assert "rejected" in row

    def test_sft_required_fields(self, tmp_path):
        from modules.rl_dataset import export_rl_datasets

        rec = _make_record(rating=1, prompt_snapshot="P", response_text="R")
        export_rl_datasets([rec], tmp_path, "prof-1")

        row = json.loads((tmp_path / "sft_positives.jsonl").read_text().splitlines()[0])
        assert "prompt" in row
        assert "completion" in row

    def test_grpo_required_fields(self, tmp_path):
        from modules.rl_dataset import export_rl_datasets

        rec = _make_record(rating=1, prompt_snapshot="P", response_text="R")
        export_rl_datasets([rec], tmp_path, "prof-1")

        row = json.loads((tmp_path / "grpo_rewards.jsonl").read_text().splitlines()[0])
        assert "prompt" in row
        assert "response" in row
        assert "reward" in row
        assert row["reward"] == 1


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

class TestEdgeCases:
    def test_empty_records_produces_empty_files(self, tmp_path):
        from modules.rl_dataset import export_rl_datasets

        result = export_rl_datasets([], tmp_path, "prof-1")
        assert result.dpo_pairs_count == 0
        assert result.sft_positives_count == 0
        assert result.grpo_rewards_count == 0

    def test_records_without_prompt_snapshot_skipped(self, tmp_path):
        from modules.rl_dataset import FeedbackRecord, export_rl_datasets

        rec = FeedbackRecord(
            id=str(uuid.uuid4()),
            profile_id="prof-1",
            session_id="s1",
            turn_id="t1",
            rating=1,
            correction_text=None,
            feedback_tags=None,
            prompt_snapshot=None,   # missing
            response_text="Some response",
            model_name="m1",
            provider="p1",
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        result = export_rl_datasets([rec], tmp_path, "prof-1")
        assert result.grpo_rewards_count == 0

    def test_multiple_profiles_isolated(self, tmp_path):
        """Two profile exports to different dirs produce independent files."""
        from modules.rl_dataset import export_rl_datasets

        def _r(profile_id):
            from modules.rl_dataset import FeedbackRecord
            return FeedbackRecord(
                id=str(uuid.uuid4()),
                profile_id=profile_id,
                session_id="s1",
                turn_id=str(uuid.uuid4()),
                rating=1,
                correction_text=None,
                feedback_tags=None,
                prompt_snapshot="same prompt",
                response_text="response for " + profile_id,
                model_name="m",
                provider="p",
                created_at=_utcnow(),
                updated_at=_utcnow(),
            )

        r1 = export_rl_datasets([_r("prof-AAA")], tmp_path / "prof_a", "prof-AAA")
        r2 = export_rl_datasets([_r("prof-BBB")], tmp_path / "prof_b", "prof-BBB")
        assert r1.sft_path != r2.sft_path

        # Every file each export wrote, not only the SFT file. Each record's
        # response_text carries its own profile id, so a leak is visible in content.
        files_a = sorted((tmp_path / "prof_a").rglob("*"))
        files_b = sorted((tmp_path / "prof_b").rglob("*"))
        content_a = "".join(f.read_text(encoding="utf-8") for f in files_a if f.is_file())
        content_b = "".join(f.read_text(encoding="utf-8") for f in files_b if f.is_file())
        # Positive controls: the identifier survives redaction, so its absence below means something.
        assert "prof-AAA" in content_a
        assert "prof-BBB" in content_b
        assert "prof-AAA" not in content_b, "profile B's export holds a profile A identifier"
        assert "prof-BBB" not in content_a, "profile A's export holds a profile B identifier"
        assert r1.sft_positives_count == 1
        assert r2.sft_positives_count == 1
