# 案件续阅与页码检索

适用于本地案卷形成的办案成果、持续跟踪或分批处理的案件。按[文件输出规则](modeC_case_handling.md#六文件输出规则)确定案件根目录和成果位置：默认以用户提供的案件资料来源文件夹为根，成果保存于其 `办案成果/`；用户另指定成果位置时直接写入指定位置，不再自动追加子目录，案件根目录仍用于续办状态。材料仅在混有其他案件的通用下载目录时，以该父目录内 `办案成果/案件_.../` 为本案隔离根目录，成果和入口直接放在其中，`--case-dir` 也指向该隔离根目录，不能让多案共用下载目录下的 `.criminal-case`。新建续办状态时以确定的案件根目录为 `--case-dir`；已有状态在别处时先复用并核对，确需迁移则连同缓存、来源指纹和交付路径一致迁移，在旧位置留去向，避免并行维护两套当前状态。普通问答仍在对话交付，真实案件资料不自动进入共享知识库或技能分发包。

## 继续已有案件

先运行 `status`，读取当前阶段、版本、覆盖、依赖复核提醒和待办，再定向读 `.criminal-case/state.json` 中所需证据及争点。该文件包含各次更新事件；不要把整份状态和全部原卷反复放进上下文。编号沿用，不跨案件合并同名人物或证据。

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

## 证据变化后复核争点和成果

`status`在`dependency_reviews`按issues、deliverables列出记录状态，并把需处理项放入warnings：

| 状态 | 含义与后续 |
|---|---|
| `dependency_current` | 登记时采用的依赖仍与当前记录一致；不表示事实真实、法律有效或新材料已经核尽 |
| `needs_review` | 证据、文字、法源记录、依赖争点或成果文件变化；按原因复核受影响部分 |
| `dependencies_unregistered` | 旧记录或当前记录尚未登记所采用依赖，不能当成已经复核；实际核后补记 |

证据和法源记录内容变化会更新record_revision；内容相同的重存不扩大影响。争点用evidence_ids、legal_source_ids，成果可用issue_ids或直接登记evidence_ids、legal_source_ids。这些编号必须已存在；同一检查点先更新证据与法源，再更新争点和成果。

完成实际复核后，在相应记录内添加`review_dependencies: true`。脚本按当前依赖保存版本快照，并为成果绑定复核时的文件路径和指纹；普通重存、换成果路径、仅更新证据或只改变status文字不会解除旧依赖提醒。下面是替换占位编号和路径后的更新示例，记录正文须保留本案实际内容：

```json
{
  "issues": {
    "I001": {
      "question": "本次实际复核的命题",
      "evidence_ids": ["E001"],
      "legal_source_ids": ["L001"],
      "conclusion": "实际复核所得结论及成立条件",
      "status": "按实际情况填写",
      "review_dependencies": true
    }
  },
  "deliverables": {
    "D001": {
      "path": "/实际案件目录/办案成果/已复核报告.md",
      "purpose": "本次实际成果",
      "issue_ids": ["I001"],
      "review_dependencies": true
    }
  }
}
```

没有引用法源时省略legal_source_ids；未形成成果时省略deliverables。同一编号的更新替换该记录正文，要保留仍有效的字段；record_revision及dependency_snapshot由脚本维护，不能手填新值冒称复核。已有记录的旧快照会保留，只有显式实际复核才换新快照。原件/OCR仍变化或依赖争点尚未复核时，脚本拒绝确认该项；保存完整性不能替代专业核查。

旧schema_version=1状态继续读取，`status`不写盘。第一次成功变更前，脚本将原状态保存在`.criminal-case/backups/state-before-dependency-tracking.json`，之后保留该备份，并登记dependency_tracking_version=1。无需批量迁移真实案件；恢复应连同所需缓存及来源版本核对，不覆盖正在使用的当前状态。

提醒只沿已登记依赖传递。全新材料是否影响旧争点、地域/时点变化、法源内容在网上变化但尚未更新登记，都仍需实际核查；无提示不能被表述为全案结论有效。旧成果保留，实际复核或改稿完成后逐项解除提醒，不自动改写判断或代为提交。

## 中断后的最小交接

交接在已有案件记录中写：末次核验时间、案件目录、当前revision与阶段、实际核读范围、关键证据/争点编号、现有成果路径、影响后续工作的用户决定及理由、未决条件和下一批具体入口。用路径或编号引用已有底稿，不复制整卷和完整聊天，也不创建另一份“当前状态”。下次先核源指纹、阶段及决定是否仍适用，不靠对话记忆宣称全卷已读。路径不可访问时交付当前可核部分，不虚称恢复旧事实；已有可执行下一步时继续办理。

此补充借鉴 Matt Pocock 的 [handoff](https://github.com/mattpocock/skills/blob/main/skills/productivity/handoff/SKILL.md)，适配为本案持久记录；长期记忆只留必要摘要及定位，不写案件原文。
