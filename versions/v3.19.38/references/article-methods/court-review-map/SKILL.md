---
name: court-review-map
description: |
  法官及依法参与审理辅助工作的人员需要把已给案情、争点或程序材料整理为可回查的内部审理导图时使用；输出有来源和状态的节点、关系、未决事项及版本，不作裁判。
metadata:
  cangjie.generated-by: cangjie-tools v2.5.0
  cangjie.variant: single
  cangjie.bundle-id: bundle.src000534.court-review-map
  cangjie.capability-count: 1
  cangjie.entrypoint-count: 1
---
# 已读文章的审理材料导图方法 — 已读文章方法入口

## 触发与不触发

**适用**：法官内部审理材料组织任务（见下方路由表的意图列）。
**不适用**：
- 不替代单项证据评价、律师庭审展示、裁判文书制作

## 核心原则（常驻速览，概览类问题读到这里即可回答）

1. 先做有来源的节点表，再作按需视图
2. 主张、材料和评估分开
3. 反向资料与未知保留

## 能力路由（先读本表，按意图加载 1 张能力卡）

| 用户意图 | 先读 | 补读/备注 |
|---|---|---|
| 审判导图；法官审理材料导图；庭前准备流程图 | references/capabilities/court-review-map.md | — |

**非能力类查询**：
- 文章作者/来源与范围 → references/overview.md
- 术语解释 → references/glossary.md
- 决策规则速查（不需要原文依据时） → references/cheatsheet.md
- 完整意图与关键词索引（本表未覆盖的意图先查这里） → references/capability-index.md

## 加载规则

- 每次任务先读本文件，再按路由表加载 **1** 张能力卡；任务明确跨域时最多加载 2 张。
- 来源概览类问题不加载能力卡，用「核心原则」与 overview.md 回答。
- 路由表与 capability-index.md 都无法命中的意图，明确告知超出本方法范围，不要硬套。

## 边界与判停

- 无材料只交输入清单；缺来源或日期时停止相应事实与程序推断，保留可支持的部分
