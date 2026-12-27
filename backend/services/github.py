import httpx


def fetch_github_summary(username: str) -> dict:
    url = f"https://api.github.com/users/{username}/repos?per_page=15&sort=updated"
    headers = {"User-Agent": "Yantrajna-PoW-Backend"}

    response = httpx.get(url, headers=headers, timeout=10.0)
    if response.status_code == 404:
        raise ValueError(f"GitHub user '{username}' not found")
    response.raise_for_status()

    repos = response.json()
    if not repos:
        return {"username": username, "repo_count": 0, "fork_ratio": 0.0, "languages": []}

    forks = sum(1 for r in repos if r.get("fork"))
    languages = sorted({r["language"].lower() for r in repos if r.get("language")})

    return {
        "username": username,
        "repo_count": len(repos),
        "fork_ratio": round(forks / len(repos), 2),
        "languages": languages,
        "max_commits_per_min": 0,  # placeholder until commit-level check is added
    }