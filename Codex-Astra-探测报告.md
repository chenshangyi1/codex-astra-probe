# Codex「GPT-6 Astra」实测报告

- 账号：`<REDACTED_EMAIL>`
- 套餐：`prolite`（响应头 `x-codex-active-limit: premium`）
- 客户端：Codex Desktop `0.155.0-alpha.9`
- 测试时间：2026-09-20 00:30–00:45 (GMT+8)
- 额度消耗：测试前 8% → 测试后 9%（7 天窗口，约 6.6 天后重置）

---

## 一、结论摘要

**1. 流量没有走本地 8317 网关。** Codex 用的是官方 OpenAI 后端。

`~/.codex/config.toml` 里确实有：

```toml
[model_providers.custom]
base_url = "http://127.0.0.1:8317/v1"
```

但**顶层没有 `model_provider = "custom"`**，这个 provider 从未被选中。会话元数据里写得很清楚：

```json
{"type":"session_meta","payload":{"originator":"Codex Desktop","cli_version":"0.155.0-alpha.9","model_provider":"openai"}}
```

交叉验证：网关 `auths/logs/main.log` 中 `astra` 出现 **0 次**，无任何 `/v1/responses` 请求；网关启动日志显示 `0 Codex keys`（池里只有 WorkBuddy 账号）。网关 `/v1/models` 里那些 `gpt-6-astra`、`gpt-5.6-sol` 只是它镜像了同一份公开模型目录（`router-for-me/models/codex_client_models.json`），**能列出来 ≠ 能提供服务**。

**2. 「GPT-6 Astra」实际由 `gpt-5.6-luna` 提供。** 这是本次最重要的发现，100% 可复现。

发送 `"model": "gpt-6-astra"`，后端返回的 `response.created.model` 和 `response.completed.model` **都是 `gpt-5.6-luna`**。同一现象也出现在 `gpt-reserve` 上。

**3. 客户端模型目录宣称 Astra 支持 `ultra` 推理档，但后端直接 400 拒绝。** 因为真正在服务的是 Luna，而 Luna 不支持 `ultra`。这是佐证「名义模型 ≠ 实际模型」的硬证据。

---

## 二、模型映射实测表

请求端点：`POST https://chatgpt.com/backend-api/codex/responses`

| 客户端下拉框显示 | 发送的 slug | 后端返回 model | 结果 |
|---|---|---|---|
| GPT-6 Astra | `gpt-6-astra` | **`gpt-5.6-luna`** | 被静默重映射 |
| （隐藏项）GPT-Reserve | `gpt-reserve` | **`gpt-5.6-luna`** | 被静默重映射 |
| GPT-5.6 Sol | `gpt-5.6-sol` | `gpt-5.6-sol` | 原样 |
| GPT-5.6 Terra | `gpt-5.6-terra` | `gpt-5.6-terra` | 原样 |
| GPT-5.6 Luna | `gpt-5.6-luna` | `gpt-5.6-luna` | 原样 |
| GPT-5.5 | `gpt-5.5` | `gpt-5.5` | 原样 |

Astra 重复测试 4 次（low×3、high×1）全部返回 `gpt-5.6-luna`，不是偶发。

### 旁证：响应头

```
x-codex-plan-type: prolite
x-codex-active-limit: premium
x-codex-safety-buffering-enabled: true
x-codex-safety-buffering-faster-model: gpt-5.6-luna
x-codex-primary-used-percent: 8
x-codex-primary-window-minutes: 10080      # 7 天滚动窗口
```

`x-codex-safety-buffering-faster-model` 只在请求「大模型」（astra / sol / terra）时出现，值固定为 `gpt-5.6-luna` —— 即后端拿 Luna 当廉价的安全分类模型。而 Astra 请求本身的 `model` 也是 Luna。

---

## 三、客户端目录里 Astra 与 Luna 的差异

对比 `codex_client_models.json` 中两个条目，**35 个字段完全相同**（上下文 272000、`tool_mode`、`truncation_policy`、`input_modalities` 等），仅以下字段不同：

| 字段 | gpt-6-astra | gpt-5.6-luna |
|---|---|---|
| display_name | GPT-6-Astra | GPT-5.6-Luna |
| description | Our most capable model for complex, demanding work. | Fast and affordable agentic coding model. |
| priority | 1（最高） | 8 |
| multi_agent_version | v2 | v1 |
| multi_agent_reasoning_effort | xhigh | 无 |
| supported_reasoning_levels | 含 **ultra** | 无 ultra |
| experimental_supported_tools | 含 `send_user_message_async` 等 | 空 |
| minimal_client_version | 0.153.0 | 0.144.0 |
| service_tiers | priority | priority |
| include_apps_usage_instructions | false | true |

也就是说：**客户端把 Astra 当作「最强旗舰」来渲染**（priority=1、描述写「most capable」、多一个 ultra 档、多 agent v2），**但后端把它当 Luna 来跑**。

---

## 四、推理档位实测（名义 gpt-6-astra）

| 请求 effort | 实际 model | 后端 effort | reasoning tokens | 耗时 |
|---|---|---|---|---|
| low | gpt-5.6-luna | low | 93 | 7.9s |
| medium | gpt-5.6-luna | medium | 115 | 10.3s |
| high | gpt-5.6-luna | high | 245 | 14.7s |
| xhigh | gpt-5.6-luna | xhigh | 659 | 39.9s |
| max | gpt-5.6-luna | max | 354 | 17.4s |
| **ultra** | — | — | — | **HTTP 400 拒绝** |

`ultra` 的完整报错：

```json
{"error":{"message":"Invalid value: 'ultra'. Supported values are: 'none', 'minimal', 'low', 'medium', 'high', 'xhigh', and 'max'.","type":"invalid_request_error"}}
```

注意：`low/medium/high/xhigh` 的 reasoning token 数递增正常，但 `max`（354）反而低于 `xhigh`（659），说明 `max` 在此后端上并不构成更高档位。

各模型档位支持实测：

| 模型 | 可用档位 | 备注 |
|---|---|---|
| gpt-6-astra | low→max | `ultra` 被拒 |
| gpt-5.6-sol | low→max | `ultra` 被拒 |
| gpt-5.6-terra | low→max | `ultra` 被拒 |
| gpt-5.6-luna | low→max | `ultra` 被拒 |
| gpt-5.5 | low→xhigh | `max` 也被拒（与目录一致） |

结论：`ultra` 是**纯客户端概念**，服务端所有模型都不认。

---

## 五、能力测试结果（名义 GPT-6 Astra vs GPT-5.6 Sol）

| 测试 | Astra（实为 Luna） | Sol |
|---|---|---|
| T1 自证身份 | `GPT-5` | `GPT-5` |
| T2 农夫过河逻辑题 | `7` ✓ | `7` ✓ |
| T3 睡莲翻倍陷阱题 | `47` ✓ | `47天` ✓ |
| T4 最长回文子串代码 | 中心扩展法，正确 ✓ | 中心扩展法，正确 ✓ |
| T5 容斥原理求和 | `266332` ✓（人工复核一致） | `266332` ✓ |
| T6 严格格式指令遵循 | 完全符合 ✓ | 完全符合 ✓ |
| 结构化输出 `json_schema strict` | 严格合法 JSON ✓ | — |
| 视觉输入（2.2MB 图） | 正确描述画面 ✓ | — |

**Astra 与 Luna 同题 A/B（各 3 次，high 档）**：输出 token 与 reasoning token 分布完全重叠（Astra 68/111/69，Luna 67/71/74），行为上无法区分 —— 与「二者是同一个模型」一致。

两个模型都稳定可用，**没有发现能力缺陷**；差别只在标签和计费档位上。

---

## 六、这个账号实际拥有的能力

- 上下文窗口：272,000 tokens（目录声明 `max_context_window: 872000`）
- 可用模型：7 个（`gpt-6-astra`、`gpt-reserve`、`gpt-5.6-sol/terra/luna`、`gpt-5.5`、`codex-auto-review`）
- 推理档位：low / medium / high / xhigh / max
- 多模态：文本 + 图片输入（实测通过）
- 结构化输出：`json_schema` strict 模式可用
- 额度：7 天滚动窗口，当前 9%，未触限，另有 1 张额度重置券
- `codex/usage` 中 `model_usage` 只列出 `gpt-6-astra`，标记 `available: true`

---

## 七、复现方法

脚本已归档到本目录：

| 脚本 | 用途 |
|---|---|
| `cx_call.py` | 基础请求 + 抓 SSE 里的 model 字段 |
| `cx_v2.py` | 多模型 / 多档位重映射对照 |
| `cx_hdr.py` | 抓响应头路由信息 |
| `cx_cap.py` | 能力测试题库 |
| `cx_deep.py` | 推理档位扩展 / 结构化输出 / 视觉 |
| `cx_eff.py` | 逐模型逐档位支持矩阵 |
| `cx_ab.py` | Astra vs Luna 同题 A/B |

运行（需 `~/.codex/auth.json` 中的有效 token）：

```bash
python3 cx_v2.py
```

---

## 八、需要说明的边界

- 以上全部是**外部可观测事实**（HTTP 请求/响应体、响应头）。「为什么 Astra 会被映射到 Luna」属于推断，有两种可能：① 该账号套餐（prolite）未获真正的 GPT-6 Astra 授权，后端静默降级；② 此版本后端里 Astra 本身就是一个指向 Luna 的别名。**现有证据无法区分这两者。**
- 模型的内部权重、参数量、训练数据无法从接口层面观测，本报告不作猜测。
- 测试消耗了约 1% 的 7 天额度。
