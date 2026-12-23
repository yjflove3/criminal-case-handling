# 案件续阅与页码检索

适用于本地案卷形成的办案成果、持续跟踪或分批处理的案件。按[文件输出规则](modeC_case_handling.md#六文件输出规则)确定案件根目录和成果位置：默认以用户提供的案件资料来源文件夹为根，成果保存于其 `办案成果/`；用户另指定成果位置时直接写入指定位置，不再自动追加子目录，案件根目录仍用于续办状态。材料仅在混有其他案件的通用下载目录时，以该父目录内 `办案成果/案件_.../` 为本案隔离根目录，成果和入口直接放在其中，`--case-dir` 也指向该隔离根目录，不能让多案共用下载目录下的 `.criminal-case`。新建续办状态时以确定的案件根目录为 `--case-dir`；已有状态在别处时先复用并核对，确需迁移则连同缓存、来源指纹和交付路径一致迁移，在旧位置留去向，避免并行维护两套当前状态。普通问答仍在对话交付，真实案件资料不自动进入共享知识库或技能分发包。

## 继续已有案件

先运行 `status`，读取当前阶段、版本、覆盖和待办，再定向读 `.criminal-case/state.json` 中所需证据及争点。该文件包含各次更新事件；不要把整份状态和全部原卷反复放进上下文。编号沿用，不跨案件合并同名人物或证据。

以下命令在技能目录运行，`/实际案件目录`等是占位路径。脚本使用Python 3.9及以上、仅本地文件，不依赖SQL。

```bash
python3 scripts/case_workspace.py --case-dir '/实际案件目录' status
python3 scripts/case_workspace.py --case-dir '/实际案件目录' search '张某 转账' --limit 5
python3 scripts/case_workspace.py --case-dir '/实际案件目录' compare --key '案发到场时间'
```

`search`按空格分隔词全部匹配已提取页，返回原文件、版本、PDF物理页和片段。`compare`比较已登记的同一命题值；不会自行通读全部笔录找尽所有矛盾。先区分事件时间、记录时间、概数、时钟差、直接感知与转述，再判断差异。命中或比较结果显示源变化时先回原件；未命中不能认定不存在。

## 新建、导入和检查点

```bash
python3 scripts/case_workspace.py --case-dir '/实际案件目录' init --case-id '案件代号' --role 律师 --stage 审查起诉
```

新建只写该目录下`.criminal-case`。已存在即拒绝初始化；原卷不改写。状态文件为JSON、原子替换，写入锁和revision防止两个任务覆盖；异常留下锁时先核是否有进程仍在写，确认后才处理锁。它不是团队权限系统，也没有数据库事务或防篡改审计。

PDF使用[既有本地提取器](modeC_case_handling.md#四卷宗数字化)，先按该文档编译。为保证提取前后是同一文件，用包装脚本绑定指纹：

```bash
python3 scripts/extract_case.py --extractor '/实际路径/extract-case-pdf' --source '/实际案件目录/第一卷.pdf' --pages 1-20 --output '/实际案件目录/第一卷-1-20.json'
python3 scripts/case_workspace.py --case-dir '/实际案件目录' ingest --source '/实际案件目录/第一卷.pdf' --extraction '/实际案件目录/第一卷-1-20.json' --expected-revision 1
```

只有提取结果内`source_sha256`等于原文件当前指纹才导入。旧缓存缺该字段时，先核已有提取记录与源版本；不能只给旧缓存填当前指纹便宣称已核对。可确认的旧缓存可复用；不能确认时仅重提所需页。导入可合并同源版本的分批页，不会自动标为已读。OCR页需实际回看原页；表格、金额、姓名、否定词和模糊字句尤其需要核实。

核完本批后写更新JSON，例如（所有编号、版本、页码均须替换为实际值）：

```json
{
  "read": [{"document_id":"DOC-0001", "version":"原文件完整SHA256", "pages":[1,2], "image_checked_pages":[2]}],
  "evidence": {
    "E001": {"type":"证人证言", "summary":"材料实际内容与限度", "comparison_key":"案发到场时间", "value":"约21时", "source_refs":[{"document_id":"DOC-0001","version":"原文件完整SHA256","page":2}]}
  },
  "issues": {"I001":{"question":"待核的实际命题", "evidence_ids":["E001"], "counter_material":"已核反向材料或待核", "status":"待核"}},
  "pending": ["第3页续页未读；需核原视频时钟"]
}
```

```bash
python3 scripts/case_workspace.py --case-dir '/实际案件目录' checkpoint --update '/实际案件目录/本批更新.json' --expected-revision 2
```

revision以最近成功操作返回值为准。状态变更拒绝旧revision；重新读取并合并，不能盲目把数字加一。证据引用页必须已提取且原文件当前；OCR文本变化会使旧阅读标记及引用失效，重新核对。注册引用不等于已经查证属实。

可同批登记`legal_sources`（名称、官方URL、核查日期、适用范围、实际状态）和`deliverables`（已保存文件路径与用途）。登记不是法源自动核验；交付物自动留SHA，后续变化在status提示。状态只记录当前证据正文和历史事件元信息，覆盖前的完整状态需按节点另作备份；旧提取缓存仍保留。查看、提取、核读、已形成结论四种进度分开表达。

## 中断后的最小交接

交接只写：案件目录、当前revision与阶段、实际核读范围、关键证据/争点编号、未决条件和下一批入口。下次先核源指纹及状态，不靠对话记忆宣称全卷已读。路径不可访问时交付当前可核部分，不虚称恢复旧事实。
