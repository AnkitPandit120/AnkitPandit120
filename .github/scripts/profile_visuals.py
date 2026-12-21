"""Refresh the original profile graphics and links from public activity."""

from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen


REPO_NAME = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+")
LEETCODE_USER = "techsfc"
LEETCODE_QUERY = """
query($user: String!) {
  matchedUser(username: $user) {
    submitStatsGlobal { acSubmissionNum { difficulty count submissions } }
    userCalendar { activeYears }
  }
  recentAcSubmissionList(username: $user, limit: 5) { title titleSlug timestamp }
}
"""


def github(path, token):
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2026-03-10"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(f"https://api.github.com/{path}", headers=headers), timeout=10) as response:
        return json.load(response)


def public_repositories(user, token):
    repos = []
    for page in range(1, 100):
        batch = github(f"users/{user}/repos?type=owner&per_page=100&page={page}", token)
        repos.extend(repo for repo in batch if not repo["fork"])
        if len(batch) < 100:
            return repos
    raise ValueError("Could not enumerate public repositories")


def github_totals(user, since, token):
    queries = [
        ("commits", f"author:{user} author-date:>={since} is:public"),
        ("issues", f"author:{user} is:pr is:public"),
        ("issues", f"author:{user} is:issue is:public"),
    ]
    totals = []
    for resource, query in queries:
        result = github(f"search/{resource}?per_page=1&q={quote(query)}", token)
        if result["incomplete_results"]:
            raise ValueError("GitHub returned incomplete search results")
        totals.append(result["total_count"])
    return totals


def calendar_days(user):
    with urlopen(f"https://github.com/users/{user}/contributions", timeout=10) as response:
        content = response.read().decode()
    cells = re.findall(r'<td\b[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="([0-4])"[^>]*>', content)
    counts = re.findall(
        r'<tool-tip\b[^>]*for="contribution-day-component-[^"]+"[^>]*>\s*(No|[\d,]+) contributions? on ',
        content,
    )
    if len(cells) != len(counts) or len(cells) < 350:
        raise ValueError("GitHub's contribution calendar was incomplete")
    return {
        date.fromisoformat(day): (int(level), 0 if count == "No" else int(count.replace(",", "")))
        for (day, level), count in zip(cells, counts)
    }


def svg_text(x, y, value, size=16, color="#eaf1ff", weight=500):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}">{escape(str(value))}</text>'
    )


def card(height, title, description, body, font="system-ui, sans-serif"):
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 {height}" width="800" height="{height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(description)}</desc>',
        f'<rect x=".5" y=".5" width="799" height="{height - 1}" rx="17" fill="#101827" stroke="#334258"/>',
        f'<g font-family="{font}">',
        *body,
        '</g>',
        '</svg>',
        '',
    ])


def streaks(days):
    run = longest = 0
    for _, count in days.values():
        run = run + 1 if count else 0
        longest = max(longest, run)
    current = 0
    recent = list(days.values())
    if recent[-1][1] == 0:
        recent.pop()  # The current day may still be in progress.
    for _, count in reversed(recent):
        if not count:
            break
        current += 1
    return current, longest


def github_card(repos, days, totals):
    days = dict(sorted(days.items()))
    contributions = sum(count for _, count in days.values())
    current, longest = streaks(days)
    languages = Counter(repo["language"] for repo in repos if repo["language"])
    top = languages.most_common(5)
    other = sum(languages.values()) - sum(count for _, count in top)
    if other:
        top.append(("Other", other))

    body = [svg_text(28, 39, "Contribution overview", 23, weight=700)]
    commits, pulls, issues = totals
    stats = [
        (f"{contributions:,}", "Contributions"),
        (f"{current} days", "Current streak"),
        (f"{longest} days", "Longest streak"),
        (f"{commits:,}", "Public commits in period"),
        (f"{sum(repo['stargazers_count'] for repo in repos):,}", "Public repo stars"),
        (f"{pulls:,}", "Public pull requests"),
        (f"{issues:,}", "Public issues opened"),
        (f"{len(repos):,}", "Public source repos"),
    ]
    for index, (value, label) in enumerate(stats):
        row, column = divmod(index, 4)
        x = 28 + column * 191
        y = 82 + row * 64
        body.extend([
            svg_text(x, y, value, 27, "#6cebd0" if row == 0 else "#89b9ff", 700),
            svg_text(x, y + 22, label, 14, "#adbcd3"),
        ])

    first = next(iter(days))
    sunday = first - timedelta(days=(first.weekday() + 1) % 7)
    heat = ["#253349", "#155b60", "#197f7d", "#35b6a1", "#6cebd0"]
    for day, (level, _) in days.items():
        weeks, weekday = divmod((day - sunday).days, 7)
        body.append(f'<rect x="{28 + weeks * 14}" y="{190 + weekday * 14}" width="11" height="11" rx="2" fill="{heat[level]}"/>')
    last = next(reversed(days))
    window = f"{first:%b %d, %Y} – {last:%b %d, %Y}"
    body.append(svg_text(28, 309, window, 13, "#adbcd3"))
    body.extend([
        '<path d="M28 331H772" stroke="#334258"/>',
        svg_text(28, 359, "Primary languages by public repository", 16, weight=700),
    ])
    palette = ["#6cebd0", "#89b9ff", "#c4a6ff", "#ffbf75", "#ff8da6", "#62728c"]
    x = 28
    for index, ((_, count), color) in enumerate(zip(top, palette)):
        width = 744 * count / sum(languages.values())
        body.append(f'<rect x="{x:.2f}" y="373" width="{width:.2f}" height="10" fill="{color}"/>')
        x += width
        name, _ = top[index]
        label_x = 28 + (index % 3) * 250
        y = 405 + (index // 3) * 24
        body.extend([
            f'<circle cx="{label_x + 4}" cy="{y - 4}" r="4" fill="{color}"/>',
            svg_text(label_x + 15, y, f"{name}  ·  {count}", 14, "#d5e0f2"),
        ])
    description = "; ".join(f"{value} {label.lower()}" for value, label in stats)
    description += ". " + window + ". Languages by repository: " + ", ".join(f"{name} {count}" for name, count in top)
    return card(452, "GitHub analytics", description, body)


def leetcode_query(query):
    request = Request(
        "https://leetcode.com/graphql/",
        data=json.dumps({"query": query, "variables": {"user": LEETCODE_USER}}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
    )
    with urlopen(request, timeout=10) as response:
        result = json.load(response)
    data = result.get("data") or {}
    if result.get("errors") or not data.get("matchedUser"):
        raise ValueError("LeetCode did not return the requested profile")
    return data


def leetcode():
    data = leetcode_query(LEETCODE_QUERY)
    years = data["matchedUser"]["userCalendar"]["activeYears"]
    data["activeDays"] = set()
    if years:
        fields = " ".join(
            f"y{int(year)}: userCalendar(year: {int(year)}) {{ submissionCalendar }}"
            for year in years
        )
        history = leetcode_query(f"query($user: String!) {{ matchedUser(username: $user) {{ {fields} }} }}")
        data["activeDays"] = {
            datetime.fromtimestamp(int(timestamp), timezone.utc).date()
            for calendar in history["matchedUser"].values()
            for timestamp, count in json.loads(calendar["submissionCalendar"]).items()
            if count > 0
        }
    return data


def submission_streaks(days):
    if not days:
        return 0, 0
    longest = latest = 0
    previous = min(days) - timedelta(days=1)
    for day in sorted(days):
        latest = latest + 1 if day - previous == timedelta(days=1) else 1
        longest = max(longest, latest)
        previous = day
    return longest, latest


def leetcode_card(data):
    stats = {
        entry["difficulty"]: entry
        for entry in data["matchedUser"]["submitStatsGlobal"]["acSubmissionNum"]
    }
    total = stats["All"]["count"]
    accepted = stats["All"]["submissions"]
    longest, latest = submission_streaks(data["activeDays"])
    days = data["activeDays"]
    dates = "No recorded activity"
    if days:
        end = max(days)
        start = end - timedelta(days=latest - 1)
        dates = end.strftime("%b %d, %Y")
        if start != end:
            dates = f"{start:%b %d, %Y} – {dates}" if start.year != end.year else f"{start:%b %d} – {dates}"

    muted, mint, violet = "#b4bed4", "#76f2c9", "#bba8ff"
    body = [
        '<path d="M28 64H772M28 223H772" stroke="#334258"/>',
        '<path d="M34 29l7 7-7 7m11 0h12" fill="none" stroke="#76f2c9" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>',
        svg_text(72, 43, "LeetCode practice log", 22, weight=700),
        svg_text(658, 42, "@techsfc", 15, muted),
        svg_text(29, 109, "PROBLEMS SOLVED", 16, muted),
        svg_text(27, 163, f"{total:,}", 53, mint, 700),
        svg_text(29, 194, f"{accepted:,} accepted submissions", 15, muted),
    ]

    levels = ("Easy", "Medium", "Hard")
    max_count = max(1, *(stats[level]["count"] for level in levels))
    for index, (level, color) in enumerate(zip(levels, (mint, "#ffd383", "#ff8ea4"))):
        count = stats[level]["count"]
        y = 105 + index * 38
        body.extend([
            svg_text(330, y + 12, level, 16, muted),
            svg_text(722, y + 12, f"{count:,}", 16, color, 700),
        ])
        segments = 20
        filled = segments * count / max_count
        for segment in range(segments):
            x = 414 + segment * 14
            body.append(f'<rect x="{x}" y="{y}" width="10" height="11" rx="1" fill="#29364b"/>')
            width = 10 * min(1, max(0, filled - segment))
            if width:
                body.append(f'<rect x="{x}" y="{y}" width="{width:.2f}" height="11" rx="1" fill="{color}"/>')

    def duration(length):
        return f"{length} day" if length == 1 else f"{length} days"

    for x, label, length, detail, color in (
        (28, "MAX STREAK", longest, "Consecutive submission days", violet),
        (409, "LATEST STREAK", latest, dates, mint),
    ):
        body.extend([
            f'<rect x="{x}" y="240" width="363" height="102" rx="12" fill="#151f33" stroke="#334258"/>',
            svg_text(x + 16, 263, label, 14, muted, 700),
            svg_text(x + 16, 299, duration(length), 31, color, 700),
            svg_text(x + 16, 324, detail, 14, muted),
        ])
    description = (
        f"{total:,} problems solved, {accepted:,} accepted submissions. "
        + ", ".join(f"{stats[level]['count']} {level.lower()}" for level in levels)
        + f". Max streak {duration(longest)}. Latest streak {duration(latest)}. {dates}."
    )
    return card(364, "LeetCode practice log", description, body, "ui-monospace, monospace")


def markdown_text(text):
    return "".join(f"&#{ord(char)};" if char in "\\`*_[]<>!|~&" else char for char in text)


def recent_commits(events, profile_repo, token):
    user = profile_repo.split("/")[0]
    commits = []
    seen = set()
    for event in sorted(events, key=lambda event: event["created_at"], reverse=True):
        if not event["public"]:
            continue
        payload = event["payload"]
        if event["type"] == "PushEvent":
            repo = event["repo"]["name"]
            sha = payload.get("head", "")
        elif event["type"] == "PullRequestEvent" and payload.get("action") == "opened":
            head = payload.get("pull_request", {}).get("head", {})
            head_repo = head.get("repo") or {}
            name = head_repo.get("name", "")
            repo = f"{user}/{name}"
            if head_repo.get("url", "").lower() != f"https://api.github.com/repos/{repo}".lower():
                continue
            sha = head.get("sha", "")
        else:
            continue
        if repo.lower() == profile_repo.lower() or not REPO_NAME.fullmatch(repo):
            continue
        if not re.fullmatch(r"[0-9a-f]{40}", sha) or sha == "0" * 40 or sha in seen:
            continue
        seen.add(sha)
        try:
            commit = github(f"repos/{repo}/commits/{sha}", token)
        except HTTPError as error:
            if error.code in (404, 409, 422):
                continue
            raise
        author = commit.get("author") or {}
        if author.get("login", "").lower() != user.lower():
            continue
        message = (commit["commit"]["message"].splitlines() or ["View commit"])[0].strip()
        if len(message) > 96:
            message = f"{message[:95].rstrip()}…"
        url = f"https://github.com/{repo}/commit/{sha}"
        committed = commit["commit"]["author"]["date"][:10]
        commits.append(f"- [{markdown_text(message or 'View commit')}]({url}) · `{repo}` · {committed}")
        if len(commits) == 5:
            break
    return "\n".join(commits) or "No recent authored commits in the public activity feed."


def recent_solves(data):
    rows = []
    for problem in data["recentAcSubmissionList"]:
        slug = quote(problem["titleSlug"], safe="")
        title = markdown_text(problem["title"])
        solved = datetime.fromtimestamp(int(problem["timestamp"]), timezone.utc).date()
        rows.append(f"- [{title}](https://leetcode.com/problems/{slug}/) · {solved:%b %d, %Y}")
    return "\n".join(rows) or "No recent accepted submissions to show."


def write_visual(path, svg):
    Path(path).write_text(svg, encoding="utf-8")
