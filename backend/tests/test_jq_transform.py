"""rain.core.jq_transform -- the JSON export screens' optional jq-filter
step. Pure function, no DB needed (mirrors test_platform_events_matching.
py's own reasoning for why its module gets a no-DB test file)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from rain.core.jq_transform import JqTransformError, apply_jq_filter

# docs/compliance-templates, two levels up from backend/tests -- see
# test_oscal_control_implementation_template below, which runs the
# packaged transformer for real rather than just trusting it compiles.
COMPLIANCE_TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "docs" / "compliance-templates"

ROWS = [
    {"Ticket Number": "INC-000001", "Severity": "high", "Title": "db down"},
    {"Ticket Number": "INC-000002", "Severity": "low", "Title": "typo on login page"},
]


def test_single_output_filter_is_used_as_is_not_wrapped():
    """map(...) produces exactly one output (the mapped array itself) --
    that should come back as the array, not a single-element list
    wrapping it, so a filter that reshapes the whole export round-trips
    as one JSON document."""
    result = apply_jq_filter(ROWS, "map({num: .[\"Ticket Number\"], sev: .Severity})")
    parsed = json.loads(result)
    assert parsed == [
        {"num": "INC-000001", "sev": "high"},
        {"num": "INC-000002", "sev": "low"},
    ]


def test_multi_output_filter_is_wrapped_in_an_array():
    """.[] produces one output per row -- several outputs, wrapped in a
    JSON array rather than left as N separate top-level values, since
    this always has to come back as exactly one JSON document to
    stream as the export's body."""
    result = apply_jq_filter(ROWS, ".[] | .Severity")
    assert json.loads(result) == ["high", "low"]


def test_zero_output_filter_is_an_empty_array():
    result = apply_jq_filter(ROWS, ".[] | select(.Severity == \"critical\")")
    assert json.loads(result) == []


def test_bare_dot_is_the_plain_export_unchanged():
    result = apply_jq_filter(ROWS, ".")
    assert json.loads(result) == ROWS


def test_invalid_syntax_raises_jq_transform_error_not_a_bare_valueerror():
    with pytest.raises(JqTransformError, match="did not compile"):
        apply_jq_filter(ROWS, "this is not [[[ valid jq")


def test_runtime_failure_raises_jq_transform_error():
    """A filter that compiles fine but fails against the actual data --
    e.g. treating a string field as a number -- is a *different* failure
    stage than a syntax error, and the error message says so."""
    with pytest.raises(JqTransformError, match="failed while running"):
        apply_jq_filter(ROWS, "map(.Severity + 1)")


def test_output_is_reindented_json_matching_render_json_style():
    """Not a strict requirement of the feature, just confirms the two
    JSON paths (filtered vs. plain exporter.render_json) produce the
    same *kind* of output -- indented, human-readable JSON, not a
    single unbroken line -- so a filtered export doesn't look
    conspicuously different from an unfiltered one for no functional
    reason."""
    result = apply_jq_filter(ROWS, ".")
    assert "\n" in result
    assert result.startswith("[\n")


def test_oscal_control_implementation_template():
    """docs/compliance-templates/transforms/oscal-control-implementation.jq, run
    against a JSON export shaped like security-control-register.rain's
    own asset type (same column headers a real export produces by
    default) -- exercises the packaged file itself, not a copy of its
    logic, so an edit that breaks it fails CI instead of only being
    caught the next time someone runs it by hand against a live
    tenant."""
    program = (COMPLIANCE_TEMPLATES_DIR / "transforms" / "oscal-control-implementation.jq").read_text()
    rows = [
        {
            "CI Number": "CI-000042",
            "Name": "Account Management",
            "Control ID": "AC-2",
            "Statement ID": "",
            "Implementation Status": "Implemented",
            "Narrative": "Accounts are provisioned via SSO with quarterly access review.",
            "Responsible Role": "System Owner",
            "Parameters": "Review frequency: quarterly",
            "Remarks": "",
        },
        {
            "CI Number": "CI-000043",
            "Name": "Access Enforcement part a",
            "Control ID": "AC-3",
            "Statement ID": "ac-3_smt.a",
            "Implementation Status": "Partially Implemented",
            "Narrative": "Enforced via RBAC on the tenant schema.",
            "Responsible Role": "",
            "Parameters": "",
            "Remarks": "",
        },
        {
            "CI Number": "CI-000044",
            "Name": "Access Enforcement part b",
            "Control ID": "AC-3",
            "Statement ID": "ac-3_smt.b",
            "Implementation Status": "Partially Implemented",
            "Narrative": "Session timeout enforced at 15 minutes.",
            "Responsible Role": "",
            "Parameters": "",
            "Remarks": "Compensating control pending",
        },
    ]
    result = json.loads(apply_jq_filter(rows, program))
    reqs = result["control-implementation"]["implemented-requirements"]
    assert [r["control-id"] for r in reqs] == ["ac-2", "ac-3"]

    ac2 = reqs[0]
    assert ac2["description"] == "Accounts are provisioned via SSO with quarterly access review."
    assert ac2["responsible-roles"] == [{"role-id": "system-owner"}]
    assert {"name": "implementation-status", "value": "implemented"} in ac2["props"]
    assert "statements" not in ac2  # single ungrouped row -> description, not a statements array

    ac3 = reqs[1]
    assert "description" not in ac3  # two rows sharing a control-id -> statements, not one description
    assert [s["statement-id"] for s in ac3["statements"]] == ["ac-3_smt.a", "ac-3_smt.b"]
    assert ac3["statements"][1]["remarks"] == "Compensating control pending"

    # Every uuid in the document is both present and unique -- OSCAL
    # requires global uniqueness, and this file's whole approach to
    # generating them (zero-padding each row's own CI Number rather
    # than a real UUID) is exactly the kind of thing that silently
    # collides if a future edit gets the slicing wrong.
    uuids = [ac2["uuid"]] + [s["uuid"] for s in ac3["statements"]] + [ac3["uuid"]]
    assert len(uuids) == len(set(uuids))
    for u in uuids:
        assert len(u) == 36 and u.count("-") == 4


def _scn_row(**overrides):
    row = {
        "Ticket Number": "CHG-000001", "Type": "change", "Title": "Bump base image",
        "Status": "open", "Severity": "low", "Asset": "", "Description": "",
        "Created": "2026-09-01",
        "SCN change type": "", "SCN categorization explanation": "", "SCN reason for change": "",
        "SCN customer impact": "", "SCN assessor name": "", "SCN related vulnerability": "",
        "SCN plan and timeline summary": "", "SCN planned start": "", "SCN planned completion": "",
        "SCN milestones (semicolon-separated: description | YYYY-MM-DD; description | YYYY-MM-DD)": "",
        "SCN impacted KSIs or Rev5 controls (comma-separated)": "",
        "SCN business or security impact analysis": "",
    }
    row.update(overrides)
    return row


def test_fedramp_scn_template():
    """docs/compliance-templates/transforms/fedramp-scn-export.jq, run against rows
    shaped like a Tickets export with fedramp-scn-fields.rain's own
    columns selected. Covers the exact bug caught building this file:
    an optional column left entirely blank (the common case -- most of
    these fields are optional) must not make the whole row vanish from
    the output. It did, the first time this was written: a helper that
    returned jq's `empty` for "no value" (instead of an empty array)
    sat inside a `+`-chain building the row's own object, and object
    construction with any `+` term equal to `empty` produces zero
    outputs for that *entire* object, not just a missing key -- same
    class of bug oscal-control-implementation.jq's own object
    construction had, independently, in this same session."""
    program = (COMPLIANCE_TEMPLATES_DIR / "transforms" / "fedramp-scn-export.jq").read_text()

    full = _scn_row(
        Description="Rotated the API signing key pair ahead of scheduled expiry.",
        **{
            "SCN change type": "Adaptive",
            "SCN reason for change": "Scheduled key rotation per policy.",
            "SCN plan and timeline summary": "Rotated during a maintenance window.",
            "SCN planned start": "2026-09-10",
            "SCN milestones (semicolon-separated: description | YYYY-MM-DD; description | YYYY-MM-DD)": "Generate new keys | 2026-09-10; Cutover | 2026-09-11",
            "SCN impacted KSIs or Rev5 controls (comma-separated)": "SC-12, SC-13",
        },
    )
    minimal = _scn_row(**{"Ticket Number": "CHG-000002"})
    non_change = _scn_row(**{"Ticket Number": "INC-000005", "Type": "incident", "Description": "db down"})

    result = json.loads(apply_jq_filter([full, minimal, non_change], program))

    # The incident row never shows up -- only "change"-typed tickets do.
    assert len(result) == 2

    notif = result[0]
    assert notif["changeDescription"] == "Rotated the API signing key pair ahead of scheduled expiry."
    assert notif["changeType"] == "Adaptive"
    assert notif["impactedControls"] == ["SC-12", "SC-13"]
    assert notif["planAndTimeline"]["summary"] == "Rotated during a maintenance window."
    assert notif["planAndTimeline"]["plannedStart"] == "2026-09-10"
    assert notif["planAndTimeline"]["milestones"] == [
        {"milestoneDescription": "Generate new keys", "targetDate": "2026-09-10"},
        {"milestoneDescription": "Cutover", "targetDate": "2026-09-11"},
    ]

    # The row with every SCN-specific column blank: this is the case
    # that used to make the whole row disappear. It must still produce
    # a notification, falling back to Title since Description is blank,
    # with every optional key simply absent rather than present-as-null.
    fallback = result[1]
    assert fallback == {"changeDescription": "Bump base image"}


def test_fedramp_scn_certification_package_uri_is_a_constant_to_edit():
    """certification_package_overview_uri is a jq-level def, not a
    column -- a per-CSP constant meant to be edited once in the file
    rather than repeated on every change ticket. Left blank (the
    packaged default), the key is omitted rather than emitted as ""
    or null, since an empty string wouldn't satisfy the schema's own
    format:"uri" requirement any better than omitting it would."""
    program = (COMPLIANCE_TEMPLATES_DIR / "transforms" / "fedramp-scn-export.jq").read_text()
    result = json.loads(apply_jq_filter([_scn_row()], program))
    assert "certificationPackageOverviewUri" not in result[0]

    edited = program.replace(
        'def certification_package_overview_uri: "";',
        'def certification_package_overview_uri: "https://acme.example.com/fedramp/overview.json";',
    )
    assert edited != program  # the replace actually matched something
    result = json.loads(apply_jq_filter([_scn_row()], edited))
    assert result[0]["certificationPackageOverviewUri"] == "https://acme.example.com/fedramp/overview.json"


def test_filter_cannot_read_the_process_environment(monkeypatch):
    """Filters are tenant-supplied: jq's env and $ENV must see nothing
    from the server process (APP_SECRET_KEY, DATABASE_URL, ...)."""
    monkeypatch.setenv("APP_SECRET_KEY", "do-not-leak")
    assert "do-not-leak" not in apply_jq_filter([], "env")
    assert "do-not-leak" not in apply_jq_filter([], "$ENV")
    assert json.loads(apply_jq_filter([], "env.APP_SECRET_KEY")) is None


def test_runaway_filter_is_stopped(monkeypatch):
    from rain.core import jq_transform

    monkeypatch.setattr(jq_transform, "JQ_TIMEOUT_SECONDS", 2)
    with pytest.raises(JqTransformError, match="stopped"):
        apply_jq_filter([], "def f: f; f")


def test_non_ascii_values_round_trip():
    result = json.loads(apply_jq_filter([{"Title": "Überprüfung ✓"}], ".[0].Title"))
    assert result == "Überprüfung ✓"


def test_compile_error_is_reported():
    with pytest.raises(JqTransformError, match="did not compile"):
        apply_jq_filter([], "map(")
