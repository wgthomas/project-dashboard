"""GitHub repository discovery."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
import aiohttp


@dataclass
class Repo:
    """Discovered GitHub repository."""

    name: str
    full_name: str
    description: str | None
    url: str
    language: str | None
    stars: int
    forks: int
    open_issues: int
    last_push: datetime | None
    default_branch: str
    topics: list[str]
    latest_release: str | None


async def discover_repos(username: str, token: str | None = None) -> list[Repo]:
    """Fetch all public repos for a GitHub user."""
    repos = []
    headers = {"Accept": "application/vnd.github.v3+json"}
    if token:
        headers["Authorization"] = f"token {token}"

    async with aiohttp.ClientSession() as session:
        try:
            # Get repos
            url = f"https://api.github.com/users/{username}/repos?sort=pushed&per_page=100"
            async with session.get(url, headers=headers) as resp:
                if resp.status != 200:
                    print(f"GitHub API error: {resp.status}")
                    return repos

                data = await resp.json()

                for r in data:
                    # Parse last push time
                    last_push = None
                    if r.get("pushed_at"):
                        try:
                            last_push = datetime.fromisoformat(
                                r["pushed_at"].replace("Z", "+00:00")
                            )
                        except:
                            pass

                    repos.append(
                        Repo(
                            name=r.get("name", "unknown"),
                            full_name=r.get("full_name", ""),
                            description=r.get("description"),
                            url=r.get("html_url", ""),
                            language=r.get("language"),
                            stars=r.get("stargazers_count", 0),
                            forks=r.get("forks_count", 0),
                            open_issues=r.get("open_issues_count", 0),
                            last_push=last_push,
                            default_branch=r.get("default_branch", "main"),
                            topics=r.get("topics", []),
                            latest_release=None,  # Fetched separately if needed
                        )
                    )

        except Exception as e:
            print(f"GitHub discovery error: {e}")

    return repos


async def get_latest_release(
    full_name: str, token: str | None = None
) -> dict | None:
    """Get latest release for a repo."""
    headers = {"Accept": "application/vnd.github.v3+json"}
    if token:
        headers["Authorization"] = f"token {token}"

    async with aiohttp.ClientSession() as session:
        try:
            url = f"https://api.github.com/repos/{full_name}/releases/latest"
            async with session.get(url, headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return {
                        "tag": data.get("tag_name"),
                        "name": data.get("name"),
                        "published": data.get("published_at"),
                        "url": data.get("html_url"),
                    }
        except:
            pass

    return None


async def get_recent_commits(
    full_name: str, count: int = 5, token: str | None = None
) -> list[dict]:
    """Get recent commits for a repo."""
    headers = {"Accept": "application/vnd.github.v3+json"}
    if token:
        headers["Authorization"] = f"token {token}"

    commits = []
    async with aiohttp.ClientSession() as session:
        try:
            url = f"https://api.github.com/repos/{full_name}/commits?per_page={count}"
            async with session.get(url, headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for c in data:
                        commits.append(
                            {
                                "sha": c.get("sha", "")[:7],
                                "message": c.get("commit", {})
                                .get("message", "")
                                .split("\n")[0],
                                "author": c.get("commit", {})
                                .get("author", {})
                                .get("name", "unknown"),
                                "date": c.get("commit", {})
                                .get("author", {})
                                .get("date"),
                            }
                        )
        except:
            pass

    return commits
