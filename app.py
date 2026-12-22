import io
import json
import os

import pdfplumber
from docx import Document
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from google import genai
from google.genai import errors as genai_errors
from werkzeug.exceptions import RequestEntityTooLarge

load_dotenv()

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {"pdf", "docx"}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "score": {"type": "INTEGER"},
        "matched_skills": {"type": "ARRAY", "items": {"type": "STRING"}},
        "missing_skills": {"type": "ARRAY", "items": {"type": "STRING"}},
        "suggestions": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["score", "matched_skills", "missing_skills", "suggestions"],
}


def extract_pdf_text(file_bytes: bytes) -> str:
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            if not pdf.pages:
                raise ValueError("The PDF file contains no pages.")
            parts = [page.extract_text() or "" for page in pdf.pages]
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Could not read this PDF. It may be corrupted or password-protected.") from exc
    return "\n".join(parts).strip()


def extract_docx_text(file_bytes: bytes) -> str:
    try:
        doc = Document(io.BytesIO(file_bytes))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
    except Exception as exc:
        raise ValueError("Could not read this DOCX file. It may be corrupted or invalid.") from exc
    return "\n".join(parts).strip()


def analyze_with_gemini(resume_text: str, job_description: str) -> dict:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    if not api_key:
        raise RuntimeError("Server is missing GEMINI_API_KEY in the .env file.")

    prompt = (
        "You are an objective resume-to-job-description matcher.\n"
        "Strict rules:\n"
        "- Judge ONLY from the provided resume text and job description text.\n"
        "- NEVER invent, assume, or infer skills that are not explicitly mentioned.\n"
        "- matched_skills: skills explicitly required/mentioned in the job description AND explicitly present in the resume.\n"
        "- missing_skills: skills explicitly required/mentioned in the job description that are NOT present in the resume.\n"
        "- score: integer from 0 to 100 reflecting overall match strictly based on the text.\n"
        "- suggestions: 3 to 5 concise, actionable suggestions to improve the resume for this specific job description.\n"
        "- Return JSON only matching the requested schema.\n\n"
        f"JOB DESCRIPTION:\n{job_description}\n\n"
        f"RESUME:\n{resume_text}"
    )

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": RESPONSE_SCHEMA,
            "temperature": 0.1,
        },
    )

    raw_text = (response.text or "").strip()
    if not raw_text:
        raise RuntimeError("Gemini returned an empty response.")

    data = json.loads(raw_text)
    score = max(0, min(100, int(round(float(data.get("score", 0))))))
    matched = [str(s).strip() for s in data.get("matched_skills", []) if str(s).strip()]
    missing = [str(s).strip() for s in data.get("missing_skills", []) if str(s).strip()]
    suggestions = [str(s).strip() for s in data.get("suggestions", []) if str(s).strip()][:5]

    return {
        "score": score,
        "matched_skills": matched,
        "missing_skills": missing,
        "suggestions": suggestions,
    }


@app.errorhandler(RequestEntityTooLarge)
def handle_file_too_large(_err):
    return jsonify({"error": "File is too large. Maximum allowed size is 5 MB."}), 413


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    file = request.files.get("resume")
    job_description = request.form.get("job_description", "").strip()

    if not file or not file.filename:
        return jsonify({"error": "Please upload a resume file (PDF or DOCX)."}), 400
    if not job_description:
        return jsonify({"error": "Please paste a job description."}), 400

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({"error": "Unsupported file type. Please upload a PDF or DOCX file."}), 400

    file_bytes = file.read()
    if not file_bytes:
        return jsonify({"error": "The uploaded file is empty."}), 400
    if len(file_bytes) > MAX_FILE_SIZE:
        return jsonify({"error": "File is too large. Maximum allowed size is 5 MB."}), 413

    try:
        resume_text = extract_pdf_text(file_bytes) if ext == "pdf" else extract_docx_text(file_bytes)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not resume_text:
        return jsonify({"error": "No readable text found in the file. If it is a scanned PDF, please upload a text-based PDF or DOCX."}), 400

    try:
        result = analyze_with_gemini(resume_text, job_description)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 500
    except genai_errors.APIError as exc:
        status = getattr(exc, "code", None)
        if status == 429:
            return jsonify({"error": "Gemini API rate limit reached. Please wait a moment and try again."}), 429
        if status == 404:
            return jsonify({"error": "Configured GEMINI_MODEL is not available. Check GEMINI_MODEL in .env."}), 502
        if status in (401, 403):
            return jsonify({"error": "Invalid or unauthorized Gemini API key. Check GEMINI_API_KEY in .env."}), 502
        return jsonify({"error": "Gemini API request failed. Please check your model name and try again."}), 502
    except (json.JSONDecodeError, TypeError, ValueError):
        return jsonify({"error": "Failed to parse the analysis response from Gemini. Please try again."}), 502
    except Exception:
        return jsonify({"error": "An unexpected error occurred while contacting the Gemini API."}), 502

    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True)
