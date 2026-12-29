from typing import Optional
import requests
from pydantic import BaseModel
from langchain_ollama import ChatOllama
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.prompts import ChatPromptTemplate
from pyhanko.pdf_utils.reader import PdfFileReader
from pyhanko.sign.validation import validate_pdf_signature

# 1. Extraction Schema
class CertInfo(BaseModel):
    candidate_name: str
    issuer: str
    course_name: str
    date: str
    verification_url: Optional[str] = None

prompt = ChatPromptTemplate.from_messages([
    ("system", "Extract certificate details strictly from the text. Return null for missing fields."),
    ("user", "{cert_text}")
])

llm = ChatOllama(model="llama3.2:1b", temperature=0)
cert_extractor = prompt | llm.with_structured_output(CertInfo)

# 2. Deterministic Verification Checks
def check_pdf_signature(pdf_path: str) -> str:
    with open(pdf_path, "rb") as f:
        sigs = PdfFileReader(f).embedded_signatures
        if not sigs:
            return "NO_EMBEDDED_SIGNATURE"
        status = validate_pdf_signature(sigs[0])
        return "VALID_SIGNATURE" if (status.intact and status.valid) else "INVALID_SIGNATURE"

def check_url(url: Optional[str]) -> bool:
    if not url or not url.startswith("http"):
        return False
    try:
        return requests.get(url, timeout=5).status_code == 200
    except requests.RequestException:
        return False

# 3. Runner Function
def run_certificate_agent(pdf_path: str, resume_name: str) -> dict:
    docs = PyPDFLoader(pdf_path).load()
    cert_text = "\n\n".join(doc.page_content for doc in docs)

    info = cert_extractor.invoke({"cert_text": cert_text})
    sig_status = check_pdf_signature(pdf_path)
    url_live = check_url(info.verification_url)
    name_match = resume_name.lower() in info.candidate_name.lower()

    status = "VERIFIED" if (sig_status == "VALID_SIGNATURE" or url_live) and name_match else "UNVERIFIED"
    return {**info.model_dump(), "sig_status": sig_status, "url_live": url_live, "name_match": name_match, "status": status}

if __name__ == "__main__":
    print(run_certificate_agent("sample_cert.pdf", "John Doe"))