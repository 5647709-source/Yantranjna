import os
import re
from typing import Dict, List, Optional, Tuple

KNOWN_SKILLS: List[Tuple[str, str]] = [
    ("python", "Python"),
    ("fastapi", "FastAPI"),
    ("django", "Django"),
    ("flask", "Flask"),
    ("javascript", "JavaScript"),
    ("typescript", "TypeScript"),
    ("react", "React"),
    ("node.js", "Node.js"),
    ("nodejs", "Node.js"),
    ("sql", "SQL"),
    ("postgresql", "PostgreSQL"),
    ("postgres", "PostgreSQL"),
    ("mongodb", "MongoDB"),
    ("aws", "AWS"),
    ("docker", "Docker"),
    ("kubernetes", "Kubernetes"),
    ("git", "Git"),
    ("machine learning", "Machine Learning"),
    ("langchain", "LangChain"),
    ("langgraph", "LangGraph"),
    ("html", "HTML"),
    ("css", "CSS"),
    ("java", "Java"),
    ("c++", "C++"),
    ("go", "Go"),
]

QUESTION_BANK: Dict[str, List[Tuple[str, List[str], str, str]]] = {
    "python": [
        ("Which keyword defines a generator function in Python?", ["A) yield", "B) gen", "C) emit", "D) defer"], "A", "easy"),
        ("What is the time complexity of looking up a key in a Python dict on average?", ["A) O(n)", "B) O(1)", "C) O(log n)", "D) O(n log n)"], "B", "medium"),
        ("Which decorator prevents a method from receiving self or cls?", ["A) @classmethod", "B) @property", "C) @staticmethod", "D) @abstractmethod"], "C", "medium"),
    ],
    "fastapi": [
        ("Which library does FastAPI use for request validation and schemas?", ["A) Marshmallow", "B) Pydantic", "C) Cerberus", "D) WTForms"], "B", "easy"),
        ("Which HTTP status code best indicates a newly created resource?", ["A) 200", "B) 204", "C) 201", "D) 302"], "C", "easy"),
    ],
    "javascript": [
        ("What does Array.prototype.map() return?", ["A) Mutated original array", "B) A new array", "C) Undefined", "D) An iterator only"], "B", "easy"),
        ("Which operator checks both value and type equality?", ["A) ==", "B) !=", "C) ===", "D) ="], "C", "easy"),
    ],
    "react": [
        ("Which hook is used to manage local state in a function component?", ["A) useMemo", "B) useState", "C) useRef", "D) useContext"], "B", "easy"),
        ("Why should list items in React have a stable key prop?", ["A) For CSS styling", "B) To help reconciliation track items", "C) To enable routing", "D) To avoid TypeScript errors"], "B", "medium"),
    ],
    "aws": [
        ("Which AWS service provides scalable object storage?", ["A) EC2", "B) S3", "C) RDS", "D) Route 53"], "B", "easy"),
        ("Which IAM principle minimizes security risk?", ["A) Shared root keys", "B) Least privilege", "C) Public buckets", "D) Static passwords"], "B", "medium"),
    ],
    "sql": [
        ("Which SQL clause filters grouped aggregate rows?", ["A) WHERE", "B) GROUP BY", "C) HAVING", "D) ORDER BY"], "C", "medium"),
        ("Which JOIN returns only matching rows from both tables?", ["A) LEFT JOIN", "B) INNER JOIN", "C) FULL OUTER JOIN", "D) CROSS JOIN"], "B", "easy"),
    ],
    "postgresql": [
        ("Which PostgreSQL data type stores binary-parsed JSON for fast indexing?", ["A) TEXT", "B) JSONB", "C) BLOB", "D) VARCHAR"], "B", "medium"),
    ],
    "docker": [
        ("Which file contains instructions to build a Docker image?", ["A) docker.json", "B) Dockerfile", "C) compose.toml", "D) Imagefile"], "B", "easy"),
    ],
    "git": [
        ("Which command creates and switches to a new branch?", ["A) git checkout -b <name>", "B) git branch -d <name>", "C) git push -u", "D) git init <name>"], "A", "easy"),
    ],
}


def fallback_enabled() -> bool:
    return os.getenv("LLM_OFFLINE_FALLBACK", "true").strip().lower() in {"1", "true", "yes"}


def is_ollama_connection_error(exc: Exception) -> bool:
    name = exc.__class__.__name__.lower()
    msg = str(exc).lower()
    markers = (
        "connecterror",
        "connectionerror",
        "connection refused",
        "failed to connect",
        "winerror 10061",
        "11434",
        "readtimeout",
        "max retries exceeded",
        "not found",
        "responseerror",
    )
    return any(m in name or m in msg for m in markers)


def extract_skills_from_text(text: str) -> List[str]:
    low = (text or "").lower()
    found: List[str] = []
    seen = set()
    for needle, canonical in KNOWN_SKILLS:
        pattern = rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])"
        if re.search(pattern, low) and canonical.lower() not in seen:
            found.append(canonical)
            seen.add(canonical.lower())
    return found


def extract_name_from_text(text: str) -> str:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    for line in lines[:8]:
        m = re.match(r"^(?:name|candidate|awarded to|presented to)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
        if m:
            candidate = m.group(1).strip()
            if 2 <= len(candidate) <= 80:
                return candidate
    for line in lines[:4]:
        if "@" in line or "http" in line.lower() or any(ch.isdigit() for ch in line):
            continue
        words = line.split()
        if 1 <= len(words) <= 4 and all(w.replace(".", "").isalpha() for w in words):
            return line
    return "Unknown"


def extract_cert_fields(text: str) -> dict:
    candidate_name: Optional[str] = None
    issuer: Optional[str] = None
    course_name: Optional[str] = None
    date: Optional[str] = None
    verification_url: Optional[str] = None

    url_match = re.search(r"https?://[^\s\)\]>]+", text or "")
    if url_match:
        verification_url = url_match.group(0).rstrip(".,;")

    date_match = re.search(
        r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4})\b",
        text or "",
        re.IGNORECASE,
    )
    if date_match:
        date = date_match.group(0)

    for line in (text or "").splitlines():
        s = line.strip()
        if not s:
            continue
        if candidate_name is None:
            m = re.match(r"^(?:name|candidate|awarded to|presented to)\s*[:\-]\s*(.+)$", s, re.IGNORECASE)
            if m:
                candidate_name = m.group(1).strip()
        if issuer is None:
            m = re.match(r"^(?:issuer|issued by|provider|organization)\s*[:\-]\s*(.+)$", s, re.IGNORECASE)
            if m:
                issuer = m.group(1).strip()
        if course_name is None:
            m = re.match(r"^(?:course|certificate|certification|program|title)\s*[:\-]\s*(.+)$", s, re.IGNORECASE)
            if m:
                course_name = m.group(1).strip()

    if not candidate_name:
        guessed = extract_name_from_text(text)
        candidate_name = None if guessed == "Unknown" else guessed

    if not course_name:
        skills = extract_skills_from_text(text)
        if skills:
            course_name = f"{', '.join(skills[:2])} Certificate"

    return {
        "candidate_name": candidate_name,
        "issuer": issuer,
        "course_name": course_name,
        "date": date,
        "verification_url": verification_url,
    }


def analyze_github_deterministic(repo_data: dict) -> dict:
    languages = repo_data.get("languages") or {}
    commits = repo_data.get("commits") or []
    readme = repo_data.get("readme") or ""
    fetch_errors = list(repo_data.get("fetch_errors") or [])

    skills: List[str] = []
    seen = set()
    for lang in languages.keys():
        if lang and lang.lower() not in seen:
            skills.append(lang)
            seen.add(lang.lower())
    for sk in extract_skills_from_text(readme):
        if sk.lower() not in seen:
            skills.append(sk)
            seen.add(sk.lower())

    red_flags: List[str] = []
    if len(commits) == 1:
        red_flags.append("Single-commit repository (possible bulk upload)")
    elif len(commits) == 0 and not fetch_errors:
        red_flags.append("No commits found in repository")
    if not readme.strip() and not any("readme" in e.lower() for e in fetch_errors):
        red_flags.append("README is empty")

    for err in fetch_errors:
        if err.lower() not in {f.lower() for f in red_flags}:
            red_flags.append(err)

    lang_summary = ", ".join(list(languages.keys())[:3]) or "unknown languages"
    summary = (
        f"Repository uses {lang_summary} across {len(commits)} recent commit(s)"
        + (f" ({len(skills)} skill signals detected)." if skills else ".")
    )
    return {
        "verified_skills": skills,
        "project_summary": summary,
        "red_flags": red_flags,
    }


def generate_fallback_questions(resume_data: dict, cert_data: dict, github_data: dict) -> List[dict]:
    claimed = list(resume_data.get("claimed_skills") or [])
    gh = list(github_data.get("verified_skills") or [])
    pool_skills: List[str] = []
    seen = set()
    for s in claimed + gh + ["Python", "SQL", "Git", "React", "AWS"]:
        k = str(s).strip()
        if k and k.lower() not in seen:
            pool_skills.append(k)
            seen.add(k.lower())

    questions: List[dict] = []
    used_prompts = set()

    # First pick curated questions matching candidate skills
    for skill in pool_skills:
        bank = QUESTION_BANK.get(skill.lower(), [])
        for prompt_text, options, correct, difficulty in bank:
            if prompt_text not in used_prompts and len(questions) < 10:
                questions.append(
                    {
                        "id": len(questions) + 1,
                        "skill": skill,
                        "question": prompt_text,
                        "options": options,
                        "correct_option": correct,
                        "difficulty": difficulty,
                    }
                )
                used_prompts.add(prompt_text)

    # Top up with generic practical engineering questions tied to candidate skills
    templates = [
        ("What is the best first step when debugging a failing {s} feature?", ["A) Delete tests", "B) Reproduce with a minimal test case", "C) Rewrite the entire app", "D) Ignore error logs"], "B", "easy"),
        ("How should secrets like API keys be handled in a {s} project?", ["A) Hardcode in source", "B) Commit to README", "C) Store in environment variables", "D) Send in URL query params"], "C", "easy"),
        ("Which practice most improves maintainability of {s} code?", ["A) Automated tests & clear modules", "B) Single giant file", "C) Copy-pasting logic", "D) Disabling lint checks"], "A", "medium"),
        ("When a {s} endpoint slows down, what should you inspect first?", ["A) Browser font size", "B) Profiling & query bottlenecks", "C) Commit emoji style", "D) Variable rename"], "B", "hard"),
    ]
    idx = 0
    while len(questions) < 10:
        skill = pool_skills[idx % len(pool_skills)]
        tmpl, options, correct, difficulty = templates[idx % len(templates)]
        q_text = tmpl.format(s=skill)
        idx += 1
        if q_text in used_prompts:
            continue
        questions.append(
            {
                "id": len(questions) + 1,
                "skill": skill,
                "question": q_text,
                "options": options,
                "correct_option": correct,
                "difficulty": difficulty,
            }
        )
        used_prompts.add(q_text)

    return questions[:10]


def build_fallback_summary(skill_scores: Dict[str, int], red_flags: List[str]) -> Tuple[str, str]:
    if not skill_scores:
        return (
            "No claimed technical skills were extracted for scoring.",
            "Insufficient evidence extracted; upload a text-based resume or run with Ollama enabled.",
        )
    ranked = sorted(skill_scores.items(), key=lambda kv: kv[1], reverse=True)
    top = ", ".join(f"{k} ({v}/100)" for k, v in ranked[:3])
    description = f"Demonstrated skill signals: {top}."
    if red_flags:
        limitation = f"Generated in deterministic mode; red flags noted: {'; '.join(red_flags[:2])}."
    else:
        limitation = "Generated in deterministic mode without live Ollama; does not verify code authorship or production scale."
    return description, limitation
