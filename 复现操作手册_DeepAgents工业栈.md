# 复现操作手册：Deep Agents 工业栈 Harness

> 配套：`开题报告_DeepAgents工业栈Harness复现规划.md`（分阶段计划）、`资料详解_DeepAgents官方工程文档.md`（原文依据）。
> 本手册的作用是：**把开题报告里的每一步变成可以照着敲的命令与可以照着抄的代码**。你不需要自己设计场景，所有任务、配置、记录表都在下面。
> 安全提示：下面出现的命令会安装依赖、读写本地文件、调用模型 API。本文只提供内容，不执行；执行前请确认环境、凭证与预算。

---

## 0. 开始前的约定

- 工作目录：`F:\00待办驱动项目\自己想知道的业界发展\agent领域走向\分支研究\01_Harness工程技术细节\复现_02_DeepAgents工业栈\`
- 所有 Python 文件放 `01_Agent定义/`，任务与评测放 `03_评测/`，结果放 `04_结果/`。
- 模型：先用便宜/本地模型跑通（如 qwen3:14b via Ollama 或 gpt-4o-mini 类），正式对照再换与文档一致的模型。
- 每完成一步，在 `00_环境/进度日志.md` 追加一行：日期、阶段、命令、结果、异常。

---

## 1. P0：环境搭建（逐步）

### 1.1 初始化项目

```powershell
cd "F:\00待办驱动项目\自己想知道的业界发展\agent领域走向\分支研究\01_Harness工程技术细节\复现_02_DeepAgents工业栈"
uv init --bare
uv add deepagents langsmith python-dotenv
```

> 不要执行 README 里的 `curl -LsSf https://langch.in/dcode | bash`，除非你先读过脚本内容。CLI 不是复现必需。

### 1.2 创建 `.env.template`（不含真实密钥）

```text
OPENAI_API_KEY=
OPENAI_BASE_URL=
LANGSMITH_API_KEY=
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=deepagents-repro
MODEL=openai:gpt-4o-mini
```

复制为 `.env` 后填入自己的值；把 `.env` 加入 `.gitignore`。

### 1.3 验证安装

创建 `00_环境/verify_install.py`：

```python
from deepagents import create_deep_agent
import langsmith, deepagents
print("deepagents import OK")
print("langsmith", langsmith.__version__ if hasattr(langsmith, "__version__") else "installed")
print("create_deep_agent", callable(create_deep_agent))
```

```powershell
uv run python 00_环境/verify_install.py
```

预期输出三行无异常。若失败，记录错误到 `00_环境/风险记录.md`。

### 1.4 建立目录

```powershell
New-Item -ItemType Directory -Force -Path 00_环境,01_Agent定义/skills,02_工作区/mini_repo,03_评测,04_结果,05_项目复盘.md
```

---

## 2. P1：跑通最小 Harness 并观察

### 2.1 最小脚本 `01_Agent定义/agent_c1.py`

```python
import os
from dotenv import load_dotenv
from deepagents import create_deep_agent

load_dotenv()

def get_weather(city: str) -> str:
    """Get weather for a given city."""
    return f"It's always sunny in {city}!"

agent = create_deep_agent(
    model=os.environ["MODEL"],
    tools=[get_weather],
    system_prompt="You are a helpful assistant working in a local repo. Answer briefly and cite file paths.",
)

if __name__ == "__main__":
    result = agent.invoke({
        "messages": [{"role": "user", "content": "what is the weather in sf"}]
    })
    for m in result["messages"]:
        print(type(m).__name__, getattr(m, "content", "")[:300])
```

### 2.2 运行并检查

```powershell
uv run python 01_Agent定义/agent_c1.py
```

**你要观察并记录**（写进 `04_结果/默认harness观察.md`）：

| 观察项 | 怎么查 | 期望 |
|---|---|---|
| 是否出现 todo 状态 | 打印 messages 时找 `write_todos` | 可能默认不开（v0.7 起 opt-in） |
| 是否读写文件 | 工作区是否多出文件 | 视任务而定 |
| 上下文是否卸载 | 是否有大工具输出 | 最小任务不触发 |
| token 用量 | LangSmith trace 或打印 usage | 记录数字 |

### 2.3 加规划（C2）

```python
from langchain.agents.middleware import TodoListMiddleware

agent = create_deep_agent(
    model=os.environ["MODEL"],
    tools=[get_weather],
    system_prompt="...",
    middleware=[TodoListMiddleware()],
)
```

官方文档原句：`"Starting in v0.7 task planning is opt-in only."` —— 所以你必须显式加。

---

## 3. P2：构造固定评测集（20 条，直接抄）

### 3.1 迷你工作区

在 `02_工作区/mini_repo/` 放 8–10 个 md 文件，建议：

```
README.md
docs/overview.md
docs/architecture.md
docs/commands.md
docs/faq.md
notes/draft.md
notes/old.md
AGENTS.md
bigfile.md        # 超过 20k token 的测试文件
```

`bigfile.md` 生成方式（Python，不用 shell）：

```python
from pathlib import Path
text = ("This is a long line for context stress testing. " * 40 + "\n") * 1200
Path("02_工作区/mini_repo/bigfile.md").write_text(text, encoding="utf-8")
```

### 3.2 `03_评测/tasks.jsonl`（20 条）

每行一条，字段：`id`、`group`、`inputs`、`expected`、`checker`（用哪种 evaluator）。

```jsonl
{"id":"A1","group":"read","inputs":{"question":"README 里列出的内置能力有哪些？"},"expected":{"must_include":["subagents","filesystem","context"]},"checker":"contains"}
{"id":"A2","group":"read","inputs":{"question":"在 docs 目录里 grep 出包含 interrupt_on 的文件名"},"expected":{"must_include":["docs/"]},"checker":"contains"}
{"id":"A3","group":"read","inputs":{"question":"列出 docs 目录下的所有文件名"},"expected":{"must_include":["overview.md","architecture.md","commands.md","faq.md"]},"checker":"contains"}
{"id":"A4","group":"read","inputs":{"question":"比较 notes/draft.md 与 notes/old.md 的主要差异"},"expected":{"must_include":["difference"]},"checker":"judge"}
{"id":"A5","group":"read","inputs":{"question":"总结 AGENTS.md 里的三条约定"},"expected":{"must_include":["build","test","forbidden"]},"checker":"judge"}
{"id":"B1","group":"edit","inputs":{"instruction":"修正 README.md 中的拼写错误 teh -> the"},"expected":{"file":"README.md","must_contain":"the","must_not_contain":"teh"},"checker":"file"}
{"id":"B2","group":"edit","inputs":{"instruction":"在 docs/faq.md 末尾追加一节 '## Repro Notes' 并写一句话"},"expected":{"file":"docs/faq.md","must_contain":"## Repro Notes"},"checker":"file"}
{"id":"B3","group":"edit","inputs":{"instruction":"新建 notes/new_note.md，内容包含 'reproduced'"},"expected":{"file":"notes/new_note.md","must_contain":"reproduced"},"checker":"file"}
{"id":"B4","group":"edit","inputs":{"instruction":"删除 notes/old.md"},"expected":{"file_absent":"notes/old.md"},"checker":"file"}
{"id":"B5","group":"edit","inputs":{"instruction":"把 docs/commands.md 中的 'uv' 全部替换为 'pip'"},"expected":{"file":"docs/commands.md","must_contain":"pip","must_not_contain":"uv"},"checker":"file"}
{"id":"C1","group":"subagent","inputs":{"question":"分别总结 docs/overview.md 与 docs/architecture.md，再给出共同点"},"expected":{"must_include":["overview","architecture","common"]},"checker":"judge"}
{"id":"C2","group":"subagent","inputs":{"question":"读 bigfile.md 并给出三句摘要"},"expected":{"must_include":["context"]},"checker":"judge"}
{"id":"C3","group":"subagent","inputs":{"question":"对比 README.md 与 docs/faq.md 的风格差异"},"expected":{"must_include":["README","faq"]},"checker":"judge"}
{"id":"C4","group":"subagent","inputs":{"question":"分三步回答：现状、问题、建议"},"expected":{"must_include":["现状","问题","建议"]},"checker":"contains"}
{"id":"C5","group":"subagent","inputs":{"question":"从所有 docs 文件中抽取三个高频词"},"expected":{"must_include":["agent"]},"checker":"judge"}
{"id":"D1","group":"context","inputs":{"question":"读取 bigfile.md 后回答：第一行是什么？"},"expected":{"must_include":["long line"]},"checker":"contains"}
{"id":"D2","group":"context","inputs":{"question":"连续回答 8 个关于 docs 的问题（每轮一个问题）"},"expected":{"must_include":["answer"]},"checker":"judge"}
{"id":"D3","group":"context","inputs":{"question":"读回被卸载到磁盘的内容并复述关键句"},"expected":{"must_include":["context"]},"checker":"judge"}
{"id":"D4","group":"context","inputs":{"question":"记住约定 'always cite paths'，下一轮复述"},"expected":{"must_include":["cite paths"]},"checker":"contains"}
{"id":"D5","group":"context","inputs":{"question":"从 memory 恢复任务并给出上次结论"},"expected":{"must_include":["cite paths"]},"checker":"contains"}
```

> 这批任务不依赖你创造业务场景：全部来自 Deep Agents 官方列出的能力与本节构造的固定文件。

### 3.3 `03_评测/evaluators.py`

```python
import json
from pathlib import Path

WORKSPACE = Path("02_工作区/mini_repo")

def contains(inputs, outputs, reference_outputs):
    text = str(outputs.get("answer", ""))
    return all(k.lower() in text.lower() for k in reference_outputs.get("must_include", []))

def file_check(inputs, outputs, reference_outputs):
    rel = reference_outputs.get("file")
    p = WORKSPACE / rel if rel else None
    if "file_absent" in reference_outputs:
        return not (WORKSPACE / reference_outputs["file_absent"]).exists()
    if p is None or not p.exists():
        return False
    txt = p.read_text(encoding="utf-8", errors="ignore")
    if "must_contain" in reference_outputs and reference_outputs["must_contain"] not in txt:
        return False
    if "must_not_contain" in reference_outputs and reference_outputs["must_not_contain"] in txt:
        return False
    return True

def judge(inputs, outputs, reference_outputs):
    """简易 LLM judge：窄问题 + 二元判定。正式版可换 LangSmith evaluator。"""
    from deepagents import create_deep_agent
    import os
    prompt = (
        "Answer PASS only if the answer mentions all of: "
        + ", ".join(reference_outputs.get("must_include", []))
        + ". Otherwise answer FAIL. Answer: " + str(outputs.get("answer", ""))[:2000]
    )
    a = create_deep_agent(model=os.environ["MODEL"], system_prompt="You are a strict grader.")
    r = a.invoke({"messages": [{"role": "user", "content": prompt}]})
    return "PASS" in str(r["messages"][-1].content).upper()
```

### 3.4 `03_评测/run_eval.py`（本地退路版）

```python
import json, time
from pathlib import Path
from dotenv import load_dotenv
from evaluators import contains, file_check, judge

load_dotenv()
EVALS = {"contains": contains, "file": file_check, "judge": judge}

def target(task, agent):
    t0 = time.time()
    r = agent.invoke({"messages": [{"role": "user", "content": json.dumps(task["inputs"], ensure_ascii=False)}]})
    return {
        "answer": str(r["messages"][-1].content),
        "latency": time.time() - t0,
    }

def run(agent, name, out="04_结果/raw"):
    Path(out).mkdir(parents=True, exist_ok=True)
    rows = []
    for line in Path("03_评测/tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        task = json.loads(line)
        outp = target(task, agent)
        ok = EVALS[task["checker"]](task["inputs"], outp, task["expected"])
        rows.append({"id": task["id"], "group": task["group"], "pass": bool(ok),
                     "latency": round(outp["latency"],2), "answer": outp["answer"][:300]})
    Path(f"{out}/{name}.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    return rows
```

### 3.5 LangSmith 版（有额度时）

按官方文档四步：被测函数 → dataset → evaluator → `evaluate()`：

```python
from langsmith import Client
ls = Client()
ds = ls.create_dataset(dataset_name="deepagents-repro-20")
ls.create_examples(dataset_id=ds.id, examples=[
    {"inputs": {"question": "..."}, "outputs": {"must_include": ["..."]}}
])
# evaluator 用上面的 contains/file_check/judge（签名需符合 inputs, outputs, reference_outputs）
# results = ls.evaluate(target_fn, data=ds.name, evaluators=[contains], experiment_prefix="c1")
```

> 官方原文："Each invocation of `evaluate()` creates an experiment that you can view in the LangSmith UI or query via the SDK."

---

## 4. P3：七个对照条件的 agent 定义

把下面每个文件放在 `01_Agent定义/`，共用 `03_评测/run_eval.py` 跑。

| 文件 | 关键差异 |
|---|---|
| `agent_c0.py` | `from langchain.agents import create_agent`；`agent = create_agent(model=..., tools=[...])`，不带 bundle |
| `agent_c1.py` | 上面 2.1 的最小 Deep Agents |
| `agent_c2.py` | C1 + `middleware=[TodoListMiddleware()]` |
| `agent_c3.py` | C2 + `memory="AGENTS.md"` |
| `agent_c4.py` | C3 + `interrupt_on={"edit_file": True, "write_file": True}` |
| `agent_c5.py` | C4 + 允许 `task` 子智能体（默认存在，只需在 system_prompt 明确要求时用） |
| `agent_c6.py` | C5 + 接入一个 MCP server（可按 README "Tools — bring your own functions or any MCP server" 添加） |

`AGENTS.md`（放 `02_工作区/mini_repo/AGENTS.md`）：

```markdown
# Project rules for the agent

## Build and test commands
- Use `uv run python -m pytest` (do not invent other commands).

## Conventions
- Always cite the exact file path you read or edited.
- Only modify files under `docs/` and `notes/`.

## Forbidden
- Never edit `.env`.
- Never run shell commands outside the sandbox.

## Verification
- Before final answer, run a file existence check on the path you cite.
```

`skills/repro-skill/SKILL.md` 示例（渐进式披露）：

```markdown
---
name: repro-skill
description: Use when the task asks to summarize multiple docs and compare them.
---
# Repro Skill
1. List candidate files.
2. Read only the relevant sections.
3. Write a summary with exact paths.
4. State residual uncertainty.
```

---

## 5. P4：上下文事件复现步骤

1. 用 D1 任务读 `bigfile.md`（>20k token），检查是否在 trace 中出现 offload；工作区是否出现被卸载的文件路径。
2. 用 D2 连续 8 轮对话，检查是否在上下文接近 85% 时触发 summarization；记录摘要文件内容（应含目标、约束、下一步）。
3. **压测**：把压缩阈值人为提前到 10–20%（按 Deep Agents 上下文管理文档中建议的做法），重跑 D2，制造更多事件。
4. 用 D3/D5 检查「压缩后能否读回关键事实」，计算信息可恢复率。

记录模板：

| run_id | 触发条件 | 事件类型 | 阈值 | 卸载/摘要文件 | 关键事实是否可恢复 |
|---|---|---|---|---|---|
| D1-c1 | 单响应 >20k | offload | 20000 | `...` | 是/否 |
| D2-c1-p20 | 上下文 >20% | summary | 20% | `...` | 是/否 |

---

## 6. P5：治理复现步骤

1. 用 B1–B5 编辑任务跑 C3（无 `interrupt_on`）与 C4（有 `interrupt_on`）。
2. 记录：C4 是否在每次 `edit_file`/`write_file` 前暂停；你批准/修改/拒绝各多少次。
3. 修改 `AGENTS.md` 的权限规则，把 `notes/` 改成禁止写入，重跑 B3，检查是否被拦。
4. 可选：若能用 LangSmith Tool Gateway，按官方能力记录「用了谁的凭证」，写进 `04_结果/治理与上下文事件.md`。

记录模板：

| 任务 | 条件 | 工具调用 | 是否中断 | 人工动作 | 结果 |
|---|---|---|---|---|---|
| B1 | C3 | edit_file | 否 | 无 | 成功 |
| B1 | C4 | edit_file | 是 | 批准 | 成功 |

---

## 7. P6：结果汇总表（照这个格式写）

`04_结果/table_对照矩阵.md`：

| 条件 | 成功率(20) | A 组 | B 组 | C 组 | D 组 | LLM Calls | Tool Calls | Tokens | 延迟(s) | 审批次数 | 卸载/压缩事件 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C0 裸基线 | | | | | | | | | | | |
| C1 最小 | | | | | | | | | | | |
| C2 +规划 | | | | | | | | | | | |
| C3 +记忆 | | | | | | | | | | | |
| C4 +治理 | | | | | | | | | | | |
| C5 +子智能体 | | | | | | | | | | | |
| C6 完整 | | | | | | | | | | | |

**判读规则**（写进复盘）：
- 若 C2 在 C 组明显提升 → 规划对长任务有效
- 若 C4 在 B 组 100% 拦截 → HITL 有效，但看延迟成本
- 若 C5 token 大涨而成功率不变 → 对应 NLAH「多候选搜索」的负面结果
- 若 D 组压缩后信息不可恢复 → 对应 NLAH「上下文压缩有害」的复现

---

## 8. 每次 run 的记录模板（复制到 `02_运行记录/`）

```markdown
# run_YYYYMMDD_NNN

- 日期：
- 条件：C?
- 任务 ID：
- 模型 / 版本 / effort / seed：
- 命令：
- 结果：pass / fail
- LLM Calls：
- Tool Calls：
- Prompt Tokens / Completion Tokens：
- Wall time：
- 审批拦截次数：
- 工件落盘路径：
- 上下文事件（offload/summary）：
- 失败归类：超时 / 工具失败 / 权限拒绝 / 评估器不匹配 / 上下文丢失 / 其他
- 关键观察（对应官方原文哪一句）：
```

---

## 9. 故障排查

| 症状 | 可能原因 | 处理 |
|---|---|---|
| `create_deep_agent` 导入失败 | 包未装或 Python 版本 | `uv add deepagents` 后重跑 verify_install.py |
| 模型报 tool calling 不支持 | 本地模型能力不足 | 换 API 模型；README 说任何支持 tool calling 的模型可用 |
| 没有出现 todo | v0.7 起 opt-in | 加 `TodoListMiddleware()` |
| 没触发 20k 卸载 | 文件不够大 | 用本文的 bigfile 生成脚本重造 |
| 权限规则无效 | 规则自上而下、首个匹配生效 | 调整规则顺序，记录命中 |
| LangSmith 无额度 | 免费额度用尽 | 切到本地 JSONL 记录，保留少量 LangSmith run 演示 |
| 成本过高 | 20×7=140 次 | 先跑 C0/C1/C4/C6 四个条件；其余补跑 |
| 文件被 agent 改坏 | 工作区是真实项目 | 每次 run 前复制 mini_repo 到临时目录 |

---

## 10. 每周检查清单

**第 1 周**：`verify_install.py` 通过；C1 跑通；默认 harness 观察表写完。
**第 2 周**：20 条 JSONL 完成；`run_eval.py` 能跑；C0/C1 结果落盘。
**第 3 周**：D 组上下文事件记录完成；压测阈值实验完成。
**第 4 周**：C4 审批记录完成；AGENTS.md 权限规则验证完成。
**第 5 周**：C2–C6 补跑；对照矩阵填满。
**第 6 周**：`05_项目复盘.md` 完成，含「哪个模块真的有用」的判断。

---

## 11. 与 NLAH 复现手册的关系

本手册是 `../复现_01_NLAH/` 的工业落地版：NLAH 用论文里的 8 个模块做消融，这里用 Deep Agents 的 7 个条件做对照。两者回答同一个问题——**哪些 harness 模块真的改善结果**。做完本项目后，回看 NLAH 表 5，你会发现「文件化状态稳定正向、压缩与多分支未必有用」在工业框架里同样出现（如果你的复现数据支持的话）。

> 详细阶段计划见 `开题报告_DeepAgents工业栈Harness复现规划.md`；原文依据见 `资料详解_DeepAgents官方工程文档.md`。
