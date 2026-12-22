"""
Document Generator Service
Writes official letters and justification documents with a local language model and saves them as Word files.
"""

import json
import os
import re
import uuid
from typing import Any, Dict, List, Optional

import requests
import uvicorn
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "/app/outputs")
TEMPLATE_DIR = os.getenv("TEMPLATE_DIR", "/app/templates")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
MODEL_NAME = os.getenv("MODEL_NAME", "gemma3:27b")

app = FastAPI(title="Document Generator Service", version="1.0.0")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve the generated files
os.makedirs(OUTPUT_DIR, exist_ok=True)
app.mount("/outputs", StaticFiles(directory=OUTPUT_DIR), name="outputs")


class Signatory(BaseModel):
    name: str
    title: str


class DocumentRequest(BaseModel):
    subject: str
    brief: str
    signatories: List[Signatory] = []
    format_type: str = "official_letter"  # "official_letter" or "justification"


class DocumentResponse(BaseModel):
    success: bool
    message: str
    file_path: str
    filename: str
    content: str


FORMATS = {
    "official_letter": """Write one official letter:
    - Write only the body of the letter; the subject line is added separately
    - Use formal language and close with a polite request for the necessary action
    - Keep it short: 2-3 paragraphs
    - Do not write a reference number, date, sender or distribution list""",
    "justification": """Write a justification document without headings, in paragraphs of 2-3 sentences:
    - Introduction: why the subject matters
    - Current situation
    - Need and reasons
    - Expected benefits
    - Conclusion and proposal
    Use formal language.""",
}


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "template-rewrite"}


def call_ollama(prompt: str) -> str:
    """Ask the language model for a text"""
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.7, "top_p": 0.9},
            },
            timeout=60,
        )
        response.raise_for_status()
        return response.json().get("response", "")
    except Exception as e:
        print(f"Error calling Ollama: {e}")
        return ""


def read_docx(path: str) -> Optional[Dict[str, Any]]:
    """Read an example document: the first line is the title, the rest is the content"""
    lines = [p.text.strip() for p in Document(path).paragraphs if p.text.strip()]
    if not lines:
        return None
    return {"title": lines[0], "content": "\n".join(lines[1:])}


def load_examples(format_type: str) -> List[Dict[str, Any]]:
    """Load the example documents (.json or .docx) of a format; they show the model the expected style"""
    folder = os.path.join(TEMPLATE_DIR, format_type)
    examples = []
    if not os.path.isdir(folder):
        return examples
    for filename in sorted(os.listdir(folder)):
        path = os.path.join(folder, filename)
        try:
            if filename.endswith(".json"):
                with open(path, "r", encoding="utf-8") as f:
                    examples.append(json.load(f))
            elif filename.endswith(".docx"):
                example = read_docx(path)
                if example:
                    examples.append(example)
        except Exception as e:
            print(f"Error loading template {filename}: {e}")
    return examples


def split_label(content: str, label: str, default: str) -> tuple:
    """Take a line such as "TITLE: ..." out of the answer; returns its value and the remaining text"""
    match = re.search(rf"^\W*{label}:\s*(.+)$", content, re.MULTILINE)
    if not match:
        return default, content
    value = match.group(1).strip(" []*")
    return value or default, (content[:match.start()] + content[match.end():]).strip()


def generate_content(request: DocumentRequest) -> tuple:
    """Write the document; returns title, content and a short file name"""
    examples_text = ""
    for i, example in enumerate(load_examples(request.format_type)[:2], 1):
        examples_text += f"\nExample {i}:\nTitle: {example.get('title', '')}\nContent: {example.get('content', '')[:200]}...\n"
    if examples_text:
        examples_text = "\nFollow the structure and style of these examples:" + examples_text

    prompt = f"""
    Subject: {request.subject}
    Brief: {request.brief}
    {examples_text}
    First write these two lines:
    TITLE: [a title that fits the content]
    FILE NAME: [short name, 2-3 words]

    Then write the document in the language of the brief.
    {FORMATS[request.format_type]}
    """
    content = call_ollama(prompt)
    title, content = split_label(content, "TITLE", request.subject)
    file_name, content = split_label(content, "FILE NAME", request.format_type)
    return title, content.strip(), file_name


def format_signatures(signatories: List[Signatory]) -> List[str]:
    """Signature lines: up to three people side by side, more people in rows of two"""
    per_row = len(signatories) if len(signatories) <= 3 else 2
    width = 25 if per_row == 3 else 30
    lines = []
    for i in range(0, len(signatories), per_row or 1):
        row = signatories[i:i + per_row]
        lines.append(" ".join(f"{s.name:^{width}}" for s in row))
        lines.append(" ".join(f"{s.title:^{width}}" for s in row))
    return lines


def save_document(doc: Document, file_name: str) -> tuple:
    """Save the Word file under a safe, unique name"""
    safe = "".join(c for c in file_name if c.isalnum() or c in " -_").strip().replace(" ", "_")[:30]
    filename = f"{safe or 'document'}_{uuid.uuid4().hex[:8]}.docx"
    path = os.path.join(OUTPUT_DIR, filename)
    doc.save(path)
    return path, filename


def create_official_letter(title: str, content: str, file_name: str) -> tuple:
    """Letter with a subject line and justified paragraphs, without signatures"""
    doc = Document()
    doc.add_paragraph(f"Subject: {title}").alignment = WD_ALIGN_PARAGRAPH.LEFT
    doc.add_paragraph()
    for text in content.split("\n"):
        if text.strip():
            paragraph = doc.add_paragraph(text.strip())
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            paragraph.paragraph_format.first_line_indent = Inches(0.5)
    return save_document(doc, file_name)


def create_justification(title: str, content: str, signatories: List[Signatory], file_name: str) -> tuple:
    """Document with a centred title and signature lines at the end"""
    doc = Document()
    doc.add_heading(title, 0).alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()
    doc.add_paragraph(content).alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for _ in range(3):
        doc.add_paragraph()
    for line in format_signatures(signatories):
        doc.add_paragraph(line).alignment = WD_ALIGN_PARAGRAPH.CENTER
    return save_document(doc, file_name)


@app.post("/generate-document", response_model=DocumentResponse)
async def generate_document(request: DocumentRequest):
    """Create a Word document in the requested format"""
    if request.format_type not in FORMATS:
        raise HTTPException(status_code=400, detail=f"format_type must be one of: {', '.join(FORMATS)}")

    title, content, file_name = generate_content(request)
    if not content:
        raise HTTPException(status_code=502, detail="The language model returned no content")

    try:
        if request.format_type == "official_letter":
            path, filename = create_official_letter(title, content, file_name)
        else:
            path, filename = create_justification(title, content, request.signatories, file_name)
    except Exception as e:
        print(f"Error creating the document: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    return DocumentResponse(
        success=True, message="Document created", file_path=path, filename=filename, content=content
    )


@app.get("/templates")
async def get_templates():
    """List the document formats"""
    return {
        "templates": [
            {"id": "official_letter", "name": "Official letter", "fields": ["subject", "brief"]},
            {"id": "justification", "name": "Justification", "fields": ["subject", "brief", "signatories"]},
        ]
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8007)))
