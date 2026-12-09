from pathlib import Path

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    import json

    if max_cards < 0:
        raise ValueError("max_cards không được âm")
    for cluster in clusters:
        if not isinstance(cluster, dict) or cluster.get("split") != "dev":
            raise ValueError("Chỉ chấp nhận cụm thuộc split dev")

    config_dir = Path(config_dir)
    limit = min(3, max_cards)
    cards: list[dict] = []
    for cluster in clusters[:limit]:
        summary_events: list[dict] = []
        for ev in cluster.get("evidence", []):
            if not isinstance(ev, dict) or ev.get("split", "dev") != "dev":
                raise ValueError("Evidence ngoài split dev")
            raw_ev = ev.get("event", {})
            summary_events.append({
                "suite": raw_ev.get("suite"),
                "passed": raw_ev.get("passed"),
                "attempt": raw_ev.get("attempt"),
                "failed_tags": raw_ev.get("failed_tags", []),
            })
        cards.append({
            "key": cluster["key"],
            "count": len(cluster.get("task_ids", [])),
            "events": summary_events,
        })

    config: dict[str, str] = {}
    prompt_path = config_dir / "system_prompt.md"
    if prompt_path.is_file():
        config["system_prompt.md"] = prompt_path.read_text(encoding="utf-8")
    skills_dir = config_dir / "skills"
    if skills_dir.is_dir():
        for skill_path in sorted(skills_dir.glob("*.md")):
            if skill_path.is_file():
                config[f"skills/{skill_path.name}"] = skill_path.read_text(encoding="utf-8")
    memory_path = config_dir / "memory.jsonl"
    if memory_path.is_file():
        config["memory.jsonl"] = memory_path.read_text(encoding="utf-8")

    payload = {
        "split": "dev",
        "cards": cards,
        "config": config,
    }
    return [
        {
            "role": "system",
            "content": "Analyze dev failure clusters and propose one minimal config improvement as JSON.",
        },
        {
            "role": "user",
            "content": json.dumps(payload, ensure_ascii=False),
        },
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    import shutil
    from harness.contracts import atomic_text

    base_dir = Path(base_dir)
    out_dir = Path(out_dir)
    if out_dir.exists():
        raise ValueError("Thư mục ứng viên đã tồn tại")
    if not proposal.content or not proposal.content.strip():
        raise ValueError("Nội dung đề xuất rỗng")

    shutil.copytree(base_dir, out_dir)
    try:
        target = out_dir / proposal.target_file
        if proposal.change_type == "edit_prompt":
            before = target.read_text(encoding="utf-8") if target.is_file() else ""
            after = proposal.content
            if after.replace("\r\n", "\n") == before.replace("\r\n", "\n"):
                raise ValueError("Thay đổi rỗng")
            atomic_text(target, after)
        elif proposal.change_type == "add_skill":
            if target.exists():
                raise ValueError("Tệp skill đã tồn tại")
            before = ""
            after = proposal.content
            atomic_text(target, after)
        elif proposal.change_type == "add_memory":
            before = target.read_text(encoding="utf-8") if target.is_file() else ""
            new_lines = proposal.content.strip()
            prefix = before.rstrip("\r\n") + "\n" if before.strip() else ""
            after = prefix + new_lines + "\n"
            if after.replace("\r\n", "\n") == before.replace("\r\n", "\n"):
                raise ValueError("Thay đổi rỗng")
            atomic_text(target, after)
        else:
            raise ValueError(f"change_type không hợp lệ: {proposal.change_type}")

        write_candidate_record(out_dir, proposal, before, after)
    except Exception:
        if out_dir.exists():
            shutil.rmtree(out_dir)
        raise
    return out_dir
