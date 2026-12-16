import os
import time
from typing import List
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
class ReviewIssue(BaseModel):
    line: int = Field(description="Exact line number in the new file where the issue occurs.")
    severity: str = Field(description="One of: CRITICAL, WARNING, SUGGESTION")
    category: str = Field(description="One of: Bug, Security, Performance, Style")
    comment: str = Field(description="Clear explanation of the problem and why it matters.")
    suggested_fix: str = Field(description="Concrete refactored code snippet or fix.")
class FileReviewResult(BaseModel):
    summary: str = Field(description="Brief 1-2 sentence summary of the changes in this file.")
    issues: List[ReviewIssue] = Field(default_factory=list)
STRICTNESS_RULES = {
    "critical": "Report ONLY CRITICAL bugs, crashes, or security vulnerabilities.",
    "standard": "Report CRITICAL bugs, security flaws, and major WARNINGs.",
    "strict": "Report CRITICAL bugs, WARNINGs, and minor Style/Performance SUGGESTIONs.",
}
MODELS_TO_TRY = ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-3-flash-preview"]
def review_code_chunk(filename: str, diff_chunk: str, strictness: str = "standard") -> FileReviewResult:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is missing.")
    client = genai.Client(api_key=api_key)
    rule = STRICTNESS_RULES.get(strictness.lower(), STRICTNESS_RULES["standard"])
    prompt = f"""You are a senior software engineer performing an automated GitHub Pull Request code review.
File: {filename}
Strictness Level: {strictness.upper()} ({rule})
Analyze the unified diff below. Only report issues on added/modified lines (lines starting with '+' and annotated with [Line N]).
Be concise, constructive, and avoid false positives. If no issues match the strictness level, return an empty issues list.
Diff:
{diff_chunk}
"""
    last_error = None
    for model_name in MODELS_TO_TRY:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=FileReviewResult,
                        temperature=0.2,
                    ),
                )
                return FileReviewResult.model_validate_json(response.text)
            except Exception as exc:
                last_error = exc
                time.sleep(3)
    raise RuntimeError(f"All Gemini models failed after retries: {last_error}")
