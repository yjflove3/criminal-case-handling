---
name: handover-pending-defense-work
description: |
  把已给定的办案记录整理成接手人可复查的阶段交接表。
metadata:
  cangjie.generated-by: cangjie-tools v2.5.0
  cangjie.variant: single
  cangjie.bundle-id: bundle.defense.handover-pending-defense-work
  cangjie.capability-count: 1
  cangjie.entrypoint-count: 1
---
# 阶段交接未决事项

## 触发与不触发

**适用**：把已给定的办案记录整理成接手人可复查的阶段交接表。
**不适用**：
- 案件结论和对外提交

## 核心原则（常驻速览，概览类问题读到这里即可回答）

1. 保留来源
2. 标明缺项

## 能力路由（先读本表，按意图加载 1 张能力卡）

| 用户意图 | 先读 | 补读/备注 |
|---|---|---|
| 把已给定的办案记录整理成接手人可复查的阶段交接表。 | references/capabilities/handover-pending-defense-work.md | — |

**非能力类查询**：
- 方法出处和适用范围 → references/overview.md
- 术语解释 → references/glossary.md
- 决策规则速查（不需要原文依据时） → references/cheatsheet.md
- 完整意图与关键词索引（本表未覆盖的意图先查这里） → references/capability-index.md

## 加载规则

- 每次任务先读本文件，再按路由表加载 **1** 张能力卡；任务明确跨域时最多加载 2 张。
- 如需回查出处和适用范围，先读 references/overview.md。
- 路由表与 capability-index.md 都无法命中的意图，明确告知超出此任务范围，不要硬套。

## 边界与判停

- 关键输入缺失则列缺项
