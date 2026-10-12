# 输入格式与交接契约 v1.0

这是本 Skill 的通用事件契约，不是 Codex 原生 rollout 格式或任何平台的恢复/训练导入接口。JSONL 以 UTF-8 编码，一行一个 JSON 对象，事件按文档顺序排列，无空行。

## 实际支持的输入

**codex-share**：根级会话标题、引用形式的用户请求、`<details><summary>N previous messages</summary>` 历史容器、引用内嵌套的 Ran/Created/Edited/Called 等活动容器，以及容器结束后的可见答复。根级引用只有紧邻历史容器时才按分享布局认定为 user；其他根级引用不能可靠区分用户轮次与答复内引用，保留为 unknown 的 unattributed_quote 片段，保留引用符号。历史容器内部若没有明确标签，可能把多个原始消息保存为一个片段，角色为 unknown，不恢复被分享格式省略的消息边界。

活动容器中的嵌套详情完整存入同一活动，不重复复制。Markdown 代码围栏、缩进代码和导出 `- Ran` 多行反引号命令内的标题及 HTML 不作为边界。内嵌 Plan/Reasoning 标签只处理原文已有标签，不生成隐藏推理内容。

**role-headings**：根级精确 `## User`、`## Assistant`、`## Plan`、`## Reasoning`、`## Activity`；也接受 `## 用户`、`## 助手`、`## 计划`。代码区的同名标题不拆分。这种格式约定上述标题为消息边界，不适用于恰好把它们当普通章节的任意文档。

**raw**：无法识别、非会话文档或用户指定 `--format raw` 时，整份文本作为 raw 保存，角色 unknown。畸形/unclosed details、未知详情和未闭合代码通过清单警告暴露，未识别内容不丢弃。

接收 UTF-8、UTF-8 BOM、带 BOM 的 UTF-16。非 UTF-8 且无 BOM 的文件明确失败，不用替代字符悄悄损坏中文。`.txt` 粘贴附件按内容解析，与 `.md` 相同。

## 事件字段

| 字段 | 约定 |
| --- | --- |
| schema_version | 固定 `1.0` |
| id / sequence | `e000001` 起的文件内 ID 与从 1 开始的连续序号 |
| type | message / plan / reasoning / activity / raw |
| role | user / assistant / unknown |
| role_basis | explicit_heading / export_layout / unavailable；布局归属与明确角色标题区别保留 |
| source | 固定 codex，表示输入来源声明，不证明具体模型或运行时 |
| content | 去掉已识别的外层引用及容器/角色标签后的正文；代码、命令、链接仍是文本 |
| raw | 对应原始 Markdown 的精确字符片段，含换行及结构标记 |
| source_lines | 1-based 原文起止行，含两端；各事件连续覆盖全文 |
| kind | 解析片段类别，如 message_body / history_fragment / activity_details / history_open |
| label | 可选，原文已有摘要/标签，如 Ran 2 commands |
| context_group | 可选，所属历史容器的 opening 事件 ID |

source.md 保存原始字节（包括 BOM 和 CRLF）。JSONL 的 raw 拼接还原按原始编码解码后的文本，BOM 属于编码而不是正文。包内 ID 与来源哈希一起定位，跨文件不能仅凭 e000001 混合。完整字段的机器定义在 [conversation-event.schema.json](conversation-event.schema.json)。

## 交接包与阶段

转换阶段生成 `source.md`、`conversation.jsonl`、`manifest.json` 和标为 `awaiting_agent_summary` 的 `HANDOFF.md`。清单记录来源哈希、字节数、编码、解析格式、事件/角色计数及警告，不补造时间、模型、工具结果或仓库状态。

Agent 完成语义提炼后，`render` 保存 `handoff.json`，将清单标为 complete，并渲染可引用的 HANDOFF.md。complete 表示交接生成完成，不等于原项目全部完成或摘要的全部事实已独立复验。

CLI 的 convert/validate/read-events 使用 Python 标准库；JSON Schema 可供下游额外使用 jsonschema 等工具验证。原始输入不修改；输出目录已存在时拒绝写入；重新 render 仅修改包内派生交接文件。校验还会从 source.md 按记录的格式重新解析，比对标准化 content、角色和警告，避免仅 raw 不变而派生正文被改写。

## 摘要 JSON

```json
{
  "schema_version": "1.0",
  "sections": {
    "objective": [{"text": "继续开发串口驱动。", "refs": ["e000002"], "basis": "user_statement"}],
    "constraints": [],
    "current_state": [{"text": "会话报告主体实现完成，尚未提供硬件验收结果。", "refs": ["e000004"], "basis": "assistant_claim"}],
    "completed": [],
    "decisions": [],
    "files": [],
    "verification": [],
    "pending": [],
    "blockers": [],
    "next_steps": [],
    "superseded": []
  }
}
```

所有 section 键必须存在。目标和最新状态各至少一条，其余可为空；空列表表示没有提取到有依据条目，不表示项目不存在待办。每条必须有非空 text、非空 refs（现有事件 ID 列表）及 basis：user_statement / assistant_claim / activity_record / inference / unknown。上述例子中的编号需要替换为本包实际事件，不能直接复制。

建议采用“会话最后报告……”“历史日志被查验为……”“本轮转换未运行……”等能区分证据层级的表述。推断也需引用触发该建议的原文，并明确不是用户已授权执行的任务。

## 长会话读取

`read-events --view semantic` 去掉 raw 的重复内容，活动正文缩略为原文 summary/label，并在事件上标记 activity_body_omitted；其余正文按 max-chars 的字符预算分页。它不是 token 预算，也不限定 JSON 包装总长度。

输出中 next_cursor 非 null 时按 sequence/offset 继续；结束为 null。要查某个活动的命令及导出结果，用同一事件 sequence 加 `--view full`，从 offset=0 开始。更换视图时重新把 offset 设为 0，不能沿用另一种视图里的内容偏移。

摘要 refs 的自动校验只证明事件存在、可追溯。它不会证明自然语言推断正确、命令确实成功、路径仍有效或历史限制已变成当前授权。Agent 必须结合原文核对。
