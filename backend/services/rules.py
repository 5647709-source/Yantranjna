import json


def _parse_json(text: str) -> dict:
    """Safely parse JSON text; fall back to plain text if not JSON."""
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {"text": text}


def evaluate_evidence(evidence_list: list) -> dict:
    """
    Takes a candidate's Evidence rows from the DB and returns:
    - overall_status: "Verified" | "Supported" | "Needs Review" | "Flagged"
    - fraud_flags: list of reasons why activity looks suspicious
    - skill_results: status per skill ("Verified" | "Supported" | "Unsupported" | "Flagged")
    """
    rings_data = []
    github_data = []
    resume_skills = set()
    cert_skills = set()

    for ev in evidence_list:
        data = _parse_json(ev.summary)
        source = ev.source.lower()

        if source == "rings":
            rings_data.append(data)
        elif source == "github":
            github_data.append(data)
        elif source == "resume":
            for s in data.get("skills", []):
                resume_skills.add(s.lower())
        elif source == "cert":
            for s in data.get("skills", []):
                cert_skills.add(s.lower())

    fraud_flags = []
    rings_skills = set()
    github_skills = set()

    # --- 1. Check Rings work-session evidence (primary source) ---
    for r in rings_data:
        for s in r.get("skills", []):
            rings_skills.add(s.lower())

        idle_ratio = r.get("idle_ratio", 0)
        burst_events = r.get("burst_events", 0)
        active_minutes = r.get("active_minutes", 0)

        if idle_ratio > 0.60:
            fraud_flags.append(f"Padded session detected: high idle ratio ({idle_ratio:.0%})")
        if burst_events > 25:
            fraud_flags.append(f"Scripted activity detected: {burst_events} burst events in Rings")
        elif burst_events > 10:
            fraud_flags.append(f"Suspicious burst pattern: {burst_events} rapid events in Rings")
        if active_minutes < 15 and r.get("skills"):
            fraud_flags.append(f"Very short work session ({active_minutes} min) for claimed skills")

    # --- 2. Check GitHub supporting evidence ---
    for g in github_data:
        for s in g.get("languages", []):
            github_skills.add(s.lower())
        for s in g.get("skills", []):
            github_skills.add(s.lower())

        commits_per_min = g.get("max_commits_per_min", 0)
        fork_ratio = g.get("fork_ratio", 0)

        if commits_per_min > 5:
            fraud_flags.append(f"Scripted commits detected: {commits_per_min} commits/min on GitHub")
        if fork_ratio > 0.70:
            fraud_flags.append(f"Mostly copied/forked repos ({fork_ratio:.0%} forks)")

    # --- 3. Evaluate each skill transparently ---
    all_skills = sorted(resume_skills | rings_skills | github_skills | cert_skills)
    skill_results = []

    has_severe_fraud = any(
        "Scripted" in f or "copied/forked" in f for f in fraud_flags
    )

    for skill in all_skills:
        in_rings = skill in rings_skills
        in_github = skill in github_skills
        in_cert = skill in cert_skills

        if has_severe_fraud and (in_rings or in_github):
            status = "Flagged"
            reason = "Fraud indicators detected in linked evidence"
        elif in_rings and (in_github or in_cert):
            status = "Verified"
            reason = "Backed by Rings work session + supporting evidence"
        elif in_rings or in_github or in_cert:
            status = "Supported"
            reason = "Backed by a single evidence source (needs cross-check)"
        else:
            status = "Unsupported"
            reason = "Self-reported on resume only — no independent evidence"

        skill_results.append({
            "skill": skill,
            "status": status,
            "sources": {
                "rings": in_rings,
                "github": in_github,
                "resume": skill in resume_skills,
                "cert": in_cert,
            },
            "reason": reason,
        })

    # --- 4. Determine overall status ---
    if has_severe_fraud:
        overall_status = "Flagged"
    elif fraud_flags:
        overall_status = "Needs Review"
    elif any(s["status"] == "Verified" for s in skill_results):
        overall_status = "Verified"
    elif skill_results:
        overall_status = "Supported"
    else:
        overall_status = "Needs Review"

    return {
        "overall_status": overall_status,
        "needs_human_review": overall_status in ("Flagged", "Needs Review"),
        "fraud_flags": fraud_flags,
        "skills": skill_results,
    }