import json
from typing import Dict, List
from pydantic import BaseModel, Field
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate

# 1. Structured Output Schema (LLM writes text only, never scores)
class CandidateSummary(BaseModel):
    one_line_description: str = Field(description="One-line factual summary of demonstrated skills")
    limitations: str = Field(description="One-line note on what this evidence does not prove")

prompt = ChatPromptTemplate.from_messages([
    ("system", "Write a factual one-line description and one-line limitation based strictly on the skill scores and red flags."),
    ("user", "Skill scores: {scores_json}\nGitHub red flags: {red_flags}")
])

llm = ChatOllama(model="llama3.2:1b", temperature=0)
summary_chain = prompt | llm.with_structured_output(CandidateSummary)

# 2. Deterministic Rubric (50% Assessment + 35% GitHub + 15% Certificate)
def calculate_skill_scores(
    claimed_skills: List[str],
    github_data: dict,
    cert_data: dict,
    answer_key: dict,
    user_answers: Dict[str, str],
) -> Dict[str, int]:
    gh_skills = {s.lower() for s in github_data.get("verified_skills", [])}
    cert_course = cert_data.get("course_name", "").lower()
    cert_ok = cert_data.get("status") == "VERIFIED"
    scores = {}

    for skill in claimed_skills:
        s_low = skill.lower()

        # Assessment (50 pts)
        q_ids = [qid for qid, meta in answer_key.items() if meta["skill"].lower() == s_low]
        correct = sum(
            1 for qid in q_ids
            if user_answers.get(qid, user_answers.get(str(qid))) == answer_key[qid]["correct_option"]
        )
        mcq_pts = round((correct / len(q_ids)) * 50) if q_ids else 0

        # GitHub (35 pts, -10 penalty if red flags)
        gh_pts = 35 if s_low in gh_skills else 0
        if gh_pts and github_data.get("red_flags"):
            gh_pts -= 10

        # Certificate (15 pts)
        cert_pts = 15 if (cert_ok and s_low in cert_course) else 0

        scores[skill] = min(100, mcq_pts + gh_pts + cert_pts)
    return scores

# 3. Runner Function
def run_scoring_agent(
    resume_data: dict,
    cert_data: dict,
    github_data: dict,
    answer_key: dict,
    user_answers: Dict[str, str],
) -> dict:
    skill_scores = calculate_skill_scores(
        resume_data.get("claimed_skills", []), github_data, cert_data, answer_key, user_answers
    )
    summary = summary_chain.invoke({
        "scores_json": json.dumps(skill_scores),
        "red_flags": github_data.get("red_flags", []),
    })
    return {
        "candidate_name": resume_data.get("candidate_name", "Unknown"),
        "skill_scores": skill_scores,
        "one_line_description": summary.one_line_description,
        "limitations": summary.limitations,
    }

# Quick test
if __name__ == "__main__":
    print(json.dumps(run_scoring_agent(
        {"candidate_name": "Alex", "claimed_skills": ["Python", "AWS"]},
        {"course_name": "AWS Cloud Practitioner", "status": "VERIFIED"},
        {"verified_skills": ["Python"], "red_flags": []},
        {1: {"skill": "Python", "correct_option": "A"}, 2: {"skill": "AWS", "correct_option": "B"}},
        {"1": "A", "2": "B"},
    ), indent=2))