#!/usr/bin/env python3
"""Failure evidence coordinator for ALIGN; creates deduplicated reports for human maintainers only."""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
EXPECTED_REPO = "adelkhatra-bit/trading-align-"
LABEL = "align-repair"
IGNORED_PRS = {401, 448, 451}
MAX_ATTEMPTS = 2
BOT_LOGIN = "github-actions[bot]"
SHA_MARKER = re.compile(r"<!-- ALIGN_REPAIR_SHA=([0-9a-f]{40}) -->")
ATTEMPT_MARKER = re.compile(r"<!-- ALIGN_REPAIR_ATTEMPT=(\d+) -->")
RUN_MARKER = re.compile(r"<!-- ALIGN_REPAIR_RUN=(\d+) -->")
REPO = os.environ.get("GITHUB_REPOSITORY", "")
TOKEN = os.environ.get("GH_TOKEN", "")


def request_json(path: str, method: str = "GET", payload: dict | None = None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        API + path, data=data, method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "ALIGN-Auto-Repair-Coordinator",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        raw = response.read()
        return json.loads(raw.decode("utf-8")) if raw else None


def is_actions_bot(item: dict | None) -> bool:
    user = item.get("user") if isinstance(item, dict) else None
    return isinstance(user, dict) and user.get("login") == BOT_LOGIN


def event_target(event: dict) -> dict | None:
    run = event.get("workflow_run")
    if not isinstance(run, dict) or run.get("conclusion") not in {"failure", "timed_out"}:
        return None
    sha = str(run.get("head_sha") or "").lower()
    branch = str(run.get("head_branch") or "")
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        return None
    prs = run.get("pull_requests") or []
    pr_numbers = sorted({
        int(item["number"]) for item in prs
        if isinstance(item, dict) and str(item.get("number", "")).isdigit()
    })
    if pr_numbers and any(number in IGNORED_PRS for number in pr_numbers):
        return None
    if not pr_numbers and branch != "main":
        return None
    return {
        "sha": sha,
        "branch": branch,
        "pr_numbers": pr_numbers,
        "run_id": int(run.get("id") or 0),
        "run_name": str((run.get("name") or "workflow")[:180]),
        "run_url": str(run.get("html_url") or ""),
        "head_branch": branch,
    }


def summarize_failed_jobs(jobs_payload: dict) -> str:
    lines = []
    for job in jobs_payload.get("jobs") or []:
        if job.get("conclusion") not in {"failure", "timed_out"}:
            continue
        failed_steps = [
            str(step.get("name") or "step")
            for step in job.get("steps") or []
            if step.get("conclusion") in {"failure", "timed_out"}
        ]
        suffix = "; étapes en échec : " + ", ".join(failed_steps[:8]) if failed_steps else ""
        job_url = str(job.get("html_url") or "")
        link = f" — logs du job : {job_url}" if job_url.startswith("https://github.com/") else ""
        lines.append(f"- {job.get('name') or 'job'}{suffix}{link}")
    return "\n".join(lines) if lines else "- Échec du workflow signalé par GitHub; détail des jobs indisponible."


def all_issues() -> list[dict]:
    found = []
    for page in range(1, 11):
        # Closed historical issues are unbounded and can exceed GitHub's 1,000-item
        # pagination window. Only open issues can be reused or updated by this coordinator.
        query = urllib.parse.urlencode({"state": "open", "per_page": 100, "page": page})
        batch = request_json(f"/repos/{EXPECTED_REPO}/issues?{query}")
        if not isinstance(batch, list):
            raise RuntimeError("GitHub returned an invalid issues response.")
        found.extend(item for item in batch if "pull_request" not in item)
        if len(batch) < 100:
            return found
    raise RuntimeError("Issue pagination exceeded the 1000-item safety limit.")



def find_issue_for_sha(issues: list[dict], sha: str) -> dict | None:
    marker = f"<!-- ALIGN_REPAIR_SHA={sha} -->"
    return next((item for item in issues if is_actions_bot(item) and marker in (item.get("body") or "")), None)

def find_watchdog_issue_for_target(issues: list[dict], target: dict) -> dict | None:
    """Reuse an existing watchdog incident for the same immutable source SHA."""
    commit_line = f"**Commit:** {target['sha']}"
    for item in issues:
        if not is_actions_bot(item) or item.get("state") != "open" or "pull_request" in item:
            continue
        if commit_line in (item.get("body") or ""):
            return item
    return None


def annotate_watchdog_issue_body(body: str, target: dict, attempt: int = 1) -> str:
    """Tag a watchdog report so both coordinators recognize the shared incident."""
    marker = f"<!-- ALIGN_REPAIR_SHA={target['sha']} -->"
    if marker in body:
        return body
    block = "\n".join((
        marker,
        f"<!-- ALIGN_REPAIR_ATTEMPT={attempt} -->",
        f"<!-- ALIGN_REPAIR_RUN={target['run_id']} -->",
    ))
    return body.rstrip() + "\n\n" + block + "\n"


def attach_repair_to_watchdog_issue(issue: dict, target: dict, failure_summary: str) -> int:
    """Add repair provenance to a watchdog issue instead of opening a second ticket."""
    number = int(issue["number"])
    old_body = issue.get("body") or ""
    body = annotate_watchdog_issue_body(old_body, target, 1)
    if body != old_body:
        request_json(f"/repos/{EXPECTED_REPO}/issues/{number}", "PATCH", {"body": body})
    comment = (
        "## Diagnostic ALIGN auto-repair rattaché à ce signalement existant\n\n"
        f"- SHA : `{target['sha']}`\n"
        f"- Workflow : {target['run_name']}\n"
        f"- Run : [{target['run_id']}]({target['run_url']})\n\n"
        "### Étapes en échec\n"
        f"{failure_summary}\n\n"
        "<!-- ALIGN_REPAIR_ATTEMPT=1 -->\n"
        f"<!-- ALIGN_REPAIR_RUN={target['run_id']} -->"
    )
    request_json(f"/repos/{EXPECTED_REPO}/issues/{number}/comments", "POST", {"body": comment})
    request_json(f"/repos/{EXPECTED_REPO}/issues/{number}/labels", "POST", {"labels": [LABEL]})
    return number




def ensure_label() -> None:
    labels = request_json(f"/repos/{EXPECTED_REPO}/labels?per_page=100")
    if any(item.get("name") == LABEL for item in (labels or [])):
        return
    try:
        request_json(
            f"/repos/{EXPECTED_REPO}/labels", method="POST",
            payload={"name": LABEL, "color": "D4C5F9", "description": "Échec CI ALIGN à diagnostiquer et réparer sous contrôle humain"},
        )
    except urllib.error.HTTPError as exc:
        if exc.code != 422:
            raise


def comments_for_issue(number: int) -> list[dict]:
    comments = []
    for page in range(1, 11):
        query = urllib.parse.urlencode({"per_page": 100, "page": page})
        batch = request_json(f"/repos/{EXPECTED_REPO}/issues/{number}/comments?{query}")
        if not isinstance(batch, list):
            raise RuntimeError("GitHub returned an invalid issue-comments response.")
        comments.extend(batch)
        if len(batch) < 100:
            return comments
    raise RuntimeError("Repair issue comment pagination exceeded its safety limit.")


def next_attempt(issue: dict, comments: list[dict]) -> int:
    values = []
    if is_actions_bot(issue):
        values.extend(int(x) for x in ATTEMPT_MARKER.findall(issue.get("body") or ""))
    for item in comments:
        if is_actions_bot(item):
            values.extend(int(x) for x in ATTEMPT_MARKER.findall(item.get("body") or ""))
    return max(values, default=0) + 1


def has_run_marker(issue: dict, comments: list[dict], marker: str) -> bool:
    if is_actions_bot(issue) and marker in (issue.get("body") or ""):
        return True
    return any(is_actions_bot(item) and marker in (item.get("body") or "") for item in comments)


def repair_issue_body(target: dict, failure_summary: str, attempt: int) -> str:
    prs = ", ".join(f"#{n}" for n in target["pr_numbers"]) or "main"
    return f"""## Échec CI ALIGN — diagnostic requis

- Dépôt : `{EXPECTED_REPO}`
- Branche : `{target['head_branch']}`
- SHA : `{target['sha']}`
- PR associée : {prs}
- Workflow : {target['run_name']}
- Run : [{target['run_id']}]({target['run_url']})
- Tentative de réparation : {attempt}/{MAX_ATTEMPTS}

### Étapes en échec
{failure_summary}

### Instructions pour le mainteneur humain
1. Diagnostiquer uniquement les fichiers liés à cet échec et vérifier le SHA exact.
2. Examiner les journaux et la provenance avant toute modification.
3. Préparer une correction minimale sur une branche dédiée et une PR soumise à revue humaine.
4. Exécuter les tests ciblés puis la suite de régression concernée.
5. Ne jamais fusionner ni déployer sans validation requise et autorisation humaine explicite.
6. Préserver Pine, le design, les animations, les signaux, le trading et live-data/live.json.
7. Ne jamais exposer de secret et ne jamais placer d'ordre broker réel.

Aucun agent de code externe n'est assigné ou lancé par le coordinateur. Ce signalement est destiné à un mainteneur humain.

<!-- ALIGN_REPAIR_SHA={target['sha']} -->
<!-- ALIGN_REPAIR_ATTEMPT={attempt} -->
<!-- ALIGN_REPAIR_RUN={target['run_id']} -->
"""


def main() -> int:
    if REPO != EXPECTED_REPO or not TOKEN:
        raise RuntimeError("Repository scope mismatch or missing Actions token.")
    event_path = os.environ.get("GITHUB_EVENT_PATH", "")
    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    if event_name == "workflow_dispatch":
        run_id = os.environ.get("INPUT_RUN_ID", "").strip()
        if not run_id.isdigit() or int(run_id) <= 0:
            raise RuntimeError("A positive GitHub Actions run_id is required.")
        run = request_json(f"/repos/{EXPECTED_REPO}/actions/runs/{int(run_id)}")
        target = event_target({"workflow_run": run})
        if target is None:
            raise RuntimeError("Selected run is not an eligible failed/timed-out ALIGN run on main or a linked PR.")
    else:
        if not event_path:
            print("No GitHub event payload; nothing to do.")
            return 0
        with open(event_path, encoding="utf-8") as handle:
            event = json.load(handle)
        target = event_target(event)
    if target is None:
        print("No eligible failed ALIGN run; no issue created.")
        return 0

    jobs = request_json(f"/repos/{EXPECTED_REPO}/actions/runs/{target['run_id']}/jobs?per_page=100")
    summary = summarize_failed_jobs(jobs if isinstance(jobs, dict) else {})
    issues = all_issues()
    existing = find_issue_for_sha(issues, target["sha"])
    ensure_label()

    if existing:
        comments = comments_for_issue(int(existing["number"]))
        run_marker = f"<!-- ALIGN_REPAIR_RUN={target['run_id']} -->"
        if has_run_marker(existing, comments, run_marker):
            print(f"Duplicate failure ignored for SHA {target['sha']} and run {target['run_id']}.")
            return 0
        attempt = next_attempt(existing, comments)
        if attempt > MAX_ATTEMPTS:
            print(f"Repair attempt limit reached for SHA {target['sha']}; no further action.")
            return 0
        body = (
            f"Nouvel échec lié au même SHA — tentative {attempt}/{MAX_ATTEMPTS}.\n\n"
            f"- Workflow : {target['run_name']}\n"
            f"- Run : [{target['run_id']}]({target['run_url']})\n\n"
            f"### Étapes en échec\n{summary}\n\n"
            f"<!-- ALIGN_REPAIR_ATTEMPT={attempt} -->\n"
            f"<!-- ALIGN_REPAIR_RUN={target['run_id']} -->"
        )
        request_json(f"/repos/{EXPECTED_REPO}/issues/{existing['number']}/comments", "POST", {"body": body})
        print(f"Updated existing repair issue #{existing['number']} for SHA {target['sha']} (attempt {attempt}).")
        return 0

    watchdog_existing = find_watchdog_issue_for_target(issues, target)
    if watchdog_existing:
        issue_number = attach_repair_to_watchdog_issue(watchdog_existing, target, summary)
        print(f"Attached repair evidence to existing watchdog issue #{issue_number}; no duplicate issue created.")
        return 0

    body = repair_issue_body(target, summary, 1)
    created = request_json(
        f"/repos/{EXPECTED_REPO}/issues", "POST",
        {"title": f"[ALIGN AUTO-REPAIR] {target['run_name']} — {target['sha'][:12]}",
         "body": body, "labels": [LABEL]},
    )
    issue_number = int(created.get("number") or 0)
    print(f"Created repair issue #{issue_number} for SHA {target['sha']}; attempt 1/{MAX_ATTEMPTS}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.HTTPError as exc:
        print(f"GitHub API request failed with HTTP {exc.code}.", file=sys.stderr)
        raise SystemExit(1)
    except Exception as exc:
        print(f"ALIGN repair coordinator failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
