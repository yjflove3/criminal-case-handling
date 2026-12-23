---
name: lawyer-review-delivery
description: |
  律师需要把已阅材料组织成内部审查报告，或准备阅卷后向已核授权对象的进展通报和任务分工时使用；仅处理实际已给材料，不自动发出文书或披露原卷。
metadata:
  cangjie.generated-by: cangjie-tools v2.5.0
  cangjie.variant: single
  cangjie.bundle-id: bundle.src000534.review-delivery
  cangjie.capability-count: 2
  cangjie.entrypoint-count: 1
---
# 律师阅卷报告与阅后通报方法 — 已读文章的两项方法入口

## 触发与不触发

**适用**：律师内部审查报告或阅后通报准备任务（见下方路由表的意图列）。
**不适用**：
- 不作机关审查决定、最终辩护意见或自动案卷交付

## 核心原则（常驻速览，概览类问题读到这里即可回答）

1. 指控、材料、本人说法和律师评价分开
2. 范围与未知如实记录
3. 内部报告和对外通报权限分开

## 能力路由（先读本表，按意图加载 1 张能力卡）

| 用户意图 | 先读 | 补读/备注 |
|---|---|---|
| 律师内部审查报告；阅卷报告；争点报告与后续工作 | references/capabilities/lawyer-review-report.md | — |
| 阅卷后通报；阅后接待；向委托人反馈阅卷进展 | references/capabilities/post-review-brief.md | — |

**非能力类查询**：
- 本批来源与核验范围 → references/overview.md
- 术语解释 → references/glossary.md
- 决策规则速查（不需要原文依据时） → references/cheatsheet.md
- 完整意图与关键词索引（本表未覆盖的意图先查这里） → references/capability-index.md

## 加载规则

- 每次任务先读本文件，再按路由表加载 **1** 张能力卡；任务明确跨域时最多加载 2 张。
- 来源范围类问题不加载能力卡，用「核心原则」与 overview.md 回答。
- 路由表与 capability-index.md 都无法命中的意图，明确告知超出这两项方法范围，不要硬套。

## 边界与判停

- 缺材料停止该项事实判断；授权或可披露范围不明停止该部分对外稿，仍可交内部缺项清单
