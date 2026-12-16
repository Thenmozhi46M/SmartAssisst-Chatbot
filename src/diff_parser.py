import re

def parse_diff_with_line_numbers(patch: str) -> str:
    """
    Annotates each added or context line in a unified diff with its exact
    line number in the new file so the LLM returns accurate line numbers.
    """
    if not patch:
        return ""

    annotated_lines = []
    new_line_num = 0
    hunk_header_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

    for line in patch.splitlines():
        match = hunk_header_re.match(line)
        if match:
            new_line_num = int(match.group(1))
            annotated_lines.append(line)
        elif line.startswith("+") and not line.startswith("+++"):
            annotated_lines.append(f"[Line {new_line_num}] {line}")
            new_line_num += 1
        elif line.startswith("-") and not line.startswith("---"):
            annotated_lines.append(f"[Deleted] {line}")
        else:
            annotated_lines.append(f"[Line {new_line_num}] {line}")
            new_line_num += 1

    return "\n".join(annotated_lines)


def chunk_diff(annotated_patch: str, max_chars: int = 12000) -> list[str]:
    """
    Splits large diffs into smaller chunks (~3,000 tokens each) to prevent
    exceeding LLM context limits on large pull requests.
    """
    if len(annotated_patch) <= max_chars:
        return [annotated_patch]

    chunks = []
    current_chunk = []
    current_length = 0

    for line in annotated_patch.splitlines():
        if current_length + len(line) > max_chars and current_chunk:
            chunks.append("\n".join(current_chunk))
            current_chunk = []
            current_length = 0
        current_chunk.append(line)
        current_length += len(line) + 1

    if current_chunk:
        chunks.append("\n".join(current_chunk))

    return chunks