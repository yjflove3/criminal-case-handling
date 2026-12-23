#!/usr/bin/env python3
"""Read-only lookup and integrity checks for the shared criminal-law library."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys


DEFAULT_ROOT = Path(os.environ.get("CRIMINAL_LAW_LIBRARY", str(Path.home() / "人生资产/002-创作资产/法律知识卡片")))
INDEX_NAME = "00-共享成果索引.json"
ROLES = ("公安", "检察官", "法官", "律师")
STATUSES = {"reference_unverified", "existing_adopted", "workflow_reference",
            "template_working_draft", "outline_reference", "index_only",
            "candidate", "held_for_review", "reference_only",
            "source_read_legal_dependencies_scoped", "source_text_reference",
            "source_reviewed_legal_dependencies_scoped", "full_source_read_legal_check_scoped",
            "source_read_reference_only", "reuse_unchanged"}


def target_path(root, record):
    path = Path(record["path"]).expanduser()
    return path if path.is_absolute() else root / path


def inspect_record(root, record):
    path = target_path(root, record)
    if not path.is_file():
        return "missing"
    expected = record.get("sha256")
    if expected and hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        return "changed"
    return "current" if expected else "untracked"


def load_search_records(root, records, include_archive=False, include_sources=False):
    """Add derived file discovery without changing registered review states."""
    records = [r for r in records if include_sources or r.get("kind") != "source"]
    catalog = root / "00-文件目录.json"
    if not catalog.exists():
        return records
    data = json.loads(catalog.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("records"), list):
        raise ValueError("不支持的文件目录结构")
    primary_paths = {str(target_path(root, rec)) for rec in records}
    additions = [rec for rec in data["records"]
                 if (include_archive or not rec.get("historical"))
                 and (include_sources or not rec.get("source_file"))
                 and str(target_path(root, rec)) not in primary_paths]
    return records + additions


def search(root, records, query, role, kind, limit, record_id=None, system=None):
    terms = query.casefold().split()
    rules = json.loads((Path(__file__).resolve().parents[1] / "references/search-intents.json").read_text())["rules"]
    intents = [r for r in rules if all(any(word in query for word in group) for group in r["groups"])]
    expanded = list(dict.fromkeys(t.casefold() for r in intents for t in r["terms"]))
    preferred = {i.casefold() for r in intents for i in r["prefer"]}
    found = []
    for record in records:
        if system and record.get("system") != system:
            continue
        aliases = record.get("legacy_ids", []) + record.get("aliases", [])
        identifiers = [str(record["id"]).casefold(), *(str(x).casefold() for x in aliases)]
        if record_id and record_id.casefold() not in identifiers:
            continue
        record_kind = "method" if record["kind"] == "method_reference" else record["kind"]
        if kind and record_kind != kind:
            continue
        roles = record.get("roles", [])
        # Unclassified records remain discoverable, with their uncertainty shown.
        if role and roles and role not in roles:
            continue
        fields = (record["id"], record["title"], record.get("tasks", []),
                  record.get("keywords", []), record.get("stages", []), aliases)
        haystack = json.dumps(fields, ensure_ascii=False).casefold()
        matches = sum(term in haystack for term in terms)
        expansion_matches = sum(term in haystack for term in expanded)
        preference = bool(preferred.intersection(identifiers))
        if terms and not (matches or expansion_matches or preference):
            continue
        role_rank = 1 if role in roles else 0
        stable_ids = [str(record['id']).casefold(), *(str(x).casefold() for x in record.get('legacy_ids', []))]
        exact_id = 1 if query.casefold().strip() in stable_ids else 0
        title = record['title'].casefold()
        exact_title = query.casefold().strip() == title
        title_matches = sum(term in title for term in terms)
        found.append((exact_id, 100 * preference + 30 * exact_title + 4 * title_matches + 3 * matches + expansion_matches, role_rank, record))
    found.sort(key=lambda row: (-row[0], -row[1], bool(row[3].get("catalog_only")), -row[2], row[3]["id"]))
    results = []
    for _, _, _, record in found[:limit]:
        integrity = inspect_record(root, record)
        item = {key: record.get(key) for key in (
            "id", "kind", "title", "roles", "actor", "status", "section",
            "role_uses", "source_registry", "registration_key", "source_note", "path_purpose",
            "runtime_path", "runtime_sha256", "capability_id", "revision", "legacy_ids", "aliases",
            "original_path", "catalog_only", "historical", "system", "card_group", "content_role", "parent_id",
            "source_ids", "professional_anchor_id", "related_card_ids") if key in record}
        if record.get("use_note"):
            item["reference_note"] = record["use_note"]
        item.update(path=str(target_path(root, record)), integrity=integrity)
        item["role_mapping"] = "mapped" if record.get("roles") else "needs_review"
        item["use_note"] = (
            "目标缺失；不能据此宣称已调用。" if integrity == "missing" else
            "正文已变化；回读差异、角色边界及原验收状态后使用。" if integrity == "changed" else
            "待核或仅参考记录，不作为已验收方法调用；回查原评审意见。" if record.get("status") in {"candidate", "held_for_review", "reference_only"} else
            "来源已读或原方法复用记录；不等于新增方法准入或全部法源已核，须查具体范围。" if record.get("status") in {"source_read_legal_dependencies_scoped", "source_text_reference", "source_reviewed_legal_dependencies_scoped", "full_source_read_legal_check_scoped", "source_read_reference_only", "reuse_unchanged"} else
            "检索命中不等于现行法源核查或方法测试；先读正文及状态。")
        if record.get("runtime_path"):
            runtime = {"path":record["runtime_path"], "sha256":record.get("runtime_sha256")}
            item["runtime_integrity"] = inspect_record(root, runtime)
            if item["runtime_integrity"] in {"missing", "changed"}:
                item["use_note"] += " 运行正文缺失或与登记不同；先核差异，勿把归档副本当作当前运行版。"
        results.append(item)
    return {"matched": len(found), "returned": len(results), "results": results,
            "query_expansions": [{"intent":r["name"],"terms":r["terms"],"note":r["note"]} for r in intents],
            "fallback": "无合适结果时查00-总索引.md与对应主题索引；角色未标注不表示不适用。"}


def check(root, records):
    seen = set()
    errors = []
    changed = []
    for record in records:
        identity = record.get("id")
        if not identity or identity in seen:
            errors.append({"id": identity, "issue": "missing_or_duplicate_id"})
        seen.add(identity)
        if not all(record.get(k) for k in ("kind", "title", "path", "status")):
            errors.append({"id": identity, "issue": "required_field_missing"})
        if "path" not in record:
            continue
        if any(role not in ROLES for role in record.get("roles", [])):
            errors.append({"id": identity, "issue": "unknown_role"})
        if record.get("status") not in STATUSES:
            errors.append({"id": identity, "issue": "unknown_status"})
        integrity = inspect_record(root, record)
        if integrity == "missing":
            errors.append({"id": identity, "issue": "missing_target"})
        elif integrity == "changed":
            changed.append(identity)
    return {"record_count": len(records), "errors": errors, "changed": changed,
            "scope": "文件、唯一编号与登记指纹；不核验法律效力、语义归类或方法质量。"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("search", "check"))
    parser.add_argument("query", nargs="?", default="", help="用空格分隔检索词，例如：取保 申请")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--role", choices=ROLES)
    parser.add_argument("--system", choices=("LAW", "PRACTICE"), help="按已登记的两类卡型筛选；不自动推断未标类型")
    parser.add_argument("--kind", choices=("card", "method", "template", "workflow", "book", "collection", "document", "report", "index", "source"))
    parser.add_argument("--include-archive", action="store_true", help="同时查询历史稿目录，保留未核状态")
    parser.add_argument("--include-sources", action="store_true", help="同时查询原件、缓存与附件文件名")
    parser.add_argument("--id", dest="record_id")
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.limit <= 50:
        parser.error("--limit 必须在1至50之间")
    root = args.root.expanduser().resolve()
    try:
        data = json.loads((root / INDEX_NAME).read_text(encoding="utf-8"))
        if data.get("schema_version") != 1 or not isinstance(data.get("records"), list):
            raise ValueError("不支持的共享索引结构")
        if args.command == "check":
            result = check(root, data["records"])
        else:
            records = load_search_records(root, data["records"], args.include_archive, args.include_sources or args.kind == "source" or bool(args.record_id))
            result = search(root, records, args.query, args.role, args.kind,
                            args.limit, args.record_id, args.system)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result.get("errors") or result.get("changed") else 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"error": str(exc), "root": str(root)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
