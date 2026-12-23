---
name: sequence-defense-review
description: |
  根据当前指控、核过的材料和本人意见，按事实、定性、量刑为每项指控整理主位、条件性备位和下次复核。
metadata:
  cangjie.generated-by: cangjie-tools v2.5.0
  cangjie.variant: single
  cangjie.bundle-id: bundle.defense.youxiao-xingbian-three.sequence-defense-review
  cangjie.capability-count: 1
  cangjie.entrypoint-count: 1
---
# 按指控整理事实、定性和量刑方案

## 触发与不触发

**适用**：根据当前指控、核过的材料和本人意见，按事实、定性、量刑为每项指控整理主位、条件性备位和下次复核。
**不适用**：
- 已有确定的审前请求，只需配依据和卷页，转 M-PR07-01。
- 只复算一项既有量刑建议，转 PR09-35、WS-PR09-06。
- 只回应庭上第二轮新增主张，转 M-PR09-03。各转接编号从刑事辩护实操卡框架的方法目录查。

## 核心原则（常驻速览，概览类问题读到这里即可回答）

1. 按每项指控核事实范围、适用要件和量刑前提
2. 新事实回到受影响的前提，已核与待核分别记

## 能力路由（先读本表，按意图加载 1 张能力卡）

| 用户意图 | 先读 | 补读/备注 |
|---|---|---|
| 根据当前指控、核过的材料和本人意见，按事实、定性、量刑为每项指控整理主位、条件性备位和下次复核。 | references/capabilities/sequence-defense-review.md | — |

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

- 只有罪名或笼统案情而无指控命题及材料时，返回最小追问清单。
- 缺本人意见时先写内部条件性方案，留需依法核实的表态。
