import base64
from typing import List, Optional
import requests
from pydantic import BaseModel, Field
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate

# 1. Structured Output Schema
class GitHubAnalysis(BaseModel):
    verified_skills: List[str] = Field(description="Skills clearly demonstrated in the repo")
    project_summary: str = Field(description="1-line summary of what the project actually does")
    red_flags: List[str] = Field(default_factory=list, description="e.g., single-commit dump, empty README, mismatch")

prompt = ChatPromptTemplate.from_messages([
    ("system", "Analyze this GitHub repo data against the candidate's claimed skills. Be strict and factual."),
    ("user", "Claimed skills: {claimed_skills}\nLanguages (bytes): {languages}\nCommit count: {commit_count}\nRecent commits: {commits}\nREADME:\n{readme}")
])

llm = ChatOllama(model="llama3.2:1b", temperature=0)
github_analyzer = prompt | llm.with_structured_output(GitHubAnalysis)

# 2. Fetch Repo Data via GitHub REST API (supports public & OAuth-authorized private repos)
def fetch_repo_data(owner: str, repo: str, token: Optional[str] = None) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "VERITY-App"
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    base = f"https://api.github.com/repos/{owner}/{repo}"
    langs = requests.get(f"{base}/languages", headers=headers, timeout=10).json()
    commits_res = requests.get(f"{base}/commits?per_page=10", headers=headers, timeout=10).json()
    readme_res = requests.get(f"{base}/readme", headers=headers, timeout=10)

    readme = ""
    if readme_res.status_code == 200 and "content" in readme_res.json():
        readme = base64.b64decode(readme_res.json()["content"]).decode("utf-8", errors="ignore")[:3000]

    commits = [c["commit"]["message"].splitlines()[0] for c in commits_res if isinstance(c, dict) and "commit" in c]
    return {"languages": langs, "commit_count": len(commits), "commits": commits, "readme": readme}

# 3. Runner Function
def run_github_agent(owner: str, repo: str, claimed_skills: List[str], token: Optional[str] = None) -> GitHubAnalysis:
    data = fetch_repo_data(owner, repo, token)
    # Note: Pass data["readme"] through sentinel_runnable first!
    return github_analyzer.invoke({"claimed_skills": claimed_skills, **data})

if __name__ == "__main__":
    print(run_github_agent("octocat", "Hello-World", ["Python", "Git"]).model_dump_json(indent=2))