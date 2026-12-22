# Resume Analyzer

Minimal web app that compares a resume (PDF/DOCX, max 5 MB) against a job description using the Gemini API and returns a match score, matched skills, missing skills, and 3–5 improvement suggestions.

Uploaded resumes are processed in memory and never stored.

## Setup & Run

1. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate      # Windows
   # source venv/bin/activate  # macOS/Linux
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment variables:
   ```bash
   copy .env.example .env      # Windows
   # cp .env.example .env      # macOS/Linux
   ```
   Edit `.env` and set your `GEMINI_API_KEY` (and change `GEMINI_MODEL` if desired; default is `gemini-3.5-flash-lite`).

4. Start the app:
   ```bash
   python app.py
   ```

5. Open `http://127.0.0.1:5000` in your browser.
