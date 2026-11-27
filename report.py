"""Human-readable markdown of an analysis (adapter-independent)."""
from __future__ import annotations


def ts(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def _transcript_lines(data: dict, *, markdown: bool) -> list[str]:
    rows = []
    for u in data.get("utterances") or []:
        speaker = f"{u['speaker']}:"
        if markdown:
            speaker = f"**{speaker}**"
        flag = " ⚠" if u.get("confidence") == "low" else ""
        rows.append((u["start"], f"[{ts(u['start'])}] {speaker}{flag} {u['text']}"))
    for a, b in data.get("gaps") or []:
        note = f"not transcribed (blocked by the AI content filter) until {ts(b)}"
        if markdown:
            note = f"_{note}_"
        rows.append((a, f"[{ts(a)}] ⛔ {note}"))
    return [line for _, line in sorted(rows, key=lambda row: row[0])]


def render_transcript(data: dict) -> str:
    """Render all timestamped speech and gaps as plain text."""
    return "".join(f"{line}\n" for line in _transcript_lines(data, markdown=False))


def render_markdown(stem: str, data: dict) -> str:
    ai = data.get("ai") or {}
    label = " ".join(x for x in (ai.get("adapter"), ai.get("model")) if x) or "AI"
    gaps = data.get("gaps") or []
    lines = [f"# {stem} ({label})", ""]
    if gaps:
        lines += ["> ⛔ The AI's content filter refused these stretches; they are NOT transcribed and "
                  "not analyzed: " + ", ".join(f"{ts(a)}–{ts(b)}" for a, b in gaps), ""]
    if data.get("summary"):
        lines += ["## Summary", "", data["summary"], ""]
    lines += ["## Decisions", ""]
    for d in data.get("decisions", []) or ["(none)"]:
        if isinstance(d, str):
            lines.append(f"- {d}")
            continue
        by = f" _({d['made_by']})_" if d.get("made_by") else ""
        lines.append(f"- {d['decision']}{by}")
        if d.get("evidence_quote"):
            lines.append(f"  > {d['evidence_quote']}")
    lines += ["", "## Tasks", ""]
    for t in data.get("tasks", []) or []:
        dl = f", deadline: {t['deadline']}" if t.get("deadline") else ""
        flag = " ⚠ low confidence" if t.get("confidence") == "low" else ""
        lines.append(f"- [ ] **{t['title']}** — {t['assignee']}{dl}{flag}")
        if t.get("description"):
            lines.append(f"  {t['description']}")
        if t.get("evidence_quote"):
            lines.append(f"  > {t['evidence_quote']}")
    if not data.get("tasks"):
        lines.append("(none)")
    if data.get("open_questions"):
        lines += ["", "## Open questions", ""] + [f"- {q}" for q in data["open_questions"]]
    plan = data.get("plan") or {}
    if data.get("agenda_review"):
        texts = {p["n"]: p["text"] for p in plan.get("agenda") or []}
        lines += ["", "## Agenda review", ""]
        for r in data["agenda_review"]:
            note = " _(downgraded: no matching quote)_" if r.get("downgraded") else ""
            lines.append(f"- **{r['status']}** — {texts.get(r['n'], r['n'])}{note}")
            for k in ("outcome", "evidence_quote"):
                if r.get(k):
                    lines.append(f"  {'>' if k == 'evidence_quote' else ' '} {r[k]}")
        if data.get("unplanned"):
            lines += ["", "Discussed but not planned: " + "; ".join(data["unplanned"])]
    if data.get("task_followup"):
        titles = {t["n"]: t["title"] for t in plan.get("tasks") or []}
        lines += ["", f"## Follow-up on tasks from {plan.get('previous', 'the previous meeting')}", ""]
        for r in data["task_followup"]:
            lines.append(f"- **{r['status']}** — {titles.get(r['n'], r['n'])}" + (f": {r['note']}" if r.get("note") else ""))
        for d in data.get("decisions_revisited") or []:
            lines.append(f"- decision revisited: {d.get('decision')} → {d.get('change', '')}")
    if data.get("follow_up_message"):
        lines += ["", "## Follow-up message", "", data["follow_up_message"]]
    lines += ["", "## Transcript", ""]
    lines += _transcript_lines(data, markdown=True)
    return "\n".join(lines) + "\n"
