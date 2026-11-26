# 资料详解：Deep Agents 官方工程文档（工业栈 Harness 复现资料）

> **项目定位**：这是分支 01 下的第二个复现子项目 `复现_02_DeepAgents工业栈`。与 `复现_01_NLAH`（前沿论文）不同，本项目的目标是**复现一个工业界真实使用的开源 Harness**。
> **资料范围**：GitHub 仓库真实数据、官方 README、官方文档 overview、上下文管理文档、Agent 评测文档、Agent 治理文档。
> **说明**：以下按官方原文逐项译出/详解，关键句保留英文原句。只做内容提取，未执行任何命令或 API 调用。

---

## 一、项目真实状态（为什么选它）

| 项目 | 数据 | 来源 |
|---|---|---|
| 仓库 | `langchain-ai/deepagents` | GitHub API |
| 自我描述 | **"The batteries-included agent harness."** | README 标语 |
| Stars | **31,587** | GitHub API |
| Forks | **4,469** | 同上 |
| Subscribers | 140 | 同上 |
| Open issues | 246 | 同上 |
| 创建时间 | 2025-07-27 | 同上 |
| 最近代码推送 | **2026-11-26**（即本次研究当天） | 同上 |
| 许可证 | **MIT** | 同上 |
| 主语言 | Python；另有 JS/TS 版本 `deepagents.js` | 同上 |
| 官方文档 | https://docs.langchain.com/deepagents | 同上 |

**对比 NLAH**：48 stars / 4 forks / 最后推送 2026-04-03 / 无 benchmark 平台。两者不在一个量级；Deep Agents 是**活跃维护、大规模采用、工业定位明确**的 harness 实现。

> README 原文："Deep Agents is an open source agent harness — an opinionated agent that runs out of the box. Extend, override, or replace any piece."

---

## 二、README：设计原则与功能

### 2.1 四条原则

1. **Opinionated（有主张）**：原文 "defaults tuned for long-horizon, multi-step work"——默认值为长时程、多步工作调好。
2. **Extensible（可扩展）**：原文 "override or replace any piece without forking"——不 fork 仓库就能覆盖或替换任意部件。
3. **Model-agnostic（模型无关）**：原文 "works with any LLM that supports tool calling: frontier, open-weight, or local"。FAQ 进一步说可用 OpenAI / Anthropic / Google 的 API、Baseten/Fireworks 托管的开放权重模型、以及 Ollama / vLLM / llama.cpp 自托管模型。
4. **Production-ready（生产就绪）**：原文 "built on LangGraph (streaming, persistence, checkpointing) with first-class tracing, evaluation, and deployment via LangSmith"。

### 2.2 八项内置能力（这就是 harness 的组成部分）

| 能力 | 官方原文 | 工程含义 |
|---|---|---|
| 子智能体 | "Sub-agents — delegate tasks to agents with isolated context windows" | 把任务委派给上下文隔离的 agent |
| 文件系统 | "Filesystem — read, write, edit, or search over pluggable local, sandboxed, or remote backends" | 读写编辑搜索文件，后端可插拔 |
| 上下文管理 | "Context management — summarize long threads and offload tool outputs to disk" | 长线程摘要 + 工具输出落盘 |
| Shell 访问 | "Shell access — run commands in your sandbox of choice" | 在指定沙箱执行命令 |
| 持久记忆 | "Persistent memory — pluggable state and store backends for cross-session recall" | 跨会话召回 |
| 人工介入 | "Human-in-the-loop — approve, edit, or reject tool calls before they run" | 工具执行前可批准/编辑/拒绝 |
| Skills | "Skills — reusable behaviors the agent can load on demand" | 按需加载可复用行为 |
| Tools | "Tools — bring your own functions or any MCP server" | 自定义函数或任意 MCP server |

### 2.3 最小快速开始（官方示例）

```python
from deepagents import create_deep_agent

def get_weather(city: str) -> str:
    """Get weather for a given city."""
    return f"It's always sunny in {city}!"

agent = create_deep_agent(
    model="openai:gpt-6.1-sol",
    tools=[get_weather],
    system_prompt="You are a helpful assistant",
)

agent.invoke({"messages": [{"role": "user", "content": "what is the weather in sf"}]})
```

> 原文："The agent can plan, read/write files, and manage its own context."（说明这个最小示例已自带规划、文件读写与上下文管理）

**安装**：`uv add deepagents`；CLI 版 Deep Agents Code 用 `curl -LsSf https://langch.in/dcode | bash`（注意：远程脚本直接执行有供应链与权限风险，复现时建议先读脚本内容）。

### 2.4 何时用 Deep Agents / LangChain / LangGraph

> "Use **Deep Agents** when you want the full harness — planning, context management, delegation — out of the box."
>
> "Use LangChain's `create_agent` when you want a lighter harness without the bundled middleware."
>
> "Drop to **LangGraph** when the agent loop itself isn't the right shape and you need a custom graph."

这三层正好是「完整 harness / 轻量 harness / 自定义循环」的梯度——复现时可作为**对照组**设计。

### 2.5 安全模型（治理的关键原文）

> "Deep Agents follows a 'trust the LLM' model. The agent can do anything its tools allow. **Enforce boundaries at the tool/sandbox level, not by expecting the model to self-police.**"

这与分支 03 的 NIST 第 7 条「策略与推理论证架构分离、guardrails alone insufficient」完全一致，只是落成了产品原则。

---

## 三、官方文档 overview：核心机制细节

> 总定位原文："Deep Agents is the agent harness for complex, multi-step work. It adds planning, a virtual filesystem for context, subagent spawning, and long-term memory on top of LangChain and LangGraph."

### 3.1 任务规划（Planning）

- v0.7 起规划是 **opt-in**：`"Starting in v0.7 task planning is opt-in only."`
- 通过 `TodoListMiddleware` 给 agent 一个 `write_todos` 工具；任务状态 `pending` / `in_progress` / `completed` 保存在 agent state 中。
- 原文："Pass TodoListMiddleware to the middleware parameter to give the agent a write_todos tool for maintaining a structured task list during execution."
- 对应 NLAH 的「显式阶段/工件」与 Anthropic 长时 Agent 的 feature list。

### 3.2 文件系统（Filesystem）

- 可插拔后端：内存 state、本地磁盘、LangGraph store、composite routing、自定义带读写权限规则的 backend。
- 原文："The harness provides a configurable virtual filesystem which can be backed by different pluggable backends: in-memory state, local disk, LangGraph store, composite routing, or a custom backend with permission rules for read and write access."
- 内置工具：`ls`、`read_file`、`write_file`、`edit_file`、`delete`、`glob`、`grep`，sandbox backend 下还有 `execute`。
- 权限规则："The harness supports declarative permission rules that control which files and directories the agent can read or write. Rules are evaluated top to bottom, and the first matching rule wins."
- 文件系统是 skills、memory、code execution、context management 的共同底座。

### 3.3 子智能体（Subagents）

- 内置 `task` 工具让主 agent 创建临时子智能体。
- 原文："The harness includes a built-in `task` tool that lets the main agent create ephemeral subagents for isolated, long-running, multi-step, or parallel tasks."
- 默认隔离上下文：`"By default, each invocation creates a new agent instance with its own context (mode: \"isolated\")."`
- 只返回一个最终报告："It returns one final report to the main agent."；"Heavy subtask work stays isolated and is compressed into a compact result."
- 可用 `mode: "fork"` 继承父上下文。
- 任意 LangGraph `CompiledStateGraph` 都能作为子智能体接入。

### 3.4 上下文管理（Context management）

> "The context management component controls what the agent knows, how long it can operate within token limits, and what it retains across sessions."

四层机制：

| 层 | 内容 |
|---|---|
| Input context | system prompt、memory、skills、tool prompts |
| Compression | offloading 和 summarization |
| Isolation | subagents 隔离重任务 |
| Long-term memory | 虚拟文件系统持久化信息 |

具体阈值（来自 LangChain Deep Agents 上下文管理文档，见分支 01 H5）：
- 单个工具响应 **>20,000 token** → 写文件系统，上下文只留路径 + 前 10 行预览
- 会话上下文 **>85% 可用窗口** → 截断旧写/编辑工具调用，替换为磁盘指针
- 无可卸载空间时才做结构化摘要（含 session intent、artifacts created、next steps），原文同时落盘为 canonical record

压测建议：把压缩阈值人为提前到 **10–20%**，制造更多压缩事件做对比。

### 3.5 记忆（Memory）与 Skills

- Memory 用 `AGENTS.md` 文件提供跨对话上下文，通过 `memory` 参数传入。
- 原文："Memory uses `AGENTS.md` files that you pass through the `memory` parameter when creating the agent."
- 与 skills 的区别："Unlike skills, memory files are always loaded, and the content is stored in the configured backend..."
- Skills 遵循 Agent Skills 标准，目录含 `SKILL.md`；采用渐进式披露："the agent reads `SKILL.md` frontmatter at startup, then reads full skill content only when a task needs it."

### 3.6 人工介入（Human-in-the-loop）

- 通过 LangGraph interrupts 实现。
- 原文："Deep Agents integrate with LangGraph interrupts so you can pause for approval on sensitive tool calls."
- 用 `interrupt_on` 参数：`interrupt_on={"edit_file": True}` 会在每次编辑前暂停，允许批准、补充指导或修改工具输入。

### 3.7 与 LangGraph / LangSmith 的关系

> "It uses the LangGraph runtime for durable execution, streaming, human-in-the-loop, and other features."

> "Trace requests, debug agent behavior, and evaluate outputs with LangSmith."

原文 FAQ："Yes! Deep Agents is built on LangGraph, designed for production agent deployments."

---

## 四、评测资料：LangSmith evaluate

### 4.1 评测的 level × mode（分支 02 E1）

> "Agent evals test behavior across level and mode, which together determine the right evaluation shape."
> "Level: one run, one trace, or one thread. Mode: offline, online, or ad hoc."

关键判断：

> "Monitoring helps you understand whether the system stayed up, while observability shows you what the agent did."
>
> "For agents, code describes the allowed actions, but the trace records the action taken for a specific input, context, and model response, which is exactly the signal traditional APM cannot see."

### 4.2 最小评测流程（官方 evaluate 文档）

四步：被测函数 → dataset → evaluator → `evaluate()`。

```python
from langsmith import Client

ls_client = Client()
dataset = ls_client.create_dataset(dataset_name="my-dataset")
ls_client.create_examples(dataset_id=dataset.id, examples=[
    {"inputs": {"text": "..."}, "outputs": {"label": "..."}},
])

def correct(inputs: dict, outputs: dict, reference_outputs: dict) -> bool:
    return outputs["class"] == reference_outputs["label"]

results = ls_client.evaluate(
    target_function,
    data=dataset.name,
    evaluators=[correct],
    experiment_prefix="baseline",
    max_concurrency=4,
)
```

原文要点：

> "This guide shows you how to run an evaluation on an agent using the LangSmith SDK."
>
> "a target function that takes an input dictionary and returns an output dictionary."
>
> "Evaluators are functions for scoring your application's outputs. They take in the example inputs, actual outputs, and, when present, the reference outputs."
>
> "Each invocation of `evaluate()` creates an experiment that you can view in the LangSmith UI or query via the SDK."

版本要求：`langsmith>=0.3.13`；大任务用 `aevaluate()`。

### 4.3 评测器选择（分支 02 E2）

> "Use code evaluators where you can, LLM judges where you can't, and human review to check both. For agents that take many steps, evaluate full threads, trajectories, and final state."

LLM judge 纪律：与人工对齐、问窄问题、二元或小类别评分而非 1–10 分。

---

## 五、治理资料：预防型 / 检测型 + Tool Gateway

### 5.1 治理两类手段（分支 03 G2）

> "Preventative governance: Guardrails enforced at runtime to block disallowed actions, including limits, agent identity, and policies on tools, data access, models, and cost."
>
> "Detective governance: Monitoring of agent behavior quickly after execution to identify concerning actions, quality issues, and unexpected changes in behavior."

护栏会被绕过：

> "an agent without write access to a database might reach the same table through a sandbox, or a support agent with a refund approval limit might split one large refund into two smaller ones to bypass it."

因此需要集中视图与完整轨迹审计：

> "Tracing and trajectories ... function as an audit trail for regulators, security bodies, and teams to confirm that guardrails are in place or investigate when guardrails have been bypassed."

### 5.2 Tool Gateway（分支 03 G3）

> "Tool Gateway is a managed tool layer that handles credentials, identity, and access for every agent tool call, making it simple to govern the actions your agents take."

关键机制：tool kit 限定可见工具；身份映射为「代表用户」或「代表 Agent」；deny policies / approval policies；每次调用记录工具、服务器、用户、结果、耗时、**用了谁的凭证**。

> "Together, Tool Gateway and LLM Gateway provide comprehensive visibility and governance over agent actions and spend."

---

## 六、与 NLAH 八个模块的对照（复现时的映射）

| NLAH 模块（附录 F） | Deep Agents 对应能力 | 复现时看什么 |
|---|---|---|
| File-backed state | 虚拟文件系统 + `STATE_ROOT` 式落盘 | 工具输出是否真的落盘、路径是否可回读 |
| Evidence-backed answering | `AGENTS.md` 中的验证命令 + 自定义 evaluator | 最终答案前是否有证据工件 |
| Verifier | 自定义 evaluator / LLM judge + `interrupt_on` | 是否有独立判定与报告 |
| Self-evolution | TodoListMiddleware + 重试循环 | 失败后 `write_todos` 是否更新 |
| Multi-candidate search | 子智能体 `task` 并行分支 | 分支数与收益是否匹配 |
| Dynamic orchestration | `task` 工具 + `mode: isolated/fork` | 父 agent 是否只做编排 |
| Context compression | 20k 卸载 + 85% 摘要 | 压缩后目标与验收条件是否保留 |
| Markdown memory | `AGENTS.md` 记忆 + skills 渐进披露 | 启动时加载什么、何时加载完整 skill |

这张表是本次复现的核心：**用工业框架验证论文模块思想的实际形态**。

---

## 七、参考资料索引

| # | 来源 | 链接 |
|---|---|---|
| D1 | GitHub API 真实数据 | https://api.github.com/repos/langchain-ai/deepagents |
| D2 | 官方 README | https://raw.githubusercontent.com/langchain-ai/deepagents/main/README.md |
| D3 | Deep Agents overview | https://docs.langchain.com/deepagents |
| D4 | Context Management for Deep Agents（分支 01 H5） | https://www.langchain.com/blog/context-management-for-deepagents |
| D5 | How to evaluate agents（分支 02 E1/E2） | https://docs.langchain.com/langsmith/evaluate-llm-application |
| D6 | Why agent governance starts with observability（分支 03 G2） | https://www.langchain.com/blog/agent-governance-observability |
| D7 | LangSmith Tool Gateway（分支 03 G3） | https://www.langchain.com/blog/langsmith-tool-gateway |
| D8 | AGENTS.md 官网 | https://agents.md/ |

> 配套开题报告见同目录 `开题报告_DeepAgents工业栈Harness复现规划.md`。
