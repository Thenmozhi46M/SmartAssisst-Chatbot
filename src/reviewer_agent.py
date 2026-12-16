import os
from pydantic import BaseModel, Field
from google import genai
from google.genai import types


class ReviewComment(BaseModel):
    line_number: int = Field(description="Exact [Line X] number from the annotated diff")
    severity: str = Field(description="CRITICAL, WARNING, or STYLE")
    issue: str = Field(description="Clear explanation of the bug, security risk, or style issue")
    suggestion: str = Field(description="Refactored replacement code for that line or block")


class FileReviewResult(BaseModel):
    summary: str = Field(description="One-sentence summary of changes in this file")
    comments: list[ReviewComment]


def review_code_chunk(file_path: str, diff_chunk: str, strictness: str = "medium") -> FileReviewResult:
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

    prompt = f"""
    You are a senior software engineer performing an automated code review on a GitHub Pull Request.
    Strictness level: {strictness}
    - 'relaxed': Report ONLY CRITICAL bugs and security vulnerabilities.
    - 'medium': Report CRITICAL bugs and WARNING maintainability/logic issues.
    - 'strict': Report CRITICAL, WARNING, and minor STYLE improvements.

    Rules:
    1. Only comment on lines marked with [Line X] that start with '+'.
    2. Use the exact integer X from [Line X] for 'line_number'.
    3. Provide working, refactored code in 'suggestion'.

    File: {file_path}
    Annotated Diff:
    {diff_chunk}
    """

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=FileReviewResult,
            temperature=0.2,
        ),
    )

    return FileReviewResult.model_validate_json(response.text)
