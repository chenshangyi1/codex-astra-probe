# Codex Astra Probe & Model Degradation Audit

Codex 后端模型“真身探测”方法论、A/B 探测脚本与全模型降智审计报告。

## 文档

- [Codex模型真身探测-方法论.md](Codex模型真身探测-方法论.md)：探测原理、凭据读取方式与实验设计说明。
- [Codex-Astra-探测报告.md](Codex-Astra-探测报告.md)：GPT-6 Astra 后端模型与 reasoning effort 实测记录。
- [Codex-全模型降智审计报告.md](Codex-全模型降智审计报告.md)：Codex 全模型身份命中率与行为审计结果。

## 脚本说明

脚本默认从运行目录下的 `auth.json`（或本机 `~/.codex/auth.json`）读取当前登录态进行探测，仓库内不包含任何凭据或个人账号信息。
