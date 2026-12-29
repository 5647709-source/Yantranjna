from typing import List
from pydantic import BaseModel, Field
from langchain_ollama import ChatOllama
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.prompts import ChatPromptTemplate

# 1. Structured Output Schema
class ProjectClaim(BaseModel):
    name: str
    technologies: List[str] = Field(default_factory=list)
    summary: str

class ResumeAnalysis(BaseModel):
    candidate_name: str = Field(description="Candidate's full name, or 'Unknown'")
    claimed_skills: List[str] = Field(description="List of technical skills claimed")
    projects: List[ProjectClaim] = Field(default_factory=list)

# 2. Prompt & LLM
prompt = ChatPromptTemplate.from_messages([
    ("system", "Extract only the candidate's name, claimed technical skills, and projects from the resume. Do not invent or assume anything."),
    ("user", "{resume_text}")
])

llm = ChatOllama(model="llama3.2:1b", temperature=0)
resume_agent = prompt | llm.with_structured_output(ResumeAnalysis)

# 3. Runner Function
def run_resume_agent(pdf_path: str) -> ResumeAnalysis:
    docs = PyPDFLoader(pdf_path).load()
    resume_text = "\n\n".join(doc.page_content for doc in docs)

    # Note: Pass resume_text through sentinel_runnable first!
    return resume_agent.invoke({"resume_text": resume_text})

# Quick test
if __name__ == "__main__":
    result = run_resume_agent("sample_resume.pdf")
    print(result.model_dump_json(indent=2))