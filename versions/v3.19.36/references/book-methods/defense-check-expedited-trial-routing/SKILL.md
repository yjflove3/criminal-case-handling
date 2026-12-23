---
name: check-expedited-trial-routing
description: |
  核对速裁适用、排除和审理中转换条件，输出带依据的核查表和待确认事项。
metadata:
  cangjie.generated-by: cangjie-tools v2.5.0
  cangjie.variant: single
  cangjie.bundle-id: bundle.defense.check-expedited-trial-routing
  cangjie.capability-count: 1
  cangjie.entrypoint-count: 1
---
# 速裁适用与转换核查

## 触发与不触发

**适用**：核对速裁适用、排除和审理中转换条件，输出带依据的核查表和待确认事项。
**不适用**：
- 案件结论和对外提交

## 核心原则（常驻速览，概览类问题读到这里即可回答）

1. 保留来源
2. 标明缺项

## 能力路由（先读本表，按意图加载 1 张能力卡）

| 用户意图 | 先读 | 补读/备注 |
|---|---|---|
| 核对速裁适用、排除和审理中转换条件，输出带依据的核查表和待确认事项。 | references/capabilities/check-expedited-trial-routing.md | — |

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
