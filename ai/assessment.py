import json
from typing import List, Literal
from pydantic import BaseModel, Field
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate

# 1. Structured Output Schema (Pydantic v2 uses min_length/max_length for lists)
class AssessmentQuestion(BaseModel):
    id: int
    skill: str
    question: str
    options: List[str] = Field(min_length=4, max_length=4, description="4 choices starting with A), B), C), D)")
    correct_option: Literal["A", "B", "C", "D"]
    difficulty: Literal["easy", "medium", "hard"]

class Assessment(BaseModel):
    questions: List[AssessmentQuestion] = Field(description="Exactly 10 targeted MCQs")

# 2. Prompt & LLM
prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are a technical assessor. Generate exactly 10 practical MCQs covering the "
        "candidate's claimed skills, certificates, and GitHub projects. Prioritize skills "
        "with missing proof or GitHub red flags. Return valid JSON matching the schema."
    ),
    (
        "user",
        "Resume analysis:\n{resume_json}\n\n"
        "Certificate analysis:\n{cert_json}\n\n"
        "GitHub analysis:\n{github_json}"
    ),
])

llm = ChatOllama(model="llama3.2:1b", temperature=0)
question_generator = prompt | llm.with_structured_output(Assessment)

# 3. Runner Function
def run_assessment_agent(resume_data: dict, cert_data: dict, github_data: dict) -> dict:
    result = question_generator.invoke({
        "resume_json": json.dumps(resume_data, indent=2),
        "cert_json": json.dumps(cert_data, indent=2),
        "github_json": json.dumps(github_data, indent=2),
    })

    questions = result.questions[:10]
    # Keep full_questions (with correct_option) on backend; send public_questions to frontend
    public_questions = [q.model_dump(exclude={"correct_option"}) for q in questions]
    answer_key = {q.id: {"skill": q.skill, "correct_option": q.correct_option} for q in questions}

    return {
        "count": len(questions),
        "public_questions": public_questions,
        "answer_key": answer_key,
    }

# Quick test
if __name__ == "__main__":
    sample = run_assessment_agent(
        {"claimed_skills": ["Python", "LangChain", "AWS"]},
        {"course_name": "AWS Cloud Practitioner", "status": "VERIFIED"},
        {"verified_skills": ["Python"], "red_flags": ["No AWS config found"]},
    )
    print(json.dumps(sample["public_questions"], indent=2))