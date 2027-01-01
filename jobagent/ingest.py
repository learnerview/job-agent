import base64
import io
import re
from pathlib import Path

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage
from pypdf import PdfReader

from .config import GROQ_MODEL, VISION_MODEL, groq_enabled
from .match import ALIASES

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+91[\s-]?)?\d{5}[\s-]?\d{5}")
LINKEDIN = re.compile(r"https?://(?:www\.)?linkedin\.com/in/[^\s)\]]+")
GITHUB = re.compile(r"https?://(?:www\.)?github\.com/[^\s)\]]+")
SKILL_VOCAB = sorted(set(ALIASES) | {"html", "css", "javascript", "redis", "postgresql", "mysql", "java", "spring boot"})


def extract_text(filename, content):
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(io.BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if suffix == ".docx":
        from docx import Document
        document = Document(io.BytesIO(content))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)
    if suffix in (".txt", ".tex", ".md"):
        return content.decode("utf-8", errors="replace")
    if suffix in (".png", ".jpg", ".jpeg", ".webp"):
        return _ocr_image(content, suffix.lstrip("."))
    raise ValueError("Unsupported file type. Use PDF, DOCX, TXT, TEX, PNG or JPG.")


def _ocr_image(content, extension):
    if groq_enabled():
        data = base64.b64encode(content).decode("ascii")
        message = HumanMessage(content=[
            {"type": "text", "text": "Transcribe this resume or job document exactly as plain text."},
            {"type": "image_url", "image_url": {"url": f"data:image/{extension};base64,{data}"}},
        ])
        return ChatGroq(model=VISION_MODEL, temperature=0, max_tokens=1500).invoke([message]).content
    try:
        import pytesseract
        from PIL import Image
        return pytesseract.image_to_string(Image.open(io.BytesIO(content)))
    except Exception as exc:
        raise ValueError("Image OCR needs GROQ_API_KEY or a local Tesseract install") from exc


def profile_from_text(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    joined = "\n".join(lines)
    lower = joined.lower()
    name = next((line for line in lines[:6] if 2 <= len(line.split()) <= 4 and line == line.upper()), "")
    skills = [skill for skill in SKILL_VOCAB if re.search(r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])", lower)]
    data = {
        "name": name or "Candidate",
        "email": (EMAIL.search(joined).group(0) if EMAIL.search(joined) else ""),
        "phone": (PHONE.search(joined).group(0).replace(" ", "") if PHONE.search(joined) else ""),
        "location": next((line for line in lines[:12] if re.search(r"india|remote|city|,", line, re.I)), ""),
        "links": {
            "github": (GITHUB.search(joined).group(0) if GITHUB.search(joined) else ""),
            "linkedin": (LINKEDIN.search(joined).group(0) if LINKEDIN.search(joined) else ""),
        },
        "skills": skills,
        "education": next((line for line in lines if re.search(r"b\.?tech|bachelor|university|college", line, re.I)), ""),
        "raw_excerpt": joined[:4000],
    }
    if groq_enabled():
        prompt = ("Extract resume facts as JSON with keys name, email, phone, location, links, skills, "
                  "education, projects, certifications. Do not invent facts.\n\n" + joined[:6000])
        try:
            reply = ChatGroq(model=GROQ_MODEL, temperature=0, max_tokens=900).invoke(prompt)
            import json
            parsed = json.loads(re.sub(r"^```json|```$", "", str(reply.content).strip()))
            if isinstance(parsed, dict):
                data.update({key: value for key, value in parsed.items() if value})
        except Exception:
            pass
    return data
