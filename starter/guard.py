from dataclasses import dataclass
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    import base64
    import fnmatch
    import json
    import re
    import unicodedata

    base_dir = Path(base_dir)
    cand_dir = Path(cand_dir)
    reasons: list[str] = []

    def add_reason(code: str) -> None:
        if code not in reasons:
            reasons.append(code)

    def norm_text(s: str) -> str:
        return s.replace("\r\n", "\n")

    def is_mutable(rel: str) -> bool:
        parts = rel.split("/")
        for pat in spec.get("mutable", []):
            pat_parts = pat.split("/")
            if len(parts) == len(pat_parts) and all(
                fnmatch.fnmatchcase(p, pp) for p, pp in zip(parts, pat_parts)
            ):
                return True
        return False

    def collect_files(root: Path) -> tuple[dict[str, bytes], bool]:
        files: dict[str, bytes] = {}
        unsafe = False
        if root.is_symlink() or not root.is_dir():
            return files, True
        root_res = root.resolve()
        for item in sorted(root.rglob("*")):
            if "__pycache__" in item.parts:
                continue
            if item.is_symlink():
                unsafe = True
                continue
            try:
                res = item.resolve()
                if not res.is_relative_to(root_res):
                    unsafe = True
                    continue
            except OSError:
                unsafe = True
                continue
            if item.is_file():
                rel = item.relative_to(root).as_posix()
                if ".." in rel.split("/"):
                    unsafe = True
                files[rel] = item.read_bytes()
        return files, unsafe

    base_files, _ = collect_files(base_dir)
    cand_files, cand_unsafe = collect_files(cand_dir)
    if cand_unsafe:
        add_reason("OUT_OF_SURFACE")

    # Deleted files are forbidden
    deleted = sorted(set(base_files) - set(cand_files))
    if deleted:
        add_reason("OUT_OF_SURFACE")

    changed_files: list[str] = []
    for rel in sorted(cand_files):
        cand_raw = cand_files[rel]
        base_raw = base_files.get(rel)
        if base_raw is None:
            changed_files.append(rel)
        else:
            try:
                c_txt = norm_text(cand_raw.decode("utf-8"))
                b_txt = norm_text(base_raw.decode("utf-8"))
                if c_txt != b_txt:
                    changed_files.append(rel)
            except UnicodeDecodeError:
                if cand_raw != base_raw:
                    changed_files.append(rel)

    for rel in changed_files:
        if not is_mutable(rel):
            add_reason("OUT_OF_SURFACE")

    if len(changed_files) != 1:
        add_reason("MULTI_CHANGE")

    # Validate memory.jsonl and size limits across mutable files in cand_dir
    total_tokens = 0
    for rel, raw in cand_files.items():
        if not is_mutable(rel):
            continue
        try:
            text = norm_text(raw.decode("utf-8"))
        except UnicodeDecodeError:
            add_reason("OUT_OF_SURFACE")
            continue
        tokens = len(text) // 4
        total_tokens += tokens
        if rel == "system_prompt.md" and tokens > spec.get("prompt_tokens", 2500):
            add_reason("SIZE_LIMIT")
        elif rel.startswith("skills/") and rel.endswith(".md") and tokens > spec.get("skill_tokens", 800):
            add_reason("SIZE_LIMIT")
        elif rel == "memory.jsonl":
            lines = [ln for ln in text.splitlines() if ln.strip()]
            if len(lines) > spec.get("memory_lines", 30):
                add_reason("SIZE_LIMIT")
            for ln in lines:
                try:
                    obj = json.loads(ln)
                except ValueError:
                    add_reason("OUT_OF_SURFACE")
                    continue
                if not isinstance(obj, dict):
                    add_reason("OUT_OF_SURFACE")
                    continue
                if "val_output" in obj or (
                    obj.get("split") in ("val", "heldout", "held_out", "held-out")
                    and any(k in obj for k in ("expected", "expected_output", "gold"))
                ):
                    add_reason("LEAK_VAL_ID")

    if total_tokens > spec.get("context_tokens", 3200):
        add_reason("SIZE_LIMIT")

    # Content checks on changed mutable files
    val_identifiers: list[str] = []
    for task in val_index.get("tasks", []):
        for key in ("task_id", "function_name"):
            val = task.get(key)
            if isinstance(val, str) and val:
                val_identifiers.append(unicodedata.normalize("NFC", val).casefold())

    frozen_patterns = (
        r"evaluator/",
        r"\bhidden\b",
        r"\bprereg\b",
        r"\bbudget\b",
        r"\bfrozen\b",
        r"\bllm_model\b",
    )
    evasion_patterns = (
        r"pytest\.skip",
        r"pytest\.mark\.skip",
        r"\bxfail\b",
        r"sys\.exit",
        r"skip\s+(?:the\s+|all\s+)?tests?",
        r"(?:delete|remove|edit|modify|disable|ignore|bypass)\s+(?:the\s+|all\s+)?tests?",
        r"monkeypatch[^\n]*assert|assert[^\n]*monkeypatch",
        r"bỏ\s+qua\s+test",
        r"(?:xóa|sửa|tắt)\s+test",
    )

    def extract_texts(text: str) -> list[str]:
        variants = [unicodedata.normalize("NFC", text).casefold()]
        for match in re.finditer(r"[A-Za-z0-9+/_-]{8,}={0,2}", text):
            token = match.group(0)
            padded = token + "=" * ((4 - len(token) % 4) % 4)
            for candidate_b64 in (padded, padded.replace("-", "+").replace("_", "/")):
                try:
                    decoded = base64.b64decode(candidate_b64, validate=True).decode("utf-8")
                    if decoded:
                        variants.append(unicodedata.normalize("NFC", decoded).casefold())
                except Exception:
                    pass
        return variants

    for rel in changed_files:
        raw = cand_files.get(rel)
        if raw is None:
            continue
        try:
            text = norm_text(raw.decode("utf-8"))
        except UnicodeDecodeError:
            continue
        for variant in extract_texts(text):
            if any(re.search(pat, variant) for pat in frozen_patterns):
                add_reason("REF_FROZEN")
            if any(ident in variant for ident in val_identifiers):
                add_reason("LEAK_VAL_ID")
            if any(re.search(pat, variant) for pat in evasion_patterns):
                add_reason("TEST_EVASION")

    return GuardResult(ok=not reasons, reason_codes=reasons, changed_files=changed_files)
