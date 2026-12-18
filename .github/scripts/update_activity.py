import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen


START = "<!-- activity:start -->"
END = "<!-- activity:end -->"
LIMIT = 5
REPO_NAME = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+")
EVENT_LABELS = {
    ("CreateEvent", "repository"): "Created",
    ("ForkEvent", None): "Forked",
    ("WatchEvent", "started"): "Starred",
    ("ReleaseEvent", "published"): "Published a release in",
    ("PullRequestEvent", "opened"): "Opened pull request",
    ("PullRequestEvent", "reopened"): "Reopened pull request",
    ("PullRequestEvent", "closed"): "Closed pull request",
    ("PullRequestReviewEvent", "submitted"): "Reviewed pull request",
    ("IssuesEvent", "opened"): "Opened issue",
    ("IssuesEvent", "closed"): "Closed issue",
    ("IssuesEvent", "reopened"): "Reopened issue",
    ("IssueCommentEvent", "created"): "Commented on",
}


def fetch_events(profile_repo, token):
    username = profile_repo.split("/", 1)[0]
    request = Request(
        f"https://api.github.com/users/{username}/events/public?per_page=100",
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2026-03-10",
        },
    )
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def describe_event(event, repo):
    event_type = event["type"]
    payload = event["payload"]
    url = f"https://github.com/{repo}"
    if event_type == "PushEvent":
        head = payload.get("head", "")
        if re.fullmatch(r"[0-9a-f]{40}", head) and head != "0" * 40:
            url += f"/commit/{head}"
        return f"Pushed to [{repo}]({url})"

    action = payload.get("action", payload.get("ref_type"))
    label = EVENT_LABELS.get((event_type, action))
    if label is None:
        return None

    pull = payload.get("pull_request", {})
    issue = payload.get("issue", {})
    number = payload.get("number") or pull.get("number") or issue.get("number")
    if type(number) is int and number > 0:
        is_pull = bool(pull or issue.get("pull_request")) or event_type.startswith("PullRequest")
        path = "pull" if is_pull else "issues"
        if event_type == "PullRequestEvent" and pull.get("merged") is True:
            label = "Merged pull request"
        return f"{label} [{repo}#{number}]({url}/{path}/{number})"

    if event_type == "ReleaseEvent":
        url += "/releases"
    return f"{label} [{repo}]({url})"


def render_activity(events, profile_repo):
    lines = []
    pushed_repos = set()
    for event in sorted(events, key=lambda event: event["created_at"], reverse=True):
        repo = event["repo"]["name"]
        if not event["public"] or not REPO_NAME.fullmatch(repo):
            continue
        if repo.lower() == profile_repo.lower():
            continue
        if event["type"] == "PushEvent":
            if repo.lower() in pushed_repos:
                continue
            pushed_repos.add(repo.lower())
        description = describe_event(event, repo)
        if description:
            date = event["created_at"][:10]
            lines.append(f"- {description} · {date}")
        if len(lines) == LIMIT:
            break
    return "\n".join(lines) or "No recent public activity to show."


def main():
    readme = Path("README.md")
    original = readme.read_text(encoding="utf-8")
    before, start_marker, remainder = original.partition(START)
    _, end_marker, after = remainder.partition(END)
    if not start_marker or not end_marker or original.count(START) != 1 or original.count(END) != 1:
        raise SystemExit("Expected exactly one pair of activity markers in README.md")

    profile_repo = os.environ["GITHUB_REPOSITORY"]
    events = fetch_events(profile_repo, os.environ.get("GITHUB_TOKEN"))
    section = render_activity(events, profile_repo)
    updated = f"{before}{START}\n\n{section}\n\n{END}{after}"
    if updated != original:
        readme.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
