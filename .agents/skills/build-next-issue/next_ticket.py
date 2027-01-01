"""Says what can be built next, by the rules in standards/docs/process.md. Changes nothing.

uv run python .agents/skills/build-next-issue/next_ticket.py                     the next ticket
    ... --claimed 21        after pushing that ticket's branch: whether to keep it
    ... --project           which part of a pipeline is next. Add a name to choose the pipeline

Only the repo owner's tickets, pull requests and comments count, because anyone can post in a
public repo.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

ROBOT = "🤖"  # starts every comment an agent writes, since it posts from the owner's account
MAX_WAITING = 3  # open pull requests, before new work has to wait
CLAIM_LASTS = timedelta(hours=24)
RACE = timedelta(minutes=1)  # two claims closer together than this were made at the same time
PARTS = {1: ("build-ingest", "profile-data"), 2: ("build-transform", "build-export")}
SKILLS = PARTS[1] + PARTS[2]  # safe to run alone, in the order a pipeline needs them
# The README section that each skill builds from.
SECTIONS = dict(
    zip(SKILLS, ("Data ingest", "Data ingest", "Data transform", "Data export"), strict=True)
)
WAITS = ("blocked", "waiting-for-owner", "human-task")
# Checks that don't pass until the owner acts, so they say nothing about the work.
OWNERS_CHECKS = {"Open questions", "Manual approval"}

NAME = r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*"
TICKET_BRANCH = re.compile(rf"claude/issue-(\d+)-({NAME})-({'|'.join(SKILLS)})(?:-\d+)?")
OTHER_BRANCH = re.compile(rf"claude/({NAME})-(?:intent|business-rules|launch)")


@dataclass
class Ticket:
    number: int
    title: str
    author: str
    open: bool = True
    labels: set[str] = field(default_factory=set)
    body: str = ""
    # Pull requests that were turned down, and that a 🤖 comment on the ticket asked about.
    asked_about: set[int] = field(default_factory=set)

    def line(self, label: str) -> str:
        """The value of a line such as "**Skill:** build-ingest"."""
        text = re.sub(r"<!--.*?-->", "", self.body, flags=re.DOTALL)
        found = re.search(rf"^\*\*{label}:\*\*[ \t]*(.*)$", text, re.MULTILINE)
        return found[1].strip(" `").removesuffix(".") if found else ""

    @property
    def pipeline(self) -> str:
        return self.line("Pipeline")

    @property
    def skill(self) -> str:
        return self.line("Skill")


@dataclass
class Comment:
    when: datetime
    text: str
    thread: int | None = None  # the first comment of its thread, for comments on a line of code


@dataclass
class PullRequest:
    number: int
    branch: str
    base: str = "main"
    open: bool = True
    merged: bool = False
    draft: bool = False
    labels: set[str] = field(default_factory=set)
    body: str = ""
    checks: dict[str, str] = field(default_factory=dict)  # each check's result
    comments: list[Comment] = field(default_factory=list)  # the owner's and agents' only

    def closes(self, ticket: int) -> bool:
        return ticket in {int(n) for n in re.findall(r"\bCloses #(\d+)\b", self.body, re.I)}

    def is_for(self, ticket: int) -> bool:
        branch = TICKET_BRANCH.fullmatch(self.branch)
        return self.closes(ticket) or bool(branch and int(branch[1]) == ticket)

    def unfinished(self) -> str:
        """Why the work on an open pull request can't be built on yet, or "" if it can."""
        status = re.search(r"^## Status:(.*)$", self.body, re.MULTILINE)
        # The template makes it 🔴 when a dev run failed or wasn't run, so this covers that too.
        if self.draft or not status or not re.search("🟡|🟢", status[1]):
            return f"#{self.number} isn't ready"
        results = {name: result for name, result in self.checks.items() if not _owners(name)}
        if not results or not set(results.values()) <= {"success", "skipped", "neutral"}:
            return f"#{self.number}'s checks haven't passed"
        return ""

    def open_requests(self) -> list[Comment]:
        """The owner's comments that no 🤖 comment has answered yet."""
        answers = [c for c in self.comments if c.text.startswith(ROBOT)]
        return [
            c
            for c in self.comments
            if not c.text.startswith(ROBOT)
            # An answer in another thread is about something else.
            and not any(a.when > c.when and a.thread in (None, c.thread) for a in answers)
        ]


def _owners(check: str) -> bool:
    return check.rsplit(" / ", 1)[-1] in OWNERS_CHECKS


@dataclass
class Schedule:
    pipeline: str
    state: str
    last_result: str = ""
    last_run: int | None = None


@dataclass
class State:
    """What GitHub says now."""

    owner: str
    now: datetime
    tickets: list[Ticket] = field(default_factory=list)
    pulls: list[PullRequest] = field(default_factory=list)
    branches: dict[str, datetime] = field(default_factory=dict)  # claude/ ones: last commit
    readmes: dict[str, str] = field(default_factory=dict)  # each pipeline's, on main
    schedules: list[Schedule] = field(default_factory=list)

    def ticket(self, number: int) -> Ticket | None:
        return next((t for t in self.tickets if t.number == number), None)

    def pulls_for(self, ticket: int) -> list[PullRequest]:
        return sorted((p for p in self.pulls if p.is_for(ticket)), key=lambda p: p.number)

    def claims(self, pipeline: str) -> dict[str, datetime]:
        """Branches for this pipeline that have no pull request yet: work that's under way."""
        used = {pull.branch for pull in self.pulls}
        return {
            branch: when
            for branch, when in self.branches.items()
            if branch not in used and _pipeline_of(branch) == pipeline
        }

    def fresh(self, when: datetime) -> bool:
        return self.now - when < CLAIM_LASTS


def _pipeline_of(branch: str) -> str:
    if match := TICKET_BRANCH.fullmatch(branch):
        return match[2]
    match = OTHER_BRANCH.fullmatch(branch)
    return match[1] if match else ""


def _ticket_of(branch: str) -> int:
    """A branch's ticket, or 0 if it has none, such as an interview with the owner."""
    match = TICKET_BRANCH.fullmatch(branch)
    return int(match[1]) if match else 0


def trusted(state: State, ticket: Ticket) -> bool:
    return ticket.author == state.owner and "ai-task" in ticket.labels


def unmet_needs(state: State, ticket: Ticket) -> list[str]:
    """What a ticket's **Needs:** line is still waiting for."""
    line = ticket.line("Needs")
    if line.lower() == "none":
        return []
    needs = [
        re.fullmatch(r"#(\d+) (merged|built|closed)", part.strip()) for part in line.split(",")
    ]
    if None in needs:
        return [f'its Needs line can\'t be read: "{line}"']
    unmet = []
    for need in needs:
        assert need
        number, word = int(need[1]), need[2]
        if word == "merged":
            met = any(p.number == number and p.merged for p in state.pulls)
            reason = "" if met else f"#{number} isn't merged"
        elif word == "closed":
            other = state.ticket(number)
            reason = "" if other and not other.open else f"#{number} isn't closed"
        else:
            reason = _not_built(state, number)
        if reason:
            unmet.append(reason)
    return unmet


def _not_built(state: State, number: int) -> str:
    pulls = [p for p in state.pulls if p.closes(number)]
    if any(p.merged for p in pulls):
        return ""
    waiting = [p.unfinished() for p in pulls if p.open]
    if not waiting:
        return f"#{number} has no open pull request"
    return "" if "" in waiting else waiting[0]


def readme_problem(state: State, pipeline: str, skill: str) -> str:
    """Why a skill can't build from the README on main, or "" if it can."""
    readme = state.readmes.get(pipeline, "")
    if not readme:
        return f"{pipeline} has no README on main"
    if re.search(r"^## Open questions", readme, re.MULTILINE) or "**Proposed by AI" in readme:
        return "the README on main still has questions for the owner"
    section = re.search(rf"^## {SECTIONS[skill]}\n(.*?)(?=^## |\Z)", readme, re.M | re.S)
    if not section or section[1].strip() in ("", "None."):
        return f"the README on main has no {SECTIONS[skill]}"
    return ""


def turned_down(state: State, ticket: Ticket) -> int | None:
    """The ticket's last pull request, if the owner closed it and hasn't been asked why yet."""
    pulls = state.pulls_for(ticket.number)
    if not pulls or pulls[-1].open or pulls[-1].merged:
        return None
    return None if pulls[-1].number in ticket.asked_about else pulls[-1].number


def waiting_pulls(state: State) -> list[int]:
    return [p.number for p in state.pulls if p.open and p.branch.startswith("claude/")]


def not_ready(state: State, ticket: Ticket, *, check_room: bool = True) -> list[str]:
    """Every reason not to start a ticket now. None means it's ready."""
    if ticket.author != state.owner:
        return ["the owner didn't open it"]
    reasons = []
    if "ai-task" not in ticket.labels:
        reasons.append("it has no ai-task label")
    reasons += [f"it's labeled {label}" for label in WAITS if label in ticket.labels]
    if ticket.skill not in SKILLS:
        return [*reasons, f'its skill can\'t run alone: "{ticket.skill}"']
    if not re.fullmatch(NAME, ticket.pipeline):
        return [*reasons, f'its pipeline can\'t be read: "{ticket.pipeline}"']
    reasons += unmet_needs(state, ticket)
    if problem := readme_problem(state, ticket.pipeline, ticket.skill):
        reasons.append(problem)
    for branch, when in state.claims(ticket.pipeline).items():
        if state.fresh(when):
            reasons.append(f"{ticket.pipeline} is busy: {branch}")
    if built := [p.number for p in state.pulls_for(ticket.number) if p.open or p.merged]:
        reasons.append(f"it already has #{built[-1]}")
    if closed := turned_down(state, ticket):
        reasons.append(f"the owner closed #{closed} without merging it")
    if check_room and len(waiting_pulls(state)) >= MAX_WAITING:
        reasons.append(f"{len(waiting_pulls(state))} pull requests are waiting for the owner")
    return reasons


def plan(state: State, ticket: Ticket) -> dict:
    """How to start a ticket: which branch, and what it starts from."""
    name = f"claude/issue-{ticket.number}-{ticket.pipeline}-{ticket.skill}"
    mine = [b for b in state.claims(ticket.pipeline) if _ticket_of(b) == ticket.number]
    branch, attempt = name, 1
    while branch in state.branches and branch not in mine or _used(state, branch):
        attempt += 1
        branch = f"{name}-{attempt}"
    base = "main"
    if ticket.skill == "build-export":
        for pull in state.pulls:
            match = TICKET_BRANCH.fullmatch(pull.branch)
            if pull.open and match and match.group(2, 3) == (ticket.pipeline, "build-transform"):
                base = pull.branch
    return {
        "ticket": ticket.number,
        "title": ticket.title,
        "pipeline": ticket.pipeline,
        "skill": ticket.skill,
        "branch": mine[0] if mine else branch,
        "carry_on": bool(mine),  # from a session that stopped over 24 hours ago
        "base": base,
    }


def _used(state: State, branch: str) -> bool:
    return any(pull.branch == branch for pull in state.pulls)


def open_tickets(state: State) -> list[Ticket]:
    return sorted((t for t in state.tickets if t.open), key=lambda t: t.number)


def next_issue(state: State) -> dict:
    """What one run of build-next-issue should do."""
    tickets = [t for t in open_tickets(state) if t.author == state.owner]
    tickets = [t for t in tickets if t.title.startswith("[AI]") or "ai-task" in t.labels]
    reasons = {t.number: not_ready(state, t) for t in tickets}
    ready = [t for t in tickets if not reasons[t.number]]
    requests = {
        p.number: [c.text for c in p.open_requests()]
        for p in state.pulls
        if p.open and p.branch.startswith("claude/") and "waiting-for-owner" not in p.labels
    }
    requests = {number: found for number, found in requests.items() if found}
    return {
        "schedule_problems": schedule_problems(state),
        "changes_requested": requests,  # if there are any, make them and start nothing new
        "next": plan(state, ready[0]) if ready and not requests else None,
        "ask_why": {
            t.number: closed
            for t in tickets
            if "blocked" not in t.labels and trusted(state, t) and (closed := turned_down(state, t))
        },
        "skipped": {number: found for number, found in reasons.items() if found},
        "waiting_for_owner": waiting_pulls(state),
    }


def keep_claim(state: State, number: int) -> dict:
    """Whether to go on with a ticket whose branch was just pushed, if another claim came too."""
    ticket = state.ticket(number)
    claims = state.claims(ticket.pipeline) if ticket else {}
    mine = next((when for branch, when in claims.items() if _ticket_of(branch) == number), None)
    if mine is None:
        return {"keep": False, "reason": f"#{number} has no claim. Push its branch first"}
    for branch, when in claims.items():
        other = _ticket_of(branch)
        if other == number or not state.fresh(when):
            continue
        # The other session may have looked before this claim was there, so a clear head start wins.
        # Otherwise it's the lower number. 0 is an interview with the owner, which comes first.
        same_time = abs(mine - when) <= RACE
        if (same_time and other < number) or (not same_time and when < mine):
            return {"keep": False, "reason": f"{branch} has {ticket.pipeline if ticket else ''}"}
    return {"keep": True, "reason": ""}


def next_part(state: State, pipeline: str = "") -> dict:
    """Which part of a pipeline build-next-project should run."""
    if not pipeline:
        # The oldest ticket that can start. If none can, the oldest one's pipeline says why.
        waiting = [t for t in open_tickets(state) if trusted(state, t) and t.skill in SKILLS]
        ready = [t for t in waiting if not not_ready(state, t, check_room=False)]
        if not waiting:
            return {"pipeline": None, "part": None, "waiting_for": ["a ticket to build"]}
        pipeline = (ready or waiting)[0].pipeline

    tickets = [
        t
        for t in open_tickets(state)
        if trusted(state, t) and t.pipeline == pipeline and t.skill in SKILLS
    ]
    tickets.sort(key=lambda t: SKILLS.index(t.skill))
    unbuilt = [t for t in tickets if not any(p.open or p.merged for p in state.pulls_for(t.number))]
    reasons = {t.number: not_ready(state, t, check_room=False) for t in unbuilt}
    result = {"pipeline": pipeline, "part": None, "next": None, "then": [], "waiting_for": []}
    for part, skills in PARTS.items():
        todo = [t for t in unbuilt if t.skill in skills]
        if ready := [t for t in todo if not reasons[t.number]]:
            first = ready[0]
            rest = [t.number for t in todo[todo.index(first) + 1 :]]
            return {**result, "part": part, "next": plan(state, first), "then": rest}

    if pipeline not in state.readmes:
        result["waiting_for"].append("the intent pull request to be merged")
    for pull in state.pulls:
        if pull.open and _pipeline_of(pull.branch) == pipeline:
            interview = "waiting-for-owner" in pull.labels
            what = "the business rules interview" if interview else "the owner's review"
            result["waiting_for"].append(f"#{pull.number}: {what}")
    for number, found in reasons.items():
        result["waiting_for"] += [f"#{number}: {reason}" for reason in found]
    if not result["waiting_for"]:
        built = state.readmes[pipeline].startswith("---\nstatus: built\n")
        result["waiting_for"] = [] if built else ["a ticket to build"]
        result["finished"] = built
    return result


def schedule_problems(state: State) -> list[dict]:
    """Schedules that stopped or failed, and the ticket for each, if one is open already."""
    problems = []
    for schedule in state.schedules:
        name = schedule.pipeline
        # disabled_manually is the owner's own choice.
        if schedule.state == "disabled_inactivity":
            title = f"[Human] Turn the {name} schedule back on"
            fix = f"gh workflow enable schedule-{name}.yml"
        elif schedule.state == "active" and schedule.last_result in (
            "failure",
            "timed_out",
            "startup_failure",
        ):
            title = f"[Human] Look into the failed {name} run"
            fix = f"gh run view {schedule.last_run} --log-failed"
        else:
            continue
        existing = [t for t in open_tickets(state) if (t.author, t.title) == (state.owner, title)]
        number = existing[0].number if existing else None
        problems.append({"title": title, "fix": fix, "ticket": number})
    return problems


# Reading GitHub. Uses REST only, because cloud sessions refuse GraphQL, which `gh pr` needs.


class NotFound(Exception):
    pass


def gh(path: str) -> str:
    """One page from this repo's API."""
    command = ["gh", "api", f"repos/{{owner}}/{{repo}}{path}"]
    if "/contents/" in path:
        command += ["-H", "Accept: application/vnd.github.raw"]
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode:
        if "HTTP 404" in done.stderr:
            raise NotFound(path)
        raise SystemExit(f"GitHub refused {path}: {done.stderr.strip()}")
    return done.stdout


def load(pipeline: str = "", get: Callable[[str], str] = gh, now: datetime | None = None) -> State:
    """Read everything. Name a pipeline to read its README even if it has no open tickets."""

    def pages(path: str, key: str = "") -> list[dict]:
        found: list[dict] = []
        while True:
            page = len(found) // 100 + 1
            data = json.loads(get(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}"))
            rows = data[key] if key else data
            found += rows
            if len(rows) < 100:
                return found

    def time_of(text: str) -> datetime:
        return datetime.fromisoformat(text)

    owner = json.loads(get(""))["owner"]["login"]
    state = State(owner, now or datetime.now(UTC))

    def by_owner(path: str) -> list[dict]:
        return [row for row in pages(path) if (row.get("user") or {}).get("login") == owner]

    for row in by_owner("/pulls?state=all"):
        head = row["head"]
        if not head["repo"] or head["repo"]["full_name"] != row["base"]["repo"]["full_name"]:
            continue
        pull = PullRequest(
            number=row["number"],
            branch=head["ref"],
            base=row["base"]["ref"],
            open=row["state"] == "open",
            merged=bool(row["merged_at"]),
            draft=row["draft"],
            labels={label["name"] for label in row["labels"]},
            body=(row["body"] or "").replace("\r", ""),
        )
        if pull.open and pull.branch.startswith("claude/"):
            runs = pages(f"/commits/{head['sha']}/check-runs", "check_runs")
            pull.checks = {run["name"]: run["conclusion"] or "running" for run in runs}
            number = pull.number
            for comment in by_owner(f"/issues/{number}/comments"):
                pull.comments.append(Comment(time_of(comment["created_at"]), comment["body"]))
            for comment in by_owner(f"/pulls/{number}/comments"):
                thread = comment.get("in_reply_to_id") or comment["id"]
                when = time_of(comment["created_at"])
                pull.comments.append(Comment(when, comment["body"], thread))
            for review in by_owner(f"/pulls/{number}/reviews"):
                if review["body"]:
                    when = time_of(review["submitted_at"])
                    pull.comments.append(Comment(when, review["body"]))
        state.pulls.append(pull)

    for row in pages("/issues?state=all"):
        if "pull_request" in row:
            continue
        ticket = Ticket(
            number=row["number"],
            title=row["title"],
            author=(row["user"] or {}).get("login", ""),
            open=row["state"] == "open",
            labels={label["name"] for label in row["labels"]},
            body=(row["body"] or "").replace("\r", ""),
        )
        if ticket.open and trusted(state, ticket) and turned_down(state, ticket):
            for comment in by_owner(f"/issues/{ticket.number}/comments"):
                if comment["body"].startswith(ROBOT):
                    ticket.asked_about |= {int(n) for n in re.findall(r"#(\d+)", comment["body"])}
        state.tickets.append(ticket)

    used = {pull.branch for pull in state.pulls}
    for row in pages("/branches"):
        # A branch with a pull request isn't a claim, but its name is taken.
        if _pipeline_of(row["name"]):
            when = state.now
            if row["name"] not in used:
                commit = json.loads(get(f"/commits/{row['commit']['sha']}"))
                when = time_of(commit["commit"]["committer"]["date"])
            state.branches[row["name"]] = when

    names = {t.pipeline for t in state.tickets if t.open and trusted(state, t)} | {pipeline}
    for name in sorted(name for name in names if re.fullmatch(NAME, name)):
        try:
            state.readmes[name] = get(f"/contents/pipelines/{name}/README.md?ref=main")
        except NotFound:
            pass

    for workflow in pages("/actions/workflows", "workflows"):
        match = re.fullmatch(r"\.github/workflows/schedule-(.+)\.yml", workflow["path"])
        if match:
            path = f"/actions/workflows/{workflow['id']}/runs?status=completed"
            runs = json.loads(get(f"{path}&per_page=1"))["workflow_runs"]
            last = (runs[0]["conclusion"], runs[0]["id"]) if runs else ("", None)
            state.schedules.append(Schedule(match[1], workflow["state"], *last))
    return state


def main() -> None:
    parser = argparse.ArgumentParser(description="What can be built next. Changes nothing.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--claimed", type=int, metavar="TICKET", help="check a claim just pushed")
    group.add_argument("--project", nargs="?", const="", metavar="PIPELINE", help="which part")
    args = parser.parse_args()
    if args.claimed:
        # Long enough to see a claim from a session that looked before this one was pushed.
        time.sleep(RACE.total_seconds() + 5)
        result = keep_claim(load(), args.claimed)
    elif args.project is not None:
        result = next_part(load(args.project), args.project)
    else:
        result = next_issue(load())
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
