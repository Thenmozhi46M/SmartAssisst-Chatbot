import os
import json
import hashlib
from dotenv import load_dotenv
from github import Github
from diff_parser import parse_diff_with_line_numbers, chunk_diff
from reviewer_agent import review_code_chunk, FileReviewResult

load_dotenv()

CACHE_FILE = ".review_cache.json"
ALLOWED_SEVERITIES = {
    "relaxed": {"CRITICAL"},
    "medium": {"CRITICAL", "WARNING"},
    "strict": {"CRITICAL", "WARNING", "STYLE"},
}


def load_cache() -> dict:
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(cache: dict) -> None:
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2)


def run_review():
    github_token = os.environ["GITHUB_TOKEN"]
    repo_name = os.environ["REPO_NAME"]          # Format: "username/repo-name"
    pr_number = int(os.environ["PR_NUMBER"])
    strictness = os.getenv("STRICTNESS", "medium").lower()
    allowed = ALLOWED_SEVERITIES.get(strictness, {"CRITICAL", "WARNING"})

    gh = Github(github_token)
    repo = gh.get_repo(repo_name)
    pr = repo.get_pull(pr_number)
    latest_commit = pr.get_commits().reversed[0]

    cache = load_cache()
    inline_comments = []
    summaries = []

    for file in pr.get_files():
        if not file.patch or file.status == "removed":
            continue

        patch_hash = hashlib.sha256(f"{strictness}:{file.patch}".encode()).hexdigest()

        if patch_hash in cache:
            result = FileReviewResult.model_validate(cache[patch_hash])
        else:
            annotated = parse_diff_with_line_numbers(file.patch)
            chunks = chunk_diff(annotated)
            all_comments = []
            file_summary = ""

            for chunk in chunks:
                chunk_res = review_code_chunk(file.filename, chunk, strictness)
                file_summary = chunk_res.summary
                all_comments.extend(chunk_res.comments)

            result = FileReviewResult(summary=file_summary, comments=all_comments)
            cache[patch_hash] = result.model_dump()

        summaries.append(f"- **{file.filename}**: {result.summary}")

        for c in result.comments:
            if c.severity.upper() in allowed:
                body = f"**[{c.severity.upper()}]** {c.issue}\n\n```suggestion\n{c.suggestion}\n```"
                inline_comments.append({
                    "path": file.filename,
                    "line": c.line_number,
                    "body": body,
                })

    save_cache(cache)

    review_body = "## 🤖 CodeReviewer AI Summary\n\n" + "\n".join(summaries)
    if inline_comments:
        pr.create_review(
            commit=latest_commit,
            body=review_body,
            event="COMMENT",
            comments=inline_comments,
        )
        print(f"Posted {len(inline_comments)} inline review comments.")
    else:
        pr.create_issue_comment(review_body + "\n\n✅ No issues found at current strictness level.")
        print("Posted summary comment (no inline issues found).")


if __name__ == "__main__":
    run_review()