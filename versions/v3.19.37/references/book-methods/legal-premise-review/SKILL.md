---
name: legal-premise-review
description: |
  对已有法律争点审查规范解释、证据事实和逐项涵摄，输出内部底稿及有限说理改写；不替代现行法检索或真实案件裁判。
metadata:
  cangjie.generated-by: cangjie-tools v2.5.0
  cangjie.variant: single
  cangjie.bundle-id: bundle.legal-premise-review
  cangjie.capability-count: 1
  cangjie.entrypoint-count: 1
---
# 法律争点分层审稿入口

## 触发与不触发

**适用**：对已提供的法律争点、规则及事实材料分层审稿，仅覆盖本专题方法。
**不适用**：
- 确定真实案件罪名刑期
- 无原文进行规范检索
- 纯证据可采性判断

## 核心原则（常驻速览，概览类问题读到这里即可回答）

1. 规则、事实、连接分别论证
2. 未知不得改成事实
3. 刑事解释受罪刑法定约束

## 能力路由（先读本表，按意图加载 1 张能力卡）

| 用户意图 | 先读 | 补读/备注 |
|---|---|---|
| 辩护词如何论证一个争点；检查法律解释与事实是否对应；填写规范事实涵摄底稿 | references/capabilities/premise-review.md | — |

**非能力类查询**：
- 本包范围及来源概览 → references/overview.md
- 术语解释 → references/glossary.md
- 决策规则速查（不需要原文依据时） → references/cheatsheet.md
- 完整意图与关键词索引（本表未覆盖的意图先查这里） → references/capability-index.md

## 加载规则

- 每次任务先读本文件，再按路由表加载 **1** 张能力卡；任务明确跨域时最多加载 2 张。
- 概览/书名类问题不加载能力卡，用「核心原则」与 overview.md 回答。
- 路由表与 capability-index.md 都无法命中的意图，明确告知超出本方法范围，不要硬套。

## 边界与判停

- 无问题和材料只列最小输入
- 缺关键规范或证据不作确定法律后果
