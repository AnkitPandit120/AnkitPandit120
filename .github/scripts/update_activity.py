import json
import os
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


import profile_visuals as visuals
from city_visual import render_city
from stack_visual import render_stack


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


def main():
    profile_repo = os.environ["GITHUB_REPOSITORY"]
    user = profile_repo.split("/")[0]
    token = os.environ.get("GITHUB_TOKEN")
    unavailable = (URLError, TimeoutError, KeyError, TypeError, ValueError)

    try:
        events = fetch_events(profile_repo, token)
        commits = visuals.recent_commits(events, profile_repo, token)
        visuals.write_visual("assets/recent-commits.svg", visuals.commit_card(commits, user))
    except unavailable as error:
        print(f"::warning::Could not refresh recent commits ({type(error).__name__})")

    days = None
    try:
        days = visuals.calendar_days(user)
    except unavailable as error:
        print(f"::warning::Could not fetch the contribution calendar ({type(error).__name__})")

    if days is not None:
        try:
            city = Path("assets/contribution-city.svg")
            visuals.write_visual(city, render_city(city.read_text(encoding="utf-8"), days))
        except (OSError, ValueError, KeyError) as error:
            print(f"::warning::Could not refresh the contribution city ({type(error).__name__})")

    try:
        if days is None:
            raise ValueError("No contribution calendar available")
        repos = visuals.public_repositories(user, token)
        totals = visuals.github_totals(user, min(days), token)
        visuals.write_visual("assets/github-overview.svg", visuals.github_card(repos, days, totals))
    except unavailable as error:
        print(f"::warning::Could not refresh GitHub analytics ({type(error).__name__})")

    try:
        leetcode = visuals.leetcode()
        visuals.write_visual("assets/leetcode-progress.svg", visuals.leetcode_card(leetcode))
        user_data = leetcode["matchedUser"]
        solved_by_difficulty = {entry["difficulty"]: entry["count"] for entry in user_data["submitStatsGlobal"]["acSubmissionNum"]}
        solved = solved_by_difficulty["All"]
        streak = user_data["userCalendar"]["streak"]
        visuals.write_visual("assets/tech-stack.svg", render_stack(solved, streak))
    except unavailable as error:
        print(f"::warning::Could not refresh LeetCode progress ({type(error).__name__})")

if __name__ == "__main__":
    main()
