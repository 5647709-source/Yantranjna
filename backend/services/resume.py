import io
from pypdf import PdfReader

KNOWN_SKILLS = [
    "python", "fastapi", "django", "flask", "sql", "postgresql", "sqlite",
    "react", "javascript", "typescript", "node", "html", "css",
    "docker", "kubernetes", "aws", "git", "linux",
    "ai", "ml", "pytorch", "tensorflow", "langchain", "langgraph", "rust", "java", "c++",
]


def extract_resume_skills(pdf_bytes: bytes) -> dict:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    full_text = "\n".join((page.extract_text() or "") for page in reader.pages)
    lower_text = full_text.lower()

    found_skills = sorted({skill for skill in KNOWN_SKILLS if skill in lower_text})
    return {
        "pages": len(reader.pages),
        "char_count": len(full_text),
        "skills": found_skills,
    }