#!/usr/bin/env python3
"""Lossless Codex Markdown conversion and evidence-linked handoff helpers.

Python 3.10+, standard library only. This program never executes transcript text.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
import hashlib
import html
import json
from pathlib import Path
import re
import sys
import tempfile

VERSION = "1.0"
TYPES = {"message", "plan", "reasoning", "activity", "raw"}
ROLES = {"user", "assistant", "unknown"}
SECTIONS = {
    "objective": "目标与任务范围",
    "constraints": "必须保留的约束",
    "current_state": "最新状态",
    "completed": "已完成工作",
    "decisions": "关键决定",
    "files": "文件与开发入口",
    "verification": "验证记录与证据边界",
    "pending": "未完成事项",
    "blockers": "阻塞与待确认",
    "next_steps": "接手后的下一步",
    "superseded": "已被替代的结论",
}
BASIS = {"user_statement", "assistant_claim", "activity_record", "inference", "unknown"}
BASIS_LABELS = {
    "user_statement": "用户原述",
    "assistant_claim": "Agent 报告",
    "activity_record": "导出活动记录",
    "inference": "推断",
    "unknown": "来源角色未明确",
}
HEADINGS = {
    "user": ("message", "user"), "用户": ("message", "user"),
    "assistant": ("message", "assistant"), "助手": ("message", "assistant"),
    "plan": ("plan", "assistant"), "计划": ("plan", "assistant"),
    "reasoning": ("reasoning", "assistant"), "activity": ("activity", "unknown"),
}
MARKERS = {
    "Plan": "plan", "Reasoning": "reasoning", "User context": "activity",
    "Generated image": "activity", "Viewed an image": "activity",
    "Context compaction": "activity", "Tool call": "activity", "MCP tool call": "activity",
}
OPEN = re.compile(r"^<details(?:\s+[^>]*)?>\s*<summary(?:\s+[^>]*)?>(.*?)</summary>\s*$", re.I)
CLOSE = re.compile(r"^</details>\s*$", re.I)
HISTORY = re.compile(r"^\d+\s+previous\s+messages?$", re.I)
ACTIVITY = re.compile(r"^(Ran|Called|Created|Edited|Explored|Searched|Viewed|Read|Wrote)\b", re.I)
FENCE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
COMMAND = re.compile(r"^[ ]{0,3}[-*+]\s+(?:Ran|Wrote|Read)\s+(`+)")


def decode_source(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig"), "utf-8-sig"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16"), "utf-16"
    return data.decode("utf-8"), "utf-8"


def json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n"


def load_json(path: Path) -> object:
    def reject(value: str) -> None:
        raise ValueError(f"Non-finite JSON value: {value}")
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject)


def write_text(path: Path, text: str) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        stream.write(text)


def remove_quotes(line: str, limit: int = 999) -> tuple[str, int]:
    depth = 0
    while depth < limit:
        match = re.match(r"^[ ]{0,3}>[ ]?", line)
        if not match:
            break
        line = line[match.end():]
        depth += 1
    return line, depth


@dataclass
class View:
    text: str
    quote_depth: int
    protected: bool


@dataclass
class Node:
    start: int
    summary: str
    quote_depth: int
    end: int | None = None
    children: list[Node] = field(default_factory=list)


def scan(lines: list[str]) -> tuple[list[View], list[Node], list[dict]]:
    views: list[View] = []
    roots: list[Node] = []
    stack: list[Node] = []
    warnings: list[dict] = []
    fence: tuple[str, int, int, int] | None = None
    inline: tuple[int, int] | None = None
    for number, line in enumerate(lines):
        text, depth = remove_quotes(line)
        text = text.rstrip("\r\n")
        protected = False
        match = FENCE.match(text)
        if fence:
            protected = True
            if (match and match[1][0] == fence[0] and len(match[1]) >= fence[1]
                    and depth == fence[2] and not match[2].strip()):
                fence = None
        elif inline:
            protected = True
            if re.search(r"(?<!`)`{" + str(inline[0]) + r"}(?!`)", text):
                inline = None
        elif match and not (match[1][0] == "`" and "`" in match[2]):
            protected = True
            fence = (match[1][0], len(match[1]), depth, number)
        else:
            command = COMMAND.match(text)
            if command:
                count = len(command[1])
                if not re.search(r"(?<!`)`{" + str(count) + r"}(?!`)", text[command.end():]):
                    inline = (count, number)
                protected = True
            elif text.startswith(("    ", "\t")):
                protected = True
        view = View(text, depth, protected)
        views.append(view)
        if protected:
            continue
        opening = OPEN.fullmatch(text)
        if opening:
            summary = html.unescape(re.sub(r"<[^>]+>", "", opening[1]))
            node = Node(number, summary, depth)
            (stack[-1].children if stack else roots).append(node)
            stack.append(node)
        elif CLOSE.fullmatch(text):
            if not stack:
                warnings.append({"code": "unmatched_details_close", "source_lines": [number + 1, number + 1]})
            else:
                node = stack.pop()
                node.end = number
                if node.quote_depth != depth:
                    warnings.append({"code": "details_quote_depth_mismatch", "source_lines": [node.start + 1, number + 1]})
    for node in stack:
        warnings.append({"code": "unclosed_details", "source_lines": [node.start + 1, len(lines)]})
    if fence:
        warnings.append({"code": "unclosed_code_fence", "source_lines": [fence[3] + 1, len(lines)]})
    if inline:
        warnings.append({"code": "unclosed_command_span", "source_lines": [inline[1] + 1, len(lines)]})
    return views, roots, warnings


class Parser:
    def __init__(self, text: str, profile: str = "auto"):
        self.text = text
        self.lines = text.splitlines(keepends=True)
        if not self.lines or not text.strip():
            raise ValueError("Input is empty or whitespace only.")
        self.views, self.roots, self.warnings = scan(self.lines)
        self.events: list[dict] = []
        explicit = any(self.heading(i) for i in range(len(self.lines)))
        shared = any(HISTORY.fullmatch(node.summary) and node.quote_depth == 0 for node in self.roots)
        self.profile = ("codex-share" if shared else "role-headings" if explicit else "raw") if profile == "auto" else profile
        if self.profile == "codex-share" and not shared:
            self.warnings.append({"code": "share_layout_not_detected"})

    def heading(self, index: int) -> tuple[str, str] | None:
        view = self.views[index]
        if view.protected or view.quote_depth:
            return None
        match = re.fullmatch(r"[ ]{0,3}##[ \t]+(.+?)[ \t]*", view.text)
        return HEADINGS.get(match[1].casefold()) if match else None

    def emit(self, start: int, end: int, kind: str, event_type: str = "raw", role: str = "unknown",
             strip_depth: int = 0, body_start: int | None = None, body_end: int | None = None,
             label: str | None = None, group: str | None = None, role_basis: str = "unavailable") -> str | None:
        if start >= end:
            return None
        raw = "".join(self.lines[start:end])
        a = start if body_start is None else body_start
        b = end if body_end is None else body_end
        content = "".join(remove_quotes(line, strip_depth)[0] for line in self.lines[a:b]).strip("\r\n")
        sequence = len(self.events) + 1
        event = {
            "schema_version": VERSION, "id": f"e{sequence:06d}", "sequence": sequence,
            "type": event_type, "role": role, "role_basis": role_basis, "source": "codex",
            "kind": kind, "content": content, "raw": raw, "source_lines": [start + 1, end],
        }
        if label is not None:
            event["label"] = label
        if group is not None:
            event["context_group"] = group
        self.events.append(event)
        return event["id"]

    def text_block(self, start: int, end: int, role: str = "unknown", history: bool = False,
                   group: str | None = None) -> None:
        if start >= end:
            return
        if not any(self.views[i].text.strip() for i in range(start, end)):
            self.emit(start, end, "spacing", group=group)
            return
        if not history:
            self.emit(start, end, "message_body", "message", role,
                      strip_depth=1 if role == "user" else 0, group=group,
                      role_basis="export_layout" if role != "unknown" else "unavailable")
            return
        markers = [i for i in range(start, end) if not self.views[i].protected and
                   self.views[i].text in MARKERS and self.views[i].quote_depth == 1]
        cursor = start
        for position, index in enumerate(markers):
            if cursor < index:
                self.text_block(cursor, index, history=True, group=group)
            stop = markers[position + 1] if position + 1 < len(markers) else end
            marker = self.views[index].text
            event_type = MARKERS[marker]
            known = event_type in {"plan", "reasoning"}
            self.emit(index, stop, "export_marker", event_type, "assistant" if known else "unknown",
                      strip_depth=1, body_start=index + 1, label=marker, group=group,
                      role_basis="export_layout" if known else "unavailable")
            cursor = stop
        if cursor < end:
            self.emit(cursor, end, "history_fragment", "message", strip_depth=1, group=group)

    def root_text(self, start: int, end: int, role: str, before_history: bool) -> None:
        # A root quote immediately before a history container is the visible user turn.
        # Root quotes inside an assistant answer remain part of that answer.
        last = end - 1
        while last >= start and not self.views[last].text.strip():
            last -= 1
        if before_history and last >= start and self.views[last].quote_depth == 1:
            quote_start = last
            while quote_start > start and (self.views[quote_start - 1].quote_depth >= 1 or
                                          not self.views[quote_start - 1].text.strip()):
                quote_start -= 1
            self.root_fragments(start, quote_start, role)
            self.text_block(quote_start, end, "user")
        else:
            self.root_fragments(start, end, role)

    def root_fragments(self, start: int, end: int, role: str) -> None:
        # An unattributed root quote can be a user turn or an assistant's quotation.
        # Preserve that ambiguity instead of merging it into a known assistant role.
        cursor = start
        quote_start = None
        for index in range(start, end):
            view = self.views[index]
            if quote_start is None:
                if view.quote_depth and not view.protected:
                    self.text_block(cursor, index, role)
                    quote_start = index
            elif not view.quote_depth and view.text.strip():
                self.emit(quote_start, index, "unattributed_quote", "message")
                cursor = index
                quote_start = None
        if quote_start is None:
            self.text_block(cursor, end, role)
        else:
            self.emit(quote_start, end, "unattributed_quote", "message")

    def walk(self, start: int, end: int, nodes: list[Node], history: bool = False,
             group: str | None = None) -> None:
        cursor = start
        root_role = "unknown"
        for node in nodes:
            if node.start < start or node.start >= end:
                continue
            is_history = bool(HISTORY.fullmatch(node.summary)) and node.quote_depth == 0
            if history:
                self.text_block(cursor, node.start, history=True, group=group)
            else:
                self.root_text(cursor, node.start, root_role, is_history)
            if node.end is None or node.end >= end:
                self.emit(node.start, end, "unclosed_details", strip_depth=1 if history else 0, label=node.summary, group=group)
                return
            if is_history:
                history_id = self.emit(node.start, node.start + 1, "history_open", label=node.summary)
                self.walk(node.start + 1, node.end, node.children, history=True, group=history_id)
                self.emit(node.end, node.end + 1, "history_close", group=history_id)
                root_role = "assistant"
            elif ACTIVITY.match(node.summary):
                self.emit(node.start, node.end + 1, "activity_details", "activity",
                          strip_depth=1 if history else node.quote_depth, body_start=node.start + 1,
                          body_end=node.end, label=node.summary, group=group)
            else:
                self.emit(node.start, node.end + 1, "unknown_details", strip_depth=1 if history else 0,
                          label=node.summary, group=group)
                self.warnings.append({"code": "unknown_details_summary", "source_lines": [node.start + 1, node.end + 1]})
            cursor = node.end + 1
        if history:
            self.text_block(cursor, end, history=True, group=group)
        else:
            self.root_text(cursor, end, root_role, False)

    def parse(self) -> tuple[list[dict], dict]:
        if self.profile == "raw":
            self.emit(0, len(self.lines), "unrecognized_document")
            self.warnings.append({"code": "unrecognized_format"})
        elif self.profile == "role-headings":
            starts = [(i, self.heading(i)) for i in range(len(self.lines)) if self.heading(i)]
            if not starts:
                self.emit(0, len(self.lines), "unrecognized_document")
                self.warnings.append({"code": "role_headings_not_detected"})
            else:
                self.emit(0, starts[0][0], "document_preamble")
                for j, (start, spec) in enumerate(starts):
                    stop = starts[j + 1][0] if j + 1 < len(starts) else len(self.lines)
                    event_type, role = spec
                    self.emit(start, stop, "role_section", event_type, role, body_start=start + 1,
                              role_basis="explicit_heading" if role != "unknown" else "unavailable")
        else:
            start = 0
            first = next((i for i, view in enumerate(self.views) if view.text.strip()), 0)
            if not self.views[first].protected and re.match(r"^#\s+", self.views[first].text):
                self.emit(0, first + 1, "document_title", label=self.views[first].text[2:])
                start = first + 1
            self.walk(start, len(self.lines), self.roots)
            if any(event["kind"] == "history_open" for event in self.events):
                self.warnings.append({"code": "history_message_roles_not_exported",
                                      "message": "Quoted history fragments may contain multiple original messages; do not infer alternating roles or message counts."})
            if any(event["kind"] == "unattributed_quote" for event in self.events):
                self.warnings.append({"code": "unattributed_root_quotes",
                                      "message": "Some root quotes have no reliable role marker; they may be user turns or quotations within answers."})
        if "".join(event["raw"] for event in self.events) != self.text:
            raise ValueError("Internal error: reconstruction differs from input.")
        report = {"schema_version": VERSION, "parser_format": self.profile, "line_count": len(self.lines),
                  "event_count": len(self.events), "event_types": dict(Counter(e["type"] for e in self.events)),
                  "roles": dict(Counter(e["role"] for e in self.events)), "warnings": self.warnings}
        return self.events, report


def validate_events(events: list[dict], text: str) -> None:
    line = 1
    known: dict[str, dict] = {}
    allowed = {"schema_version", "id", "sequence", "type", "role", "role_basis", "source", "kind",
               "content", "raw", "source_lines", "label", "context_group"}
    required = allowed - {"label", "context_group"}
    for sequence, event in enumerate(events, 1):
        if not isinstance(event, dict) or not required <= event.keys() or event.keys() - allowed:
            raise ValueError(f"Invalid event fields at sequence {sequence}.")
        if (type(event["sequence"]) is not int or event["sequence"] != sequence or
                event["id"] != f"e{sequence:06d}" or event["schema_version"] != VERSION or event["source"] != "codex"):
            raise ValueError(f"Invalid event identity at sequence {sequence}.")
        if event["type"] not in TYPES or event["role"] not in ROLES:
            raise ValueError(f"Invalid type or role at sequence {sequence}.")
        if event["role_basis"] not in {"unavailable", "explicit_heading", "export_layout"}:
            raise ValueError(f"Invalid role basis at sequence {sequence}.")
        if any(not isinstance(event[key], str) for key in ("content", "raw", "kind")) or not event["raw"]:
            raise ValueError(f"Invalid text at sequence {sequence}.")
        if "label" in event and not isinstance(event["label"], str):
            raise ValueError("Event label must be text.")
        count = len(event["raw"].splitlines(keepends=True))
        span = event["source_lines"]
        if (not isinstance(span, list) or len(span) != 2 or any(type(n) is not int for n in span)
                or span != [line, line + count - 1]):
            raise ValueError(f"Non-contiguous source lines at sequence {sequence}.")
        group = event.get("context_group")
        if group is not None and (group not in known or known[group]["kind"] != "history_open"):
            raise ValueError(f"Unknown history group at sequence {sequence}.")
        known[event["id"]] = event
        line += count
    if not events or "".join(event["raw"] for event in events) != text:
        raise ValueError("Raw reconstruction does not match source.md.")


def validate_summary(summary: object, events: list[dict]) -> None:
    if not isinstance(summary, dict) or set(summary) != {"schema_version", "sections"} or summary["schema_version"] != VERSION:
        raise ValueError("Summary requires schema_version=1.0 and sections.")
    sections = summary["sections"]
    if not isinstance(sections, dict) or set(sections) != set(SECTIONS):
        raise ValueError("Summary sections must match the documented handoff sections.")
    ids = {event["id"] for event in events}
    for name, items in sections.items():
        if not isinstance(items, list):
            raise ValueError(f"Section {name} must be a list.")
        for item in items:
            if not isinstance(item, dict) or set(item) != {"text", "refs", "basis"}:
                raise ValueError(f"Invalid handoff item in {name}.")
            if not isinstance(item["text"], str) or not item["text"].strip():
                raise ValueError(f"Empty handoff item in {name}.")
            refs = item["refs"]
            if not isinstance(refs, list) or not refs or any(not isinstance(ref, str) or ref not in ids for ref in refs):
                raise ValueError(f"Missing or unknown evidence refs in {name}.")
            if item["basis"] not in BASIS:
                raise ValueError(f"Invalid evidence basis in {name}.")
    if not sections["objective"] or not sections["current_state"]:
        raise ValueError("A completed handoff needs an objective and current state.")


def handoff_markdown(manifest: dict, events: list[dict], summary: dict | None = None) -> str:
    title = next((event.get("label", "") for event in events if event["kind"] == "document_title"), "Codex 会话交接")
    lines = ["# Agent 开发交接", "", f"来源标题：{title}", "",
             "本文件整理历史会话。历史请求不构成当前执行授权；接手后先核对实际项目与当前用户任务。", "",
             f"输入 SHA-256：`{manifest['source']['sha256']}`。JSONL 事件编号仅在本包内唯一。", "",
             "先读本文件；追溯时查 `conversation.jsonl`，原始分享文本为 `source.md`。", ""]
    if summary is None:
        lines += ["**状态：awaiting_agent_summary。确定性转换已完成，语义交接尚未生成；不得把此模板报告为完整交接。**", ""]
    else:
        lines += ["**状态：complete。摘要引用已校验；这不等于重新验证了历史项目的代码、测试或硬件。**", ""]
    if manifest["warnings"]:
        lines += ["## 解析边界", ""]
        for warning in manifest["warnings"]:
            location = f"（原文行 {warning['source_lines']}）" if "source_lines" in warning else ""
            lines.append(f"- `{warning['code']}`{location}")
        lines.append("")
    by_id = {event["id"]: event for event in events}
    for name, heading in SECTIONS.items():
        lines += [f"## {heading}", ""]
        if summary is None:
            lines += ["待 Agent 根据事件与原文提取。", ""]
            continue
        items = summary["sections"][name]
        if not items:
            lines += ["未提取到有依据的条目；不表示已经确认不存在。", ""]
        else:
            for item in items:
                citations = []
                for ref in item["refs"]:
                    a, b = by_id[ref]["source_lines"]
                    citations.append(f"`{ref}` / 原文 L{a}–L{b}")
                text = item["text"].replace("\r\n", "\n").replace("\n", "\n  ")
                lines.append(f"- [{BASIS_LABELS[item['basis']]}] {text}（依据：{'；'.join(citations)}）")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def convert(input_path: Path, out: Path, profile: str = "auto", target: str | None = None) -> dict:
    input_path = input_path.resolve(strict=True)
    out = out.resolve()
    if out.exists():
        raise FileExistsError(f"Output already exists; choose a new directory: {out}")
    data = input_path.read_bytes()
    text, encoding = decode_source(data)
    events, manifest = Parser(text, profile).parse()
    validate_events(events, text)
    manifest["source"] = {"filename": input_path.name, "sha256": hashlib.sha256(data).hexdigest(),
                          "bytes": len(data), "encoding": encoding}
    manifest["handoff_status"] = "awaiting_agent_summary"
    if target:
        manifest["target_agent"] = target
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".codex-handoff-", dir=out.parent) as temporary:
        package = Path(temporary) / "package"
        package.mkdir()
        (package / "source.md").write_bytes(data)
        write_text(package / "conversation.jsonl", "".join(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n" for event in events))
        write_text(package / "manifest.json", json_text(manifest))
        write_text(package / "HANDOFF.md", handoff_markdown(manifest, events))
        validate_package(package)
        package.rename(out)
    return manifest


def read_package(package: Path) -> tuple[dict, list[dict], str]:
    manifest = load_json(package / "manifest.json")
    if not isinstance(manifest, dict) or manifest.get("schema_version") != VERSION:
        raise ValueError("Unsupported manifest version.")
    data = (package / "source.md").read_bytes()
    text, encoding = decode_source(data)
    source = manifest.get("source", {})
    if (source.get("sha256") != hashlib.sha256(data).hexdigest() or source.get("bytes") != len(data)
            or source.get("encoding") != encoding):
        raise ValueError("Source bytes or metadata have changed.")
    events = []
    for line in (package / "conversation.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            raise ValueError("JSONL contains a blank line.")
        events.append(json.loads(line))
    validate_events(events, text)
    if (manifest.get("event_count") != len(events) or manifest.get("line_count") != len(text.splitlines())
            or manifest.get("event_types") != dict(Counter(event["type"] for event in events))
            or manifest.get("roles") != dict(Counter(event["role"] for event in events))):
        raise ValueError("Manifest counts disagree with transcript.")
    profile = manifest.get("parser_format")
    if profile not in {"codex-share", "role-headings", "raw"}:
        raise ValueError("Invalid parser format in manifest.")
    expected, report = Parser(text, profile).parse()
    if events != expected or manifest.get("warnings") != report["warnings"]:
        raise ValueError("Derived events or warnings disagree with source parsing.")
    return manifest, events, text


def validate_package(package: Path) -> dict:
    manifest, events, _ = read_package(package)
    if manifest.get("handoff_status") == "complete":
        summary = load_json(package / "handoff.json")
        validate_summary(summary, events)
        if (package / "HANDOFF.md").read_text(encoding="utf-8") != handoff_markdown(manifest, events, summary):
            raise ValueError("HANDOFF.md disagrees with its evidence-linked summary.")
    elif manifest.get("handoff_status") == "awaiting_agent_summary":
        if (package / "HANDOFF.md").read_text(encoding="utf-8") != handoff_markdown(manifest, events):
            raise ValueError("Pending handoff template changed; use render to complete it.")
    else:
        raise ValueError("Invalid handoff status.")
    return {"valid": True, "event_count": len(events), "raw_reconstruction": "exact",
            "source_sha256": manifest["source"]["sha256"], "handoff_status": manifest["handoff_status"]}


def render(package: Path, summary_path: Path) -> dict:
    manifest, events, _ = read_package(package)
    summary = load_json(summary_path)
    validate_summary(summary, events)
    # Validate before touching any package file. Re-rendering only changes derived handoff files.
    manifest["handoff_status"] = "complete"
    text = handoff_markdown(manifest, events, summary)
    write_text(package / "handoff.json", json_text(summary))
    write_text(package / "HANDOFF.md", text)
    write_text(package / "manifest.json", json_text(manifest))
    return validate_package(package)


def read_events(package: Path, start: int, offset: int, budget: int, view: str) -> dict:
    _, events, _ = read_package(package)
    if start < 1 or start > len(events) + 1 or offset < 0 or budget < 1:
        raise ValueError("Invalid cursor or max-chars.")
    selected = []
    remaining = budget
    next_cursor = None
    for event in events[start - 1:]:
        content = event["content"]
        if view == "semantic" and event["type"] == "activity" and event.get("label"):
            content = event["label"]
        if offset > len(content):
            raise ValueError("Offset exceeds event content length.")
        if not remaining:
            next_cursor = {"sequence": event["sequence"], "offset": offset}
            break
        piece = content[offset:offset + remaining]
        record = {key: event[key] for key in ("id", "sequence", "type", "role", "role_basis", "source_lines", "kind")}
        record.update({"content": piece, "content_offset": offset})
        if view == "semantic" and event["type"] == "activity" and event.get("label"):
            record["activity_body_omitted"] = True
        selected.append(record)
        remaining -= len(piece)
        if offset + len(piece) < len(content):
            next_cursor = {"sequence": event["sequence"], "offset": offset + len(piece)}
            break
        offset = 0
    return {"events": selected, "next_cursor": next_cursor, "view": view,
            "note": "semantic view abbreviates activity bodies; use full view on referenced activities for evidence."}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("convert", help="Preserve source and convert to JSONL; generate a pending handoff template.")
    command.add_argument("--input", type=Path, required=True)
    command.add_argument("--out", type=Path, required=True)
    command.add_argument("--format", choices=("auto", "codex-share", "role-headings", "raw"), default="auto")
    command.add_argument("--target-agent")
    command = commands.add_parser("validate", help="Check source hash, schema invariants, reconstruction and handoff refs.")
    command.add_argument("--package", type=Path, required=True)
    command = commands.add_parser("render", help="Validate Agent-authored summary and render a complete handoff.")
    command.add_argument("--package", type=Path, required=True)
    command.add_argument("--summary", type=Path, required=True)
    command = commands.add_parser("read-events", help="Page through normalized content without duplicating raw text.")
    command.add_argument("--package", type=Path, required=True)
    command.add_argument("--start", type=int, default=1)
    command.add_argument("--offset", type=int, default=0)
    command.add_argument("--max-chars", type=int, default=8000)
    command.add_argument("--view", choices=("semantic", "full"), default="semantic")
    args = parser.parse_args(argv)
    try:
        if args.command == "convert":
            result = convert(args.input, args.out, args.format, args.target_agent)
        elif args.command == "validate":
            result = validate_package(args.package)
        elif args.command == "render":
            result = render(args.package, args.summary)
        else:
            result = read_events(args.package, args.start, args.offset, args.max_chars, args.view)
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print(json_text(result), end="")
        return 0
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as error:
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8")
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
