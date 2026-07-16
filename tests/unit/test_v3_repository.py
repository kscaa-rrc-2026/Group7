from __future__ import annotations

from datetime import date

from msme_cashflow_app_v3.db.repository import list_plan_versions, record_governance_event, save_plan_version


def test_v3_plan_versions_and_governance_events_persist(tmp_path) -> None:
    database_path = tmp_path / "v3_store.db"

    version_id = save_plan_version(database_path, "FY2026 Approved Budget", "approved_budget", date(2026, 7, 11), 12, status="draft")
    record_governance_event(database_path, "FY2026 Approved Budget", "control_run", "CFO", {"failed_controls": 0})
    versions = list_plan_versions(database_path)

    assert version_id == 1
    assert len(versions.index) == 1
    assert versions.iloc[0]["version_type"] == "approved_budget"
