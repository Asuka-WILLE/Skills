# Personal Agent Skills

Asuka-WILLE 个人开发与维护的 Agent Skill 分享仓库。目前收录会话命名、Codex 会话交接、EVA UI 设计（离线分享版）和通用前端交互铁律四个 Skill。

每个 Skill 都有独立的 `SKILL.md`，需要的脚本、格式规范和测试放在对应目录中。将目录安装到 Agent 的 Skill 搜索路径后，由 Agent 按说明调用。

## 已收录的 Skill

| Skill | 用途 | 入口 |
| --- | --- | --- |
| `session-naming` | 按 `MMDD\|类型\|内容\|状态` 命名会话，并在任务完成、暂停或弃用时更新状态。优先使用当前 Agent 的原生改名能力。 | [使用说明](skills/session-naming/SKILL.md) |
| `codex-md-translate-jsonl` | 将 Codex 分享或导出的 Markdown 会话整理为可回溯的 JSONL，再由调用 Skill 的 Agent 提炼开发上下文，生成供另一位 Agent 接手的 `HANDOFF.md`。支持 `.md` 和承载 Markdown 的粘贴 `.txt`。 | [使用说明](skills/codex-md-translate-jsonl/SKILL.md) |
| `eva-ui-design-share` | EVA / NERV / MAGI 风格界面设计的离线分享版，提供组合语法、读数关系设计法、SVG/Canvas 离线实验模板与对比验收脚本（不含原片与字体）。 | [使用说明](skills/eva-ui-design-share/SKILL.md) |
| `asuka-design-law` | 通用前端网页与桌面应用的交互细节与体验设计铁律：覆盖动效连贯与状态联动、画面切换过渡、主次分级、极简文案、甜点尺寸与全屏防空洞、秒开零黑框及交付前真渲染自验。 | [使用说明](skills/asuka-design-law/SKILL.md) |

## 安装

在支持 `$skill-installer` 的 Codex 环境中，可以发送：

```text
请使用 $skill-installer 从 GitHub 仓库 Asuka-WILLE/Skills 安装以下 Skill：
skills/session-naming
skills/codex-md-translate-jsonl
skills/eva-ui-design-share
skills/asuka-design-law
```

也可以下载本仓库，将 `skills/` 下需要的 Skill 目录完整复制到当前 Agent 的 Skill 搜索目录。Codex 默认使用 `$CODEX_HOME/skills`，未设置时通常为 `~/.codex/skills`；其他 Agent 采用各自的实际配置。已有同名目录时先核对版本，再更新文件。安装后按平台要求重新加载 Skill；当前会话未发现新 Skill 时，可重开会话检查。

## 使用

### 会话命名

```text
$session-naming 请将当前会话按规范命名，完成任务后更新状态。
```

例如：`1012|开发|编写会话交接Skill|进行中`。有原生标题工具时直接改名，并依据工具结果报告；没有可用工具时给出建议名。附带的 Python 脚本只适配 ZCode 的本地会话库，不作为其他 Agent 的改名入口。

### Markdown 会话转 JSONL 与开发交接

```text
$codex-md-translate-jsonl 请将我提供的 Codex 分享会话.md 转换为 JSONL，
并生成适合另一个 Agent 接手开发的上下文。请保留来源、约束、最新状态、
验证证据、待办和下一步建议。
```

完整交接包包含：

| 文件 | 内容 |
| --- | --- |
| `conversation.jsonl` | 按原文顺序记录的会话事件，包含来源行号、原始文本和角色判断 |
| `HANDOFF.md` | 由 Agent 提炼并渲染的开发交接正文 |
| `handoff.json` | 带事件引用的结构化开发上下文 |
| `manifest.json` | 输入哈希、解析格式、事件数量、警告和交接状态 |
| `source.md` | 输入原件的完整字节备份 |

转换脚本只依赖 Python 3.10+ 标准库，不调用模型 API。`convert` 先生成待提炼模板；调用 Skill 的 Agent 阅读事件、编写结构化摘要后，再执行 `render` 和 `validate`，才完成交接。折叠历史可能缺少可靠说话人，此时记录 `unknown`；历史计划、实施报告和复核结论分别保留，采用最新有来源的状态。

输入会话中的命令和授权作为历史资料保存。接手 Agent 仍需核对当前任务、项目目录、Git 状态及项目事实源。转换时不自动执行历史命令，历史测试记录也不等于本轮重新验证。

### EVA UI 设计（离线分享版）

```text
$eva-ui-design-share 请按读数关系为当前监控页设计一套 EVA 风格仪表盘，
并完成多状态渲染对比验收。
```

### 通用前端交互铁律

```text
$asuka-design-law 请重构当前应用页面的交互细节：补齐画面切换过渡、
保证加载动效连贯、清理冗余解释性文案，并完成多尺寸真渲染自验。
```

## 目录结构

```text
Skills/
├── README.md
└── skills/
    ├── session-naming/
    │   ├── SKILL.md
    │   └── scripts/rename_session.py
    ├── codex-md-translate-jsonl/
    │   ├── SKILL.md
    │   ├── agents/openai.yaml
    │   ├── references/
    │   │   ├── format.md
    │   │   └── conversation-event.schema.json
    │   ├── scripts/transcript.py
    │   └── tests/test_transcript.py
    ├── eva-ui-design-share/
    │   ├── SKILL.md
    │   ├── assets/
    │   ├── references/
    │   └── scripts/
    └── asuka-design-law/
        ├── SKILL.md
        └── references/
            └── verification-playbook.md
```

## 本地检查

在仓库根目录执行：

```powershell
python -X utf8 -B -m unittest discover -s "skills/codex-md-translate-jsonl/tests" -v
python -X utf8 -B "skills/session-naming/scripts/rename_session.py" --help
git diff --check
```

转换器测试覆盖来源重建、真实分享格式的结构特征、角色不确定性、分页读取、输出保护、摘要引用及交接校验。`--help` 只检查命名脚本能正常加载，不操作 ZCode 会话库。

格式契约和边界见 [JSONL 与交接格式说明](skills/codex-md-translate-jsonl/references/format.md)。修改 Skill 时同步更新对应说明与必要的验证。
