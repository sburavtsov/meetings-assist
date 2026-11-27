import io
import json
from email import policy
from email.parser import BytesParser
from urllib.parse import parse_qs, urlsplit

import pytest

import settings
from adapters.tasks_yougile import YougileAdapter


def test_push_attaches_full_transcript_once_after_a_lost_response(monkeypatch):
    adapter = YougileAdapter(settings.S["tasks"])
    monkeypatch.setattr(adapter, "_resolve", lambda **_: "column")
    monkeypatch.setattr(adapter, "_user_ids", lambda: {})
    monkeypatch.setenv("YOUGILE_API_KEY", "test-key")

    cards, messages, files = {}, [], []

    def urlopen(request, *, timeout):
        path = urlsplit(request.full_url).path.removeprefix("/api-v2")
        if path == "/tasks":
            card = json.loads(request.data)
            result = cards.setdefault(card["idempotencyKey"], {"id": f"card-{len(cards)}", **card})
        elif path == "/upload-file":
            header = f"Content-Type: {request.get_header('Content-type')}\r\n\r\n".encode()
            upload = BytesParser(policy=policy.default).parsebytes(header + request.data)
            file, = upload.iter_parts()
            assert file.get_param("name", header="content-disposition") == "file"
            assert file.get_content_type() == "text/plain"
            files.append((file.get_filename(), file.get_payload(decode=True).decode("utf-8")))
            result = {"url": "/user-data/transcript.txt"}
        else:
            assert path == "/chats/card-0/messages"
            if request.get_method() == "GET":
                label, = parse_qs(urlsplit(request.full_url).query)["label"]
                result = {"content": [m for m in messages if m["label"] == label]}
            else:
                messages.append(json.loads(request.data))
                raise TimeoutError("message accepted but response lost")
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    stem = "Aragast-2026-11-27 12-00-00"
    analysis = {
        "summary": "Recap",
        "tasks": [{"title": "Action item", "assignee": "Alice"}],
        "utterances": [
            {"start": 15, "speaker": "Борис", "text": "До встречи", "confidence": "low"},
            {"start": 0, "speaker": "Алиса", "text": "Всем привет"},
        ],
        "gaps": [[5, 12]],
    }
    with pytest.raises(TimeoutError, match="response lost"):
        adapter.push(stem, analysis)
    assert adapter.push(stem, analysis) == {"column": "column", "created": ["card-0", "card-1"]}
    assert len(cards) == 2
    assert files == [(f"{stem}.transcript.txt", "[00:00:00] Алиса: Всем привет\n"
                      "[00:00:05] ⛔ not transcribed (blocked by the AI content filter) until 00:00:12\n"
                      "[00:00:15] Борис: ⚠ До встречи\n")]
    assert messages == [{"text": "/root/#file:/user-data/transcript.txt", "textHtml": "",
                         "label": "Full transcript (.txt)"}]
