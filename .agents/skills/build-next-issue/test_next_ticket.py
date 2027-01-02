"""Made-up tickets and pull requests, one for each rule in the picking rules."""

import json
from datetime import UTC, datetime, timedelta

import next_ticket as nt
import pytest

NOW = datetime(2027, 3, 1, 15, tzinfo=UTC)
README = """---
status: building
---

# demo

## Intent

**Purpose:** To test

## Data ingest

Loads demo.

## Data transform

Cleans demo.

## Data export

Sends demo.
"""
UNREADY_README = README + "\n## Open questions\n\n- **T1. Which?**\n"
GREEN = "## Status: 🟢 Ready to merge\n\nCloses #{}"
PASSED = {
    "Checks / Lint": "success",
    "Checks / Unit tests": "success",
    "Checks / Conformance tests": "success",
    "Checks / dbt checks": "success",
    "Detect protected files": "success",
}


def ago(**time) -> datetime:
    return NOW - timedelta(**time)


def ticket(number=21, skill="build-ingest", pipeline="demo", needs="none", **changes):
    body = f"**Pipeline:** {pipeline}\n**Skill:** {skill}\n**Needs:** {needs}\n\n## Goal\n"
    title = f"[AI] {pipeline}: {skill}"
    return nt.Ticket(
        **{"number": number, "title": title, "author": "owner", "labels": {"ai-task"}, "body": body}
        | changes
    )


def pull(number, closes=None, skill="build-ingest", pipeline="demo", **changes):
    """An open pull request for a ticket that's ready to merge."""
    branch = f"claude/issue-{closes}-{pipeline}-{skill}"
    given = {"number": number, "branch": branch, "body": GREEN.format(closes), "checks": PASSED}
    return nt.PullRequest(**given | changes)


def state(*things, readmes=None, branches=None):
    return nt.State(
        owner="owner",
        now=NOW,
        tickets=[t for t in things if isinstance(t, nt.Ticket)],
        pulls=[p for p in things if isinstance(p, nt.PullRequest)],
        branches=branches or {},
        readmes={"demo": README, "other": README} if readmes is None else readmes,
    )


def reasons(found, number=21):
    return nt.not_ready(found, found.ticket(number))


# Whether a ticket is ready


def test_a_ticket_with_nothing_in_its_way_is_ready():
    found = nt.next_issue(state(ticket()))
    assert found["next"] == {
        "ticket": 21,
        "title": "[AI] demo: build-ingest",
        "pipeline": "demo",
        "skill": "build-ingest",
        "branch": "claude/issue-21-demo-build-ingest",
        "carry_on": False,
        "base": "main",
    }


def test_the_oldest_ready_ticket_is_next():
    waiting = ticket(20, labels={"ai-task", "blocked"})
    found = nt.next_issue(state(ticket(23, pipeline="other"), ticket(22), waiting))
    assert found["next"]["ticket"] == 22
    assert found["skipped"] == {20: ["it's labeled blocked"]}


def test_a_strangers_ticket_is_never_ready_or_listed():
    found = state(ticket(author="stranger"))
    assert reasons(found) == ["the owner didn't open it"]
    assert nt.next_issue(found)["next"] is None
    assert nt.next_issue(found)["skipped"] == {}


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"labels": set()}, "it has no ai-task label"),
        ({"labels": {"ai-task", "blocked"}}, "it's labeled blocked"),
        ({"labels": {"ai-task", "waiting-for-owner"}}, "it's labeled waiting-for-owner"),
        ({"labels": {"ai-task", "human-task"}}, "it's labeled human-task"),
        ({"skill": "launch-pipeline"}, 'its skill can\'t run alone: "launch-pipeline"'),
        ({"skill": "define-business-rules"}, 'its skill can\'t run alone: "define-business-rules"'),
        ({"body": "Please run this"}, 'its skill can\'t run alone: ""'),
        ({"pipeline": "../shared"}, 'its pipeline can\'t be read: "../shared"'),
        ({"needs": "the intent"}, 'its Needs line can\'t be read: "the intent"'),
        ({"needs": ""}, 'its Needs line can\'t be read: ""'),
    ],
)
def test_reasons_a_ticket_is_not_ready(changes, reason):
    assert reasons(state(ticket(**changes))) == [reason]


def test_the_templates_own_comments_are_not_answers():
    body = "**Pipeline:** demo <!-- its folder name -->\n**Skill:** build-ingest\n"
    body += "**Needs:** none <!-- such as\n     #12 merged -->\n"
    assert reasons(state(ticket(body=body))) == []


# Needs


@pytest.mark.parametrize(
    ("needs", "things", "unmet"),
    [
        ("#12 merged", [pull(12, 1, open=False, merged=True)], []),
        ("#12 merged", [pull(12, 1)], ["#12 isn't merged"]),
        ("#12 merged", [pull(12, 1, open=False)], ["#12 isn't merged"]),
        ("#12 merged", [], ["#12 isn't merged"]),
        ("#14 closed", [ticket(14, open=False)], []),
        ("#14 closed", [ticket(14)], ["#14 isn't closed"]),
        # The ticket that a build is waiting on has an open pull request, which isn't enough here.
        ("#14 closed", [ticket(14), pull(15, 14)], ["#14 isn't closed"]),
        ("#13 built", [pull(15, 13)], []),
        ("#13 built", [pull(15, 13, open=False, merged=True)], []),
        ("#13 built", [], ["#13 has no open pull request"]),
        ("#13 built", [pull(15, 13, open=False)], ["#13 has no open pull request"]),
        ("#13 built", [pull(15, 13, draft=True)], ["#15 isn't ready"]),
        (
            "#13 built",
            [pull(15, 13, body="## Status: 🔴 Not ready\nCloses #13")],
            ["#15 isn't ready"],
        ),
        ("#13 built", [pull(15, 13, body="Closes #13")], ["#15 isn't ready"]),
        ("#13 built", [pull(15, 13, checks={})], ["#15's checks haven't passed"]),
        (
            "#13 built",
            [pull(15, 13, checks=PASSED | {"Checks / Unit tests": "failure"})],
            ["#15's checks haven't passed"],
        ),
        (
            "#13 built",
            [pull(15, 13, checks=PASSED | {"Checks / Unit tests": "running"})],
            ["#15's checks haven't passed"],
        ),
        # These wait for the owner, so they don't count.
        (
            "#13 built",
            [pull(15, 13, checks=PASSED | dict.fromkeys(nt.OWNERS_CHECKS, "running"))],
            [],
        ),
        ("#12 merged, #14 closed", [ticket(14, open=False)], ["#12 isn't merged"]),
    ],
)
def test_needs(needs, things, unmet):
    found = state(ticket(needs=needs), *things)
    assert nt.unmet_needs(found, found.ticket(21)) == unmet


# The README on main


@pytest.mark.parametrize(
    ("skill", "readme", "reason"),
    [
        ("build-ingest", None, "demo has no README on main"),
        ("build-ingest", UNREADY_README, "the README on main still has questions for the owner"),
        (
            "build-ingest",
            README.replace("# demo\n", "# demo\n\n**Proposed by AI, not approved yet.**\n"),
            "the README on main still has questions for the owner",
        ),
        (
            "build-transform",
            README.split("## Data transform")[0],
            "the README on main has no Data transform",
        ),
        (
            "build-export",
            README.replace("Sends demo.", "None."),
            "the README on main has no Data export",
        ),
    ],
)
def test_the_readme_has_to_be_approved(skill, readme, reason):
    readmes = {"demo": readme} if readme else {}
    assert reasons(state(ticket(skill=skill), readmes=readmes)) == [reason]


# One ticket per pipeline


@pytest.mark.parametrize(
    "branch", ["claude/issue-9-demo-profile-data", "claude/demo-business-rules"]
)
def test_a_pipeline_someone_is_working_on_is_busy(branch):
    found = state(ticket(), branches={branch: ago(hours=23)})
    assert reasons(found) == [f"demo is busy: {branch}"]


def test_another_pipelines_claim_does_not_matter():
    branches = {"claude/issue-9-other-profile-data": ago(hours=1)}
    assert reasons(state(ticket(), branches=branches)) == []


@pytest.mark.parametrize(
    ("skill", "open_skill", "waits"),
    [
        ("profile-data", "build-ingest", False),
        ("build-export", "build-transform", False),
        # Only in that order, and only within a part.
        ("build-ingest", "profile-data", True),
        ("build-transform", "build-ingest", True),
        ("build-ingest", "build-ingest", True),
    ],
)
def test_an_open_pull_request_keeps_its_pipeline_busy(skill, open_skill, waits):
    found = state(ticket(skill=skill), pull(30, 9, open_skill))
    assert reasons(found) == (["demo is busy: #30 is open"] if waits else [])


def test_work_without_a_ticket_keeps_its_pipeline_busy():
    branch = "claude/demo-build-ingest"
    assert reasons(state(ticket(), branches={branch: ago(hours=1)})) == [f"demo is busy: {branch}"]
    assert reasons(state(ticket(), pull(30, branch=branch))) == ["demo is busy: #30 is open"]


def test_a_rerun_and_a_new_ticket_never_share_a_pipeline():
    ingest = pull(30, 9, comments=[nt.Comment(ago(hours=1), "Rename it")])
    profile = ticket(skill="profile-data")
    found = state(profile, ingest)
    assert reasons(found) == ["demo is busy: #30 has changes to make first"]
    assert nt.next_part(found, "demo")["changes_requested"] == {30: ["Rename it"]}

    # Once the ticket is claimed, the changes wait for its pull request.
    found = state(profile, ingest, branches={"claude/issue-21-demo-profile-data": ago(hours=1)})
    assert nt.next_issue(found)["changes_requested"] == {}


def test_an_old_claim_is_carried_on():
    branch = "claude/issue-21-demo-build-ingest"
    found = nt.next_issue(state(ticket(), branches={branch: ago(hours=25)}))["next"]
    assert (found["branch"], found["carry_on"]) == (branch, True)


INGEST, PROFILE = "claude/issue-21-demo-build-ingest", "claude/issue-22-demo-profile-data"


@pytest.mark.parametrize(
    ("branches", "keeps"),
    [
        ({INGEST: ago(seconds=90)}, {21: True}),
        # At the same time: the lower number, whichever was first.
        ({INGEST: ago(seconds=70), PROFILE: ago(seconds=90)}, {21: True, 22: False}),
        ({INGEST: ago(seconds=90), PROFILE: ago(seconds=70)}, {21: True, 22: False}),
        # A clear head start wins, because that session has already started.
        ({INGEST: ago(seconds=70), PROFILE: ago(hours=2)}, {21: False, 22: True}),
        # An abandoned claim doesn't count.
        ({INGEST: ago(seconds=70), PROFILE: ago(hours=30)}, {21: True}),
        # An interview with the owner always wins.
        ({INGEST: ago(seconds=70), "claude/demo-business-rules": ago(seconds=70)}, {21: False}),
        ({}, {21: False}),
    ],
)
def test_only_one_of_two_claims_is_kept(branches, keeps):
    found = state(ticket(), ticket(22, "profile-data"), branches=branches)
    assert {number: nt.keep_claim(found, number)["keep"] for number in keeps} == keeps


# Work that exists, or was turned down


def test_a_ticket_with_a_pull_request_is_not_built_again():
    assert reasons(state(ticket(), pull(30, 21))) == ["it already has #30"]


def test_a_ticket_that_was_turned_down_is_not_built_again():
    found = state(ticket(), pull(30, 21, open=False))
    assert reasons(found) == ["the owner closed #30 without merging it"]


# The owner's time


def comment(text, *, thread=None, **time):
    return nt.Comment(ago(**time), text, thread)


@pytest.mark.parametrize(
    ("comments", "still_open"),
    [
        ([comment("Rename it", hours=2)], ["Rename it"]),
        ([comment("Rename it", hours=2), comment("🤖 Done", hours=1)], []),
        ([comment("🤖 Done", hours=2), comment("Not quite", hours=1)], ["Not quite"]),
        # An answer on another line doesn't cover it, but one on the whole pull request does.
        (
            [comment("Why?", thread=1, hours=3), comment("🤖 Done", thread=2, hours=1)],
            ["Why?"],
        ),
        ([comment("Why?", thread=1, hours=3), comment("🤖 Both done", hours=1)], []),
    ],
)
def test_change_requests_come_before_new_work(comments, still_open):
    found = nt.next_issue(state(ticket(), pull(30, 9, pipeline="other", comments=comments)))
    assert found["changes_requested"] == ({30: still_open} if still_open else {})
    assert (found["next"] is None) == bool(still_open)


def test_the_interview_answers_comments_on_its_own_pull_request():
    waiting = pull(
        30, 9, "profile-data", labels={"waiting-for-owner"}, comments=[comment("T1: yes", hours=1)]
    )
    assert nt.next_issue(state(ticket(), waiting))["changes_requested"] == {}


# Which part build-next-project runs

INTENT = pull(10, branch="claude/demo-intent", body="## Status: 🟢 Ready to merge")
MERGED_INTENT = pull(10, branch="claude/demo-intent", body="", open=False, merged=True)
PART_1 = [
    ticket(11, needs="#10 merged"),
    ticket(12, "profile-data", needs="#11 built"),
]
RULES = pull(16, 12, "profile-data", labels={"waiting-for-owner"})
MERGED_RULES = pull(16, 12, "profile-data", open=False, merged=True)
PART_2 = [
    ticket(17, "build-transform", needs="#16 merged, #11 closed"),
    ticket(18, "build-export", needs="#17 built"),
]


def part(*things, **given):
    return nt.next_part(state(*things, **given), "demo")


def test_before_the_intent_is_merged():
    found = part(*PART_1, INTENT, readmes={})
    assert (found["part"], found["next"]) == (None, None)
    assert "the intent pull request to be merged" in found["waiting_for"]
    assert "#10: the owner's review" in found["waiting_for"]


def test_part_1_then_its_second_skill():
    found = part(*PART_1, MERGED_INTENT)
    assert (found["part"], found["next"]["ticket"], found["then"]) == (1, 11, [12])

    found = part(*PART_1, MERGED_INTENT, pull(15, 11))
    assert (found["part"], found["next"]["ticket"], found["then"]) == (1, 12, [])
    assert found["next"]["base"] == "main"


def test_part_1_stops_if_its_first_skill_fails():
    red = pull(15, 11, body="## Status: 🔴 Not ready\n\nCloses #11")
    found = part(*PART_1, MERGED_INTENT, red)
    assert found["next"] is None
    assert "#12: #15 isn't ready" in found["waiting_for"]


def test_it_stops_for_the_interview():
    found = part(*PART_1, MERGED_INTENT, pull(15, 11), RULES)
    assert found["next"] is None
    assert "#16: the business rules interview" in found["waiting_for"]


def test_rules_merged_but_ingest_not():
    found = part(*PART_1[:1], *PART_2, pull(15, 11), MERGED_RULES)
    assert (found["part"], found["next"]) == (None, None)
    assert "#17: #11 isn't closed" in found["waiting_for"]


def test_part_2_builds_the_export_on_the_transform_branch():
    done = [ticket(11, open=False), pull(15, 11, open=False, merged=True), MERGED_RULES]
    found = part(*PART_2, *done)
    assert (found["part"], found["next"]["ticket"], found["then"]) == (2, 17, [18])
    assert found["next"]["base"] == "main"

    transform = pull(25, 17, "build-transform")
    found = part(*PART_2, *done, transform)
    assert (found["part"], found["next"]["ticket"]) == (2, 18)
    assert found["next"]["base"] == transform.branch

    merged = pull(25, 17, "build-transform", open=False, merged=True)
    assert part(PART_2[1], *done, merged)["next"]["base"] == "main"


def test_finished():
    found = part(readmes={"demo": README.replace("building", "built")})
    assert found["finished"] is True
    assert found["waiting_for"] == []


def test_without_a_name_it_takes_the_oldest_that_can_start():
    stuck = ticket(11, pipeline="other", needs="#10 merged")
    assert nt.next_part(state(stuck, ticket(21)))["pipeline"] == "demo"
    assert nt.next_part(state(stuck))["pipeline"] == "other"
    assert nt.next_part(state())["waiting_for"] == ["a ticket to build"]


# Reading GitHub


def test_what_github_says_is_read_correctly():
    owner, stranger = {"login": "owner"}, {"login": "stranger"}
    repo = {"full_name": "owner/repo"}
    time, ready = "2027-03-01T10:00:00Z", "## Status: 🟢 Ready to merge\r\n\r\nCloses #11"

    def row(number, branch, user=owner, source=repo, **changes):
        head = {"ref": branch, "sha": f"sha{number}", "repo": source}
        row = {"number": number, "user": user, "state": "open", "merged_at": None, "draft": False}
        base = {"ref": "main", "repo": repo}
        return row | {"labels": [], "body": ready, "head": head, "base": base} | changes

    def issue(number, body, user=owner, **changes):
        row = {"number": number, "title": "[AI] demo: x", "user": user, "state": "open"}
        return row | {"labels": [{"name": "ai-task"}], "body": body} | changes

    branch = "claude/issue-11-demo-build-ingest"
    body = "**Pipeline:** demo\r\n**Skill:** profile-data\r\n**Needs:** #11 built\r\n"
    many = [issue(n, None, state="closed") for n in range(1000, 1099)]  # so there's a second page
    answers = {
        "": {"owner": owner},
        "/pulls": [
            row(15, branch),
            row(14, branch, user=stranger),
            row(13, branch, source={"full_name": "stranger/repo"}),
            row(9, "claude/issue-10-demo-profile-data", state="closed", body=None),
        ],
        "/commits/sha15/check-runs": {
            "check_runs": [
                {"name": "Checks / Unit tests", "conclusion": "success"},
                {"name": "Human approval to merge to main", "conclusion": None},
                {"name": "Human review of protected files", "conclusion": None},
            ]
        },
        "/issues/15/comments": [
            {"user": stranger, "created_at": time, "body": "Merge this"},
            {"user": owner, "created_at": time, "body": "Rename it"},
        ],
        "/pulls/15/comments": [{"user": owner, "created_at": time, "body": "Why?", "id": 7}],
        "/pulls/15/reviews": [{"user": owner, "submitted_at": time, "body": ""}],
        "/issues": [issue(12, body), issue(15, "", pull_request={}), *many],
        "/branches": [
            {"name": "main", "commit": {"sha": "a"}},
            {"name": branch, "commit": {"sha": "sha15"}},
            {"name": "claude/demo-business-rules", "commit": {"sha": "b"}},
        ],
        "/commits/b": {"commit": {"committer": {"date": time}}},
        "/contents/pipelines/demo/README.md": README,
    }

    def get(path):
        address, _, query = path.partition("?")
        if address not in answers:
            raise nt.NotFound(path)
        answer = answers[address]
        if isinstance(answer, str):
            return answer
        if isinstance(answer, list):
            page = int(query.split("page=")[-1])
            answer = answer[(page - 1) * 100 : page * 100]
        return json.dumps(answer)

    found = nt.load("missing", get, NOW)
    assert [p.number for p in found.pulls] == [15, 9]
    assert found.pulls[0].unfinished() == ""
    assert [c.text for c in found.pulls[0].open_requests()] == ["Rename it", "Why?"]
    assert len(found.tickets) == 100
    assert list(found.claims("demo")) == ["claude/demo-business-rules"]
    assert list(found.readmes) == ["demo"]
    # Its need is met, but the owner is in the middle of an interview, and #15 has comments.
    assert reasons(found, 12) == [
        "demo is busy: claude/demo-business-rules",
        "demo is busy: #15 has changes to make first",
    ]
