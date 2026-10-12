"""Check observable preservation, classification and package failure behavior."""

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "transcript.py"
spec = importlib.util.spec_from_file_location("transcript", SCRIPT)
t = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = t
spec.loader.exec_module(t)

SHARE = """# 演示任务

> 修改电机驱动，保留已存在的改动。

<details><summary>5 previous messages</summary>

> 会话报告主体完成。
>
> <details><summary>Created a file, ran a command</summary>
>
> <details><summary>Explored a file</summary>
>
> - Read `src/motor.c`
>
> </details>
>
> - Wrote `src/motor.c` (+3 -0)
> - Ran `python check.py`
>
> </details>
>
> 用户在这里说了一句，导出没有给出说话人边界。
>
> Plan
>
> # 下一个阶段
>
> 先做异常注入，再做硬件验收。
</details>

主机测试报告通过，硬件尚未验证。

> 这只是答复中的引用，不是新用户请求。

这段仍是同一答复。
"""


def summary(events):
    return {"schema_version": "1.0", "sections": {
        key: ([{"text": "历史会话的目标或状态。", "refs": [events[0]["id"]], "basis": "unknown"}]
              if key in ("objective", "current_state") else []) for key in t.SECTIONS}}


class ParsingTests(unittest.TestCase):
    def parse(self, source, profile="auto"):
        events, report = t.Parser(source, profile).parse()
        t.validate_events(events, source)
        self.assertEqual("".join(e["raw"] for e in events), source)
        return events, report

    def test_real_share_layout_and_nested_activity(self):
        events, report = self.parse(SHARE)
        self.assertEqual(report["parser_format"], "codex-share")
        activities = [e for e in events if e["type"] == "activity"]
        self.assertEqual(len(activities), 1)
        self.assertIn("Explored a file", activities[0]["content"])
        self.assertEqual(sum("- Wrote" in e["raw"] for e in events), 1)

    def test_unknown_history_roles_are_not_alternated(self):
        events, _ = self.parse(SHARE)
        fragments = [e for e in events if e["kind"] == "history_fragment"]
        self.assertTrue(fragments)
        self.assertTrue(all(e["role"] == "unknown" for e in fragments))
        self.assertTrue(any("用户在这里" in e["content"] for e in fragments))

    def test_visible_user_and_assistant_roles_have_layout_basis(self):
        events, _ = self.parse(SHARE)
        user = next(e for e in events if e["role"] == "user")
        self.assertEqual(user["role_basis"], "export_layout")
        self.assertIn("修改电机驱动", user["content"])
        last = events[-1]
        self.assertEqual(last["role"], "assistant")
        quote = next(e for e in events if e["kind"] == "unattributed_quote")
        self.assertEqual(quote["role"], "unknown")
        self.assertIn("> 这只是答复中的引用", quote["content"])

    def test_user_quote_without_history_is_not_guessed_as_assistant(self):
        source = SHARE + "\n> 我刚修复好了，请再审查。\n\n收到，先检查。\n"
        events, report = self.parse(source)
        event = next(e for e in events if "我刚修复好了" in e["content"])
        self.assertEqual(event["role"], "unknown")
        self.assertIn("unattributed_root_quotes", [w["code"] for w in report["warnings"]])

    def test_quote_inside_root_fence_is_not_split(self):
        source = SHARE + "\n```markdown\n> 这是代码样例\n```\n"
        events, _ = self.parse(source)
        event = next(e for e in events if "这是代码样例" in e["content"])
        self.assertEqual(event["role"], "assistant")

    def test_plan_marker_preserves_body_without_inferring_completion(self):
        events, _ = self.parse(SHARE)
        plan = next(e for e in events if e["type"] == "plan")
        self.assertIn("先做异常注入", plan["content"])
        self.assertEqual(plan["role_basis"], "export_layout")

    def test_fenced_html_does_not_create_activity(self):
        source = SHARE.replace("> 会话报告主体完成。", "> ```html\n> <details><summary>Ran 99 commands</summary>\n> </details>\n> ```\n> 会话报告主体完成。")
        events, _ = self.parse(source)
        self.assertEqual(sum(e["kind"] == "activity_details" for e in events), 1)

    def test_multiline_command_cannot_close_history(self):
        source = SHARE.replace("> - Ran `python check.py`", "> - Ran ``@'\n> </details>\n> <details><summary>Ran 99 commands</summary>\n> '@ | python -``")
        events, report = self.parse(source)
        self.assertEqual(sum(e["kind"] == "activity_details" for e in events), 1)
        self.assertNotIn("unclosed_details", [w["code"] for w in report["warnings"]])

    def test_indented_code_is_not_a_role_boundary(self):
        events, _ = self.parse("## User\n任务\n## Assistant\n    ## User\n    不要拆分\n")
        self.assertEqual(len(events), 2)

    def test_fenced_fake_role_heading_is_preserved(self):
        source = "## User\n任务\n## Assistant\n````md\n## User\n```\n````\n正文\n"
        events, _ = self.parse(source)
        self.assertEqual(len(events), 2)
        self.assertIn("## User", events[-1]["content"])

    def test_non_role_headings_remain_message_content(self):
        events, _ = self.parse("## User\n任务\n## Assistant\n## 验证\n只有静态检查\n")
        self.assertEqual(len(events), 2)
        self.assertIn("## 验证", events[-1]["content"])

    def test_unknown_document_is_not_claimed_as_conversation(self):
        events, report = self.parse("# 随手笔记\n\n> 引用文本\n正文\n")
        self.assertEqual(report["parser_format"], "raw")
        self.assertEqual(events[0]["role"], "unknown")
        self.assertEqual(events[0]["type"], "raw")

    def test_missing_close_is_preserved_with_warning(self):
        source = SHARE.replace("</details>\n\n主机测试", "\n主机测试")
        events, report = self.parse(source)
        self.assertIn("unclosed_details", [w["code"] for w in report["warnings"]])
        self.assertTrue(any(e["kind"] == "unclosed_details" for e in events))

    def test_unmatched_close_is_preserved_with_warning(self):
        _, report = self.parse(SHARE + "</details>\n")
        self.assertIn("unmatched_details_close", [w["code"] for w in report["warnings"]])

    def test_unknown_details_are_raw(self):
        source = SHARE.replace("Created a file, ran a command", "Custom unknown detail")
        events, report = self.parse(source)
        self.assertTrue(any(e["kind"] == "unknown_details" for e in events))
        self.assertIn("unknown_details_summary", [w["code"] for w in report["warnings"]])

    def test_empty_input_fails(self):
        with self.assertRaises(ValueError):
            t.Parser(" \n\t\n")

    def test_crlf_unicode_and_missing_final_newline(self):
        self.parse(SHARE.replace("\n", "\r\n").rstrip("\r\n") + "🙂")


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.input = self.root / "中文 路径.md"
        self.input.write_bytes(SHARE.encode("utf-8"))
        self.out = self.root / "handoff"

    def convert(self):
        return t.convert(self.input, self.out)

    def test_default_handoff_is_explicitly_incomplete(self):
        self.convert()
        result = t.validate_package(self.out)
        self.assertEqual(result["handoff_status"], "awaiting_agent_summary")
        self.assertIn("awaiting_agent_summary", (self.out / "HANDOFF.md").read_text(encoding="utf-8"))
        self.assertFalse((self.out / "handoff.json").exists())

    def test_source_utf8_bom_is_byte_identical(self):
        self.input.write_bytes(SHARE.encode("utf-8-sig"))
        self.convert()
        self.assertEqual(self.input.read_bytes(), (self.out / "source.md").read_bytes())
        t.validate_package(self.out)

    def test_source_utf16_is_byte_identical(self):
        self.input.write_bytes(SHARE.encode("utf-16"))
        self.convert()
        self.assertEqual(self.input.read_bytes(), (self.out / "source.md").read_bytes())
        t.validate_package(self.out)

    def test_repeat_conversion_is_deterministic(self):
        self.convert()
        second = self.root / "second"
        t.convert(self.input, second)
        for name in ("source.md", "conversation.jsonl", "manifest.json", "HANDOFF.md"):
            self.assertEqual((self.out / name).read_bytes(), (second / name).read_bytes())

    def test_existing_output_is_never_overwritten(self):
        self.out.mkdir()
        sentinel = self.out / "existing.txt"
        sentinel.write_bytes(b"user-owned")
        with self.assertRaises(FileExistsError):
            self.convert()
        self.assertEqual(sentinel.read_bytes(), b"user-owned")
        self.assertEqual(len(list(self.out.iterdir())), 1)

    def test_bad_encoding_fails_without_partial_output(self):
        self.input.write_bytes(b"\x81\x82\xfe")
        with self.assertRaises(UnicodeError):
            self.convert()
        self.assertFalse(self.out.exists())

    def test_source_tampering_is_detected(self):
        self.convert()
        (self.out / "source.md").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            t.validate_package(self.out)

    def test_normalized_content_tampering_is_detected_even_when_raw_is_intact(self):
        self.convert()
        path = self.out / "conversation.jsonl"
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        events[1]["content"] = "伪造的新请求"
        path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Derived events"):
            t.validate_package(self.out)

    def test_event_sequence_and_line_tampering_is_detected(self):
        self.convert()
        _, events, text = t.read_package(self.out)
        events[0]["sequence"] = 3
        with self.assertRaises(ValueError):
            t.validate_events(events, text)
        events[0]["sequence"] = 1
        events[0]["source_lines"] = [2, 4]
        with self.assertRaises(ValueError):
            t.validate_events(events, text)

    def test_invalid_refs_cannot_mutate_existing_package(self):
        self.convert()
        _, events, _ = t.read_package(self.out)
        data = summary(events)
        data["sections"]["current_state"][0]["refs"] = ["e999999"]
        path = self.root / "summary.json"
        path.write_text(t.json_text(data), encoding="utf-8")
        before = {p.name: p.read_bytes() for p in self.out.iterdir()}
        with self.assertRaises(ValueError):
            t.render(self.out, path)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.out.iterdir()})

    def test_rendered_handoff_cites_real_lines(self):
        self.convert()
        _, events, _ = t.read_package(self.out)
        path = self.root / "summary.json"
        path.write_text(t.json_text(summary(events)), encoding="utf-8")
        result = t.render(self.out, path)
        self.assertEqual(result["handoff_status"], "complete")
        self.assertIn("e000001", (self.out / "HANDOFF.md").read_text(encoding="utf-8"))
        self.assertIn("L1", (self.out / "HANDOFF.md").read_text(encoding="utf-8"))

    def test_modified_handoff_is_detected(self):
        self.convert()
        _, events, _ = t.read_package(self.out)
        path = self.root / "summary.json"
        path.write_text(t.json_text(summary(events)), encoding="utf-8")
        t.render(self.out, path)
        with (self.out / "HANDOFF.md").open("a", encoding="utf-8") as stream:
            stream.write("无来源的声明\n")
        with self.assertRaises(ValueError):
            t.validate_package(self.out)

    def test_pagination_preserves_all_full_content(self):
        self.convert()
        _, events, _ = t.read_package(self.out)
        parts = {e["id"]: [] for e in events}
        cursor = {"sequence": 1, "offset": 0}
        for _ in range(300):
            page = t.read_events(self.out, cursor["sequence"], cursor["offset"], 23, "full")
            for e in page["events"]:
                parts[e["id"]].append(e["content"])
            cursor = page["next_cursor"]
            if cursor is None:
                break
        self.assertIsNone(cursor)
        for event in events:
            self.assertEqual("".join(parts[event["id"]]), event["content"])

    def test_abbreviated_activity_is_explicit(self):
        self.convert()
        page = t.read_events(self.out, 1, 0, 5000, "semantic")
        activity = next(e for e in page["events"] if e["type"] == "activity")
        self.assertTrue(activity["activity_body_omitted"])
        self.assertNotIn("python check.py", activity["content"])
        full = t.read_events(self.out, activity["sequence"], 0, 5000, "full")
        self.assertIn("python check.py", full["events"][0]["content"])

    def test_invalid_cursor_fails(self):
        self.convert()
        with self.assertRaises(ValueError):
            t.read_events(self.out, 1, 100000, 10, "full")


if __name__ == "__main__":
    unittest.main()
