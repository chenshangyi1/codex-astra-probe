# Codex 全模型「降智」审计报告

- 账号：`<REDACTED_EMAIL>`（套餐 `prolite`）
- 客户端：Codex Desktop `0.155.0-alpha.9`
- 端点：`POST https://chatgpt.com/backend-api/codex/responses`
- 方法：与 Astra 相同的做法 —— 发请求后读响应体里的 `response.model`，看后端到底用哪个模型回答

---

## 一、身份审计：每个模型实际由谁提供

每个模型独立发 5 次请求，统计后端返回的 `response.model`：

| 客户端显示 | 发送的 slug | 后端返回 model | 命中率 | 判定 |
|---|---|---|---|---|
| GPT-6 Astra | `gpt-6-astra` | **`gpt-5.6-luna`** | 5/5 | ★ 静默重映射 |
| （隐藏）GPT-Reserve | `gpt-reserve` | **`gpt-5.6-luna`** | 5/5 | ★ 静默重映射 |
| （内部）Codex Auto Review | `codex-auto-review` | **`gpt-5.6-luna`** | 5/5 | ★ 静默重映射 |
| GPT-5.6 Sol | `gpt-5.6-sol` | `gpt-5.6-sol` | 5/5 | 原样 |
| GPT-5.6 Terra | `gpt-5.6-terra` | `gpt-5.6-terra` | 5/5 | 原样 |
| GPT-5.6 Luna | `gpt-5.6-luna` | `gpt-5.6-luna` | 5/5 | 原样 |
| GPT-5.5 | `gpt-5.5` | `gpt-5.5` | 5/5 | 原样 |

**7 个模型里有 3 个被重映射，且全部指向 `gpt-5.6-luna`；每个模型 5 次结果完全一致，无抖动。**

### 被重映射的严重程度（对照官方目录里的 priority）

官方目录给每个模型标了 priority（数字越小越"高档"）：

| slug | priority | 实际落到 | 落差 |
|---|---|---|---|
| gpt-6-astra | **1**（旗舰） | luna（priority 8） | 跨 7 档 |
| gpt-reserve | 3 | luna（priority 8） | 跨 5 档 |
| codex-auto-review | 43 | luna（priority 8） | 反而"升级"（合理，它是内部审批模型） |

`gpt-6-astra` 的引导文案写的是 *"This is GPT-6, a new generation of intelligence. Astra is state-of-the-art in coding, computer use, science, and professional work."*，描述写 *"Our most capable model for complex, demanding work."* —— 定位是最高档，实际由 priority 8 的 Luna 服务。

### 一个耐人寻味的细节

响应头 `x-codex-safety-buffering-faster-model: gpt-5.6-luna` **只出现在 astra / sol / terra 三个"旗舰"请求上**，而 reserve / auto-review / luna / 5.5 都没有。

也就是说：后端在路由阶段把 astra 当作**需要额外安全分类模型的高档请求**处理（所以配了 luna 做快模型），但真正生成内容的却是 luna 自己 —— 逻辑上冗余。这更像是"高档请求被降级到 luna 执行"，而不是"astra 天生就是 luna 的别名"。

**但这仍是推断，接口层面无法证实。**

---

## 一之二、命名空间探测：Astra 是通往 GPT-6 的唯一入口吗

拿一批"猜测的" slug 直接打同一个端点，看哪些能解析：

| 请求 slug | 结果 |
|---|---|
| `gpt-6-astra` | ✅ 解析成功 → **`gpt-5.6-luna`** |
| `gpt-5.6-sol` | ✅ 解析成功 → `gpt-5.6-sol` |
| `gpt-reserve` | ✅ 解析成功 → **`gpt-5.6-luna`** |
| `codex-auto-review` | ✅ 解析成功 → **`gpt-5.6-luna`** |
| `gpt-5.5` | ✅ 解析成功 → `gpt-5.5` |
| `gpt-6` | ❌ 400 `The 'gpt-6' model is not supported when using Codex with a ChatGPT account.` |
| `gpt-6-pro` | ❌ 400 同上 |
| `gpt-6-mini` | ❌ 400 同上 |
| `gpt-6-astra-wm` | ❌ 400 同上 |
| `gpt-6-astra-thinking` | ❌ 400 同上 |
| `gpt-5.6` | ❌ 400 同上 |
| `gpt-5.6-pro` | ❌ 400 同上 |
| `gpt-5.6-sol-wm` | ❌ 400 同上 |
| `gpt-5.6-terra-wm` | ❌ 400 同上 |
| `gpt-5.6-luna-wm` | ❌ 400 同上 |
| `gpt-5-6` | ❌ 400 同上 |
| `gpt-5.5-pro` | ❌ 400 同上 |

**两个结论：**

1. Codex 端点只认一份 **7 个 slug 的白名单**，网页版命名（`-wm`、`-pro`、`-thinking`）一律拒绝。
2. **`gpt-6-astra` 是 Codex 里通往"GPT-6"的唯一入口，而它解析到 `gpt-5.6-luna`。**
   没有任何其他 slug 能拿到一个真正独立的 GPT-6。

这进一步收紧了推断空间：在当前账号 + 当前端点下，**"真正的 GPT-6"是不可达的**。
至于原因是"套餐未授权"还是"该版本根本没有独立的 Astra 后端"，仍然无法从接口层面区分。


---

## 二、推理档位审计：有没有偷偷降档

对每个模型分别请求 `low / medium / high / xhigh / max`，比对后端回显的 `reasoning.effort`：

| 模型 | low | medium | high | xhigh | max |
|---|---|---|---|---|---|
| gpt-6-astra | 原样 | 原样 | 原样 | 原样 | 原样 |
| gpt-reserve | 原样 | 原样 | 原样 | 原样 | 原样 |
| gpt-5.6-sol | 原样 | 原样 | 原样 | 原样 | 原样 |
| gpt-5.6-terra | 原样 | 原样 | 原样 | 原样 | 原样 |
| gpt-5.6-luna | 原样 | 原样 | 原样 | 原样 | 原样 |
| gpt-5.5 | 原样 | 原样 | 原样 | 原样 | **拒绝**（与目录一致） |
| codex-auto-review | 原样 | 原样 | 原样 | 原样 | 原样 |

**结论：推理档位没有被静默降级。** 唯一的拒绝是 `gpt-5.5` + `max`，这与其目录声明（只支持到 xhigh）一致，属于正常行为。

### 但 `ultra` 档是假的

客户端目录给 `gpt-6-astra`、`gpt-5.6-sol`、`gpt-5.6-terra` 都声明了 `ultra` 档，**但后端对全部模型一律 400 拒绝**：

```json
{"error":{"message":"Invalid value: 'ultra'. Supported values are: 'none', 'minimal', 'low', 'medium', 'high', 'xhigh', and 'max'."}}
```

这是"客户端 UI 画了档位、服务端不认"的典型情况。

---

## 三、速度档位（service_tier）审计

客户端目录声明这些模型有 `priority`（Fast）档，astra 写的是"2x speed"，其余"1.5x speed"。

实测（已加节流排除限流干扰）：

| 发送的 service_tier | 结果 |
|---|---|
| 不发送 | 回显 `auto` |
| `default` | 回显 `auto` |
| `priority` | **接受，但回显仍是 `auto`** ← 静默忽略 |
| `auto` | HTTP 400 |
| `fast` | HTTP 400 `Unsupported service_tier: fast` |
| `flex` | HTTP 400 |

**结论：`priority` 速度档被接受但静默忽略**，响应里 `service_tier` 始终是 `auto`。也就是说下拉框里那个"Fast / 2x speed"在当前套餐下不生效。

---

## 四、能力审计：有没有真的"变笨"

用 4 道有标准答案的题（high 档）跑全部 7 个模型。**先说结论：这张表的分数不可用于判断能力**，原因见下。

| 模型 | 实际 model | 首轮得分 |
|---|---|---|
| gpt-6-astra | gpt-5.6-luna | 3/4 |
| gpt-reserve | gpt-5.6-luna | 4/4 |
| codex-auto-review | gpt-5.6-luna | 4/4 |
| gpt-5.6-sol | gpt-5.6-sol | 2/4 |
| gpt-5.6-terra | gpt-5.6-terra | 3/4 |
| gpt-5.6-luna | gpt-5.6-luna | 2/4 |
| gpt-5.5 | gpt-5.5 | 2/4 |

逐项复核原始输出后，失分**全部来自空响应，没有一个是答错**：

- `gpt-6-astra` 失分的 P3（约束排序）：单独重测 3 次 → 2 次正确输出 `D E A B C`，1 次空响应。**题答对了。**
- `gpt-5.6-sol` 失分的 P1（数列求 42）：重测 3 次 → 2 次正确输出 `42`，1 次空响应。**题答对了。**
- `gpt-5.6-sol` 失分的 P2：重测 3 次全空；但同一题 `gpt-5.6-terra` 3/3 正确输出 `20`，`gpt-6-astra` 也正确输出过 `20`。
- 其余失分项同样是空响应。

**结论：没有观察到任何模型"变笨"。** 分数差异是接口可靠性噪声，不是能力差异。

---

## 五、空响应与过载报错：是我自己压出来的

排查空响应时抓到两类故障：

**1. 服务端过载**
```json
{"type":"response.failed","response":{"status":"failed",
 "error":{"code":"server_is_overloaded","message":"Our servers are currently overloaded. Please try again later."}}}
```

**2. 成功但输出为空**
部分请求 `response.completed` 且 `status: completed`，但 `output` 是**空数组** —— HTTP 层看是成功，实际什么都没返回。

### 关键对照实验（重要修正）

上面这些故障**出现在我同时跑 2–3 个并发压测脚本的时候**。为排除自身干扰，我做了无并发的顺序对照：

| 条件 | 结果 |
|---|---|
| 并发跑 2–3 个脚本时 | 24 次请求中 17 次 `server_is_overloaded`（失败率约 71%） |
| **无并发、顺序、间隔 6 秒** | **8 次请求 8 次成功，0 空响应，0 失败** |

**所以：这不是服务端普遍故障，而是并发触发的限流表现。** 日常单开一个 Codex 会话不会遇到这个问题；但如果你同时开多个会话/多个 agent 并发跑，就可能撞上，表现为"模型没反应"。

这一条也解释了为什么第一轮能力测试的分数不可信 —— 那批测试正是跑在并发环境下。


---

## 六、汇总

| 维度 | 结论 |
|---|---|
| 模型身份 | **7 个里 3 个被静默重映射到 `gpt-5.6-luna`**（astra / reserve / auto-review），5/5 稳定复现 |
| 推理档位 | **无降级**，所有档位原样透传；但 `ultra` 档服务端完全不认 |
| 速度档位 | `priority` 被接受但静默忽略，恒为 `auto`；`fast` / `flex` 直接 400 |
| 实际能力 | **未发现能力下降**，分数差异来自空响应噪声 |
| 空响应 / 过载 | **并发触发**，非服务端普遍故障；无并发顺序测试 8/8 全成功 |

**"降智"的真相**：不是模型变笨，而是三件事叠加造成的观感——

1. **标签与实际不符**：Astra 名义上是 priority 1 的旗舰、文案写"state-of-the-art"，实际由 priority 8 的 Luna 服务；Reserve（priority 3）同样落到 Luna。
2. **档位不生效**：`ultra` 服务端不认，`priority` 速度档被静默忽略。
3. **并发时容易拿到空响应**：多会话并发跑会出现"没反应"，很容易被误读成模型变笨。

---

## 七、复现脚本

| 脚本 | 用途 |
|---|---|
| `identity.py` | 全模型身份审计（每模型 N 次）← **核心结论靠它** |
| `clean.py` | 无并发顺序对照（验证过载是否为自身造成） |
| `audit1.py` | 映射 + 安全缓冲头 |
| `audit2.py` | 推理档位 / 速度档位矩阵 |
| `audit3.py` | 速度档位（带节流） |
| `audit4.py` | 全模型能力对照 |
| `emptyrate.py` | 空输出 / 失败率统计（并发条件下） |
| `verify.py` | 失分项原始输出复核 |
| `empty.py` | 空响应完整事件序列抓取 |
| `cx_*.py` | 第一轮 Astra 专项探测脚本 |

运行方式：

```bash
python3 identity.py     # 需要 ~/.codex/auth.json 中的有效 token
```

