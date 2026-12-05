# Codex 模型真身探测：完整方法论

> 目的：回答「我在 Codex 里选的这个模型，后端实际给我跑的是哪个模型」，
> 并系统排查是否存在静默降级（俗称"降智"）。
>
> 本文只讲**方法与过程**，实测结论见同目录下的两份报告。

---

## 一、核心原理

### 为什么看 `response.model`

Codex 的推理走 Responses API。后端在 SSE 流的 `response.created` 和 `response.completed`
事件里都会回带一个 `model` 字段，**这个字段是后端实际执行推理的模型标识**。

```
客户端请求 model = "gpt-6-astra"
        ↓
后端响应 response.model = "gpt-5.6-luna"   ← 真身
```

两者不一致，就是**静默重映射**。

### 为什么不能问模型自己

直接问"你是什么模型"，所有模型都回答 `GPT-5` —— 这是系统提示词里写死的身份，
**没有任何信息量**。实测中 Astra 和 Sol 的自证回答完全一样。

### 为什么响应头是重要旁证

后端会在响应头暴露路由与配额信息，其中：

```
x-codex-safety-buffering-faster-model   后端拿来做安全分类的廉价模型
x-codex-plan-type                       套餐类型
x-codex-active-limit                    生效的额度档
x-codex-primary-used-percent            已用额度百分比
x-codex-primary-window-minutes          额度窗口（10080 = 7 天）
x-models-etag                           模型目录版本
```

---

## 二、前置条件

| 条件 | 检查方法 |
|---|---|
| `~/.codex/auth.json` 存在 | `ls ~/.codex/auth.json` |
| 是 ChatGPT 登录 | `auth.json` 里 `auth_mode == "chatgpt"` |
| access_token 未过期 | 解 JWT 的 `exp` 字段比对当前时间 |
| 出口能访问 `chatgpt.com` | `curl -sI https://chatgpt.com` |

### 从 auth.json 取凭据

```python
import json
d = json.load(open('~/.codex/auth.json'.replace('~', __import__('os').path.expanduser('~'))))
tok  = d['tokens']['access_token']
acct = d['tokens']['account_id']
```

### 检查 token 有效期

```python
import base64, json, datetime
p = tok.split('.')[1]
p += '=' * (-len(p) % 4)
claims = json.loads(base64.urlsafe_b64decode(p))
print(claims['exp'], datetime.datetime.fromtimestamp(claims['exp'], datetime.UTC))
# claims 里还有 email / chatgpt_plan_type / chatgpt_account_id
```

---

## 三、关键端点

| 端点 | 用途 |
|---|---|
| `POST https://chatgpt.com/backend-api/codex/responses` | 实际推理；**响应体 `model` = 真身** |
| `GET .../codex/models?client_version=0.155.0` | 账号可见的 Codex 模型目录（`client_version` 必填，缺了 400） |
| `GET .../codex/usage` | 套餐、额度窗口、`model_usage` 授权情况 |
| `GET .../backend-api/models` | ChatGPT 网页版模型名（含 `-wm` 后缀，可反推命名层级） |

### 必带请求头

```
Authorization: Bearer <access_token>
chatgpt-account-id: <account_id>
originator: Codex Desktop
User-Agent: Codex/0.155.0
Content-Type: application/json
Accept: text/event-stream          # 仅 responses 端点
session_id: <uuid4>
OpenAI-Beta: responses=experimental
```

### 最小请求体

```json
{
  "model": "<待测 slug>",
  "instructions": "You are Codex.",
  "input": [{"type":"message","role":"user",
             "content":[{"type":"input_text","text":"Reply with exactly: OK"}]}],
  "tools": [],
  "tool_choice": "auto",
  "parallel_tool_calls": false,
  "reasoning": {"effort": "low", "summary": "auto"},
  "store": false,
  "stream": true,
  "include": [],
  "prompt_cache_key": "<uuid4>"
}
```

---

## 四、测试流程（六个阶段）

### 阶段 0：先确认流量链路

**在测模型之前，必须先确认请求到底发给了谁。** 这一步最容易被忽略，
也最容易得出错误结论（我第一轮就栽在这里）。

```bash
# a) 会话元数据里的 provider —— 最权威
grep -o '"model_provider":"[^"]*"' ~/.codex/sessions/2026/*/*/*.jsonl | tail -3

# b) config.toml：定义了 [model_providers.xxx] ≠ 被使用
#    必须有顶层 model_provider = "xxx" 才生效
grep -n "^model_provider" ~/.codex/config.toml

# c) 若怀疑走了本地网关，查网关日志里该模型名出现次数（0 次 = 没走）
grep -c "gpt-6-astra" <网关目录>/auths/logs/main.log
```

**坑**：
- `config.toml` 里有 `[model_providers.custom]` + `base_url` **不代表在用**。
  没有顶层 `model_provider = "custom"` 就是死配置。
- 网关的 `/v1/models` 可能列出它其实服务不了的模型名（只是镜像了公开目录）。
  **「能列出来」≠「能提供服务」。**
- 看网关启动日志的 `N Codex keys` —— 0 就说明它没有 Codex 凭据，不可能代理 Codex 请求。

### 阶段 1：拉账号可见模型目录

```bash
curl -s -H "Authorization: Bearer $TOK" -H "chatgpt-account-id: $ACCT" \
  -H "originator: Codex Desktop" \
  "https://chatgpt.com/backend-api/codex/models?client_version=0.155.0"
```

记录每个 slug 的：`priority`（数字越小越高档）、`display_name`、`description`、
`supported_reasoning_levels`、`multi_agent_version`、`service_tiers`。
**priority 是后面量化"降级落差"的标尺。**

### 阶段 2：身份审计（核心步骤）

对目录里**每一个** slug 发请求，读 `response.model`：

```
请求 gpt-6-astra  →  response.model = gpt-5.6-luna   ★ 重映射
请求 gpt-5.6-sol  →  response.model = gpt-5.6-sol    原样
```

**规范**：
- 每个 slug **至少重复 5 次**，确认结果稳定（本次实测 5/5 完全一致）。
- **串行执行**，请求间隔 3–6 秒（原因见阶段 5）。
- 同时记录响应头 `x-codex-safety-buffering-faster-model`，它揭示后端把请求当哪一档处理。

### 阶段 3：命名空间探测

目录里列出的 slug 只是**白名单的一部分**。再拿一批"猜测的"slug 去试，
可以判断命名空间边界：

- 网页版 slug（`gpt-6`、`gpt-6-pro`、`gpt-5.6-sol-wm`…）→ 全部 400
  `The '<x>' model is not supported when using Codex with a ChatGPT account.`
- 只有 Codex 专属 slug 可用。

**这一步的意义**：如果 `gpt-6-astra` 是通往 GPT-6 的**唯一入口**，
而它又解析到 luna，那就能确定「在当前账号下拿不到真正的 GPT-6」。

### 阶段 4：档位审计

#### 4a. 推理档位（effort）是否被降级

对每个模型分别请求 `low / medium / high / xhigh / max`，
比对后端回显的 `response.reasoning.effort`：

| 现象 | 判定 |
|---|---|
| 回显 == 请求 | 原样透传，无降级 |
| 回显 != 请求 | 被静默改档 ← 重点 |
| HTTP 400 | 该档不支持（看报错里的 supported values 列表） |

#### 4b. `ultra` 档的真伪

客户端模型目录会给部分模型声明 `ultra`。**声明支持但后端 400 拒绝 = 硬证据。**

```json
{"error":{"message":"Invalid value: 'ultra'. Supported values are:
 'none','minimal','low','medium','high','xhigh','max'."}}
```

#### 4c. 速度档位（service_tier）

分别发送 `不发送 / auto / default / priority / fast / flex`，看回显：

| 现象 | 含义 |
|---|---|
| 接受但回显 `auto` | **静默忽略**，档位不生效 |
| HTTP 400 `Unsupported service_tier` | 该值非法 |

### 阶段 5：能力对照（并排除噪声）

**这是最容易翻车的一步。**

用有标准答案的题（数列、计数陷阱、约束排序、代码）跑各模型打分。但**分数本身不可信**，
必须逐项复核原始输出，因为空响应会被误计为"答错"。

复核方法：对每个失分项单独重测 3 次并打印原始输出。

本次实测：所有"失分"复核后**原题都答对了**，失分全部是空响应。
若不做复核，就会得出"模型变笨了"的错误结论。

### 阶段 6：无并发基线对照（必做）

**并发跑探测脚本会自己把接口压出故障，然后被误读成服务端问题。**

实测对比：

| 条件 | 结果 |
|---|---|
| 同时跑 2–3 个脚本 | 24 次请求 **17 次** `server_is_overloaded`（~71% 失败） |
| 无并发、顺序、间隔 6s | **8 次请求 8 次成功，0 失败** |

并发压力下会出现两种故障：

**① 显式失败**
```json
{"type":"response.failed","response":{"status":"failed",
 "error":{"code":"server_is_overloaded",
          "message":"Our servers are currently overloaded. Please try again later."}}}
```

**② 静默空输出**（更危险）
`response.completed` 且 `status: "completed"`，但 `output` 是**空数组**。
HTTP 层完全成功，实际什么都没返回。脚本若只捕获异常会**漏掉**，
必须显式检查 `output` 是否为空。

---

## 五、判定标准汇总

| 观测 | 判定 |
|---|---|
| `response.model == 请求 model` | 正常 |
| `response.model != 请求 model` | **静默重映射**，`response.model` 即真身 |
| 请求档位被接受但回显不同 | **档位静默降级** |
| 目录声明支持但后端 400 | **UI 画了不存在的档位** |
| `status: completed` 但 `output: []` | **静默空响应**（非模型能力问题） |
| `error.code == server_is_overloaded` | 过载；**先做无并发基线再下结论** |

### 事实 vs 推断

必须严格区分：

- **事实**：`response.model` 的值、HTTP 状态码、响应头 —— 可直接观测。
- **推断**：为什么会重映射（套餐未授权？别名指向？）—— **接口层面无法证实**。

报告里不要把推断写成结论。

---

## 六、数据记录模板

```markdown
## 账号
- email / 套餐 / 客户端版本 / 测试时间 / 额度消耗

## 阶段0 链路
- model_provider = ?
- 是否走本地网关：证据

## 阶段1 目录
| slug | priority | display_name | reasoning 档位 |

## 阶段2 身份审计
| 请求 slug | 实际 model | 命中率 | 判定 |
（每格 5 次）

## 阶段3 命名空间
| slug | 结果 |

## 阶段4 档位
| 模型 | low | medium | high | xhigh | max | ultra |
| service_tier | 不发送 | auto | default | priority | fast | flex |

## 阶段5 能力
| 模型 | 得分 | 复核后真实得分 | 失分原因 |

## 阶段6 并发对照
| 条件 | 成功率 |

## 结论
- 事实：
- 推断：
```

---

## 七、易错点清单

1. `reasoning.summary` 只接受 `concise` / `detailed` / `auto`，传 `none` 直接 400。
2. `codex/models` 缺 `client_version` 参数报 400。
3. `codex/usage` 连续快速请求可能被 Cloudflare 403，等几秒重试。
4. 短时间大量请求触发 `429 {"detail":"Rate limit exceeded"}`，
   此时后续档位全部失败，**不要误判为「不支持」**，隔开时间重测。
5. 并发会自己压出 `server_is_overloaded` 和空输出，**必须做无并发基线**。
6. 能力测试的失分必须逐项复核原始输出，否则空响应会被当成答错。
7. 不要问模型自证身份，所有模型都答 `GPT-5`，无信息量。
8. 网关 `/v1/models` 能列出的模型不代表它能服务。
9. `config.toml` 里定义了 provider 不等于在用，要看顶层 `model_provider`。
10. 每轮小请求约消耗 0.1% 的 7 天额度（prolite 档），30 次约 1%。

---

## 八、脚本清单

| 脚本 | 阶段 | 用途 |
|---|---|---|
| `cx_hdr.py` | 0 / 2 | 抓响应头路由信息 |
| `cx_full.py` | 1 | 拉官方模型目录并对比 |
| `identity.py` | 2 | **全模型身份审计（核心）** |
| `ns.py` | 3 | 命名空间解析探测 |
| `cx_eff.py` / `audit2.py` | 4a | 逐模型逐档位支持矩阵 |
| `audit3.py` | 4c | service_tier 审计（带节流） |
| `audit4.py` | 5 | 全模型能力对照 |
| `verify.py` | 5 | 失分项原始输出复核 |
| `empty.py` | 5 | 空响应完整事件序列抓取 |
| `emptyrate.py` | 5 | 空输出/失败率统计（并发条件下） |
| `clean.py` | 6 | **无并发基线对照** |
| `cx_cap.py` / `cx_deep.py` | 5 | 能力题库、结构化输出、视觉输入 |

运行：

```bash
python3 identity.py     # 依赖 ~/.codex/auth.json
```

---

## 九、附：本次实测的流程执行记录

| 阶段 | 是否执行 | 关键产出 |
|---|---|---|
| 0 链路确认 | ✓ | `model_provider = "openai"`；未走 8317 网关 |
| 1 目录 | ✓ | 7 个 slug；priority 1–43 |
| 2 身份审计 | ✓ | 3 个重映射到 `gpt-5.6-luna`，5/5 稳定 |
| 3 命名空间 | ✓ | 网页版 slug 全部 400，仅 Codex 白名单可用 |
| 4a effort | ✓ | 无降级；`ultra` 全部 400 |
| 4c service_tier | ✓ | `priority` 被静默忽略 |
| 5 能力 | ✓ | 未发现能力下降；失分全是空响应 |
| 6 无并发基线 | ✓ | 8/8 成功，推翻"服务端过载"的初判 |
