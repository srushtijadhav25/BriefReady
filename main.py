import json
import os
import re
import time
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from google import genai
from google.genai import types

load_dotenv(dotenv_path=Path(__file__).parent / ".env", override=True)

app = FastAPI(title="BriefReady API")

VAGUE_TERMS = [
    "modern", "simple", "super simple", "clean", "asap", "quickly", "fast",
    "soon", "affordable", "cheap", "user-friendly", "nice", "good", "best",
    "sleek", "minimal", "basic", "flexible", "etc", "professional", "soonest"
]

class AnalyzeRequest(BaseModel):
    text: str

def scan_vague_terms(text: str) -> list[str]:
    """Stage 1: Deterministic rule-based vague word scanner."""
    found = []
    seen = set()
    for term in VAGUE_TERMS:
        pattern = re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE)
        for match in pattern.finditer(text):
            exact = match.group(0)
            if exact.lower() not in seen:
                seen.add(exact.lower())
                found.append(exact)
    return found

def normalize(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())

def verify_and_clean(original_text: str, raw_data: dict, vague_terms: list[str]) -> dict:
    """Stage 3: Code-level quote verifier to block hallucinated details."""
    norm_orig = normalize(original_text)
    hallucinations_caught = 0
    verified_items = []

    for item in raw_data.get("items", []):
        category = str(item.get("category", "General")).strip()
        status = str(item.get("status", "Missing")).strip()
        detail = str(item.get("detail", "To be confirmed")).strip()
        quote = str(item.get("quote", "")).strip()

        if status not in ("Confirmed", "Unclear", "Missing"):
            status = "Missing"

        if status in ("Confirmed", "Unclear"):
            if not quote or normalize(quote) not in norm_orig:
                status = "Missing"
                detail = "To be confirmed"
                quote = ""
                hallucinations_caught += 1

        if status == "Missing":
            detail = "To be confirmed"
            quote = ""

        verified_items.append({
            "category": category,
            "status": status,
            "detail": detail,
            "quote": quote
        })

    checklist = [
        str(c).strip() for c in raw_data.get("deliverables_checklist", [])
        if str(c).strip()
    ]

    questions = []
    for q in raw_data.get("questions", []):
        q_text = str(q.get("question", "")).strip()
        priority = str(q.get("priority", "Clarification")).strip()
        if priority not in ("Blocker", "Clarification"):
            priority = "Clarification"
        if q_text:
            questions.append({"priority": priority, "question": q_text})

    return {
        "original_text": original_text,
        "vague_terms": vague_terms,
        "items": verified_items,
        "deliverables_checklist": checklist,
        "questions": questions[:8],
        "hallucinations_caught": hallucinations_caught
    }

@app.get("/")
def serve_home():
    return FileResponse(Path(__file__).parent / "index.html")

@app.post("/api/analyze")
def analyze_brief(req: AnalyzeRequest):
    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Please paste a client project request first.")
    if len(text) < 5:
        raise HTTPException(status_code=400, detail="Message is too short. Paste a real project request to review.")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="Server missing GEMINI_API_KEY in environment variables.")

    # Stage 1: Rule-based scan
    vague_terms = scan_vague_terms(text)

    # Stage 2: Gemini structured extraction with fallback models
    prompt = f"""
You are BriefReady, a strict project brief auditor for freelancers.
Analyze the client request below and extract requirements WITHOUT inventing or assuming anything.

Rules:
1. Evaluate these 6 categories: Deliverables, Features, Timeline / Deadline, Content Ownership, Budget, Definition of Done.
2. Label each item strictly as "Confirmed", "Unclear", or "Missing".
3. For EVERY "Confirmed" or "Unclear" item, "quote" MUST be an EXACT verbatim substring copied from the client request.
4. If a detail is not stated, set status to "Missing", detail to "To be confirmed", and quote to "".
5. If a phrase is vague (like {vague_terms}), label it "Unclear" and quote the exact vague phrase.
6. "deliverables_checklist" must ONLY list confirmed deliverables. If none are confirmed, return an empty list [].
7. "questions" must be a short, prioritized list (max 6) of practical questions to ask the client, labeled "Blocker" or "Clarification".

Return ONLY valid JSON matching this exact structure:
{{
  "items": [
    {{"category": "Deliverables", "status": "Confirmed|Unclear|Missing", "detail": "...", "quote": "exact substring or empty"}}
  ],
  "deliverables_checklist": ["..."],
  "questions": [
    {{"priority": "Blocker|Clarification", "question": "..."}}
  ]
}}

Client Request:
\"\"\"{text}\"\"\"
"""

    models_to_try = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]
    raw_data = None

    client = genai.Client(api_key=api_key)
    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            raw_data = json.loads(response.text)
            break
        except Exception:
            time.sleep(1)

    if raw_data is None:
        raise HTTPException(
            status_code=503,
            detail="AI service is temporarily busy. Please click Analyze Request again in a few seconds."
        )

    # Stage 3: Code-level quote verification
    return verify_and_clean(text, raw_data, vague_terms)
