#!/usr/bin/env python3
"""Inventory WorkBuddy Cangjie capabilities without installing or executing them."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import stat

DEFAULT_ROOT = (
    Path.home() / "人生资产" / "01-信息箱" / "书籍" / "02-法律法学与法治"
)
DEFAULT_REGISTRY = Path(__file__).resolve().parents[1] / "references" / "cangjie-adoptions.json"
BUNDLE_ID = re.compile(r"bundle\.[a-z0-9-]+")
CAPABILITY_ID = re.compile(r"cap\.[a-z0-9-]+\.[a-z0-9-]+")
CARD_PATH = re.compile(r"cards/[a-z0-9-]+\.md")
RESOURCE_PATH = re.compile(r"resources/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*")
SHA256 = re.compile(r"[0-9a-f]{64}")
STATUSES = {"active", "deprecated", "merged", "split"}


def validate_key(record):
    if not isinstance(record, dict):
        raise ValueError("记录必须是映射")
    bundle_id = record.get("bundle_id")
    capability_id = record.get("capability_id")
    revision = record.get("revision")
    if not isinstance(bundle_id, str) or not BUNDLE_ID.fullmatch(bundle_id):
        raise ValueError("无效 bundle_id")
    if not isinstance(capability_id, str) or not CAPABILITY_ID.fullmatch(capability_id):
        raise ValueError("无效 capability_id")
    if type(revision) is not int or revision < 1:
        raise ValueError("revision 必须是正整数")
    return bundle_id, capability_id


def fingerprint(record):
    return record["card_sha256"], tuple(sorted(record["resources_sha256"].items()))


def read_registry(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("adoptions"), list):
        raise ValueError("采用登记需包含 adoptions 列表")
    reviews = raw.get("reviews", [])
    if not isinstance(reviews, list):
        raise ValueError("验收登记的 reviews 必须为列表")
    registry = {}
    groups = (
        (raw["adoptions"], {"adopted"}, "adopted"),
        (reviews, {"reference_only", "held_for_review"}, None),
    )
    for records, allowed, default in groups:
        for record in records:
            key = validate_key(record)
            disposition = record.get("status", default)
            if not isinstance(disposition, str) or disposition not in allowed:
                raise ValueError(f"登记含无效验收结论: {key}")
            card_hash = record.get("card_sha256")
            resource_hashes = record.get("resources_sha256", {})
            if not isinstance(card_hash, str) or not SHA256.fullmatch(card_hash):
                raise ValueError(f"登记缺少有效卡片指纹: {key}")
            if not isinstance(resource_hashes, dict) or any(
                not RESOURCE_PATH.fullmatch(name) or not isinstance(digest, str) or not SHA256.fullmatch(digest)
                for name, digest in resource_hashes.items()
            ):
                raise ValueError(f"登记含无效资源指纹: {key}")
            by_revision = registry.setdefault(key, {})
            signature = fingerprint({**record, "resources_sha256": resource_hashes})
            revision = record["revision"]
            decision = signature, disposition
            if revision in by_revision and by_revision[revision] != decision:
                raise ValueError(f"同一登记键/版本有不同指纹或结论: {key} r{revision}")
            by_revision[revision] = decision
    return registry


def regular_file(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"需要常规文件: {path}")
    return path


def hash_text_file(root, relative, pattern):
    if not isinstance(relative, str) or not pattern.fullmatch(relative):
        raise ValueError(f"无效 Bundle 相对文件路径: {relative!r}")
    path = root
    for part in relative.split("/"):
        path = path / part
        if path.is_symlink():
            raise ValueError(f"Bundle 内不准使用符号链接: {relative}")
    data = regular_file(path).read_bytes()
    if b"\x00" in data:
        raise ValueError(f"不支持二进制文件: {relative}")
    data.decode("utf-8")
    return hashlib.sha256(data).hexdigest()


def strings(values):
    return [value for value in values if isinstance(value, str)] if isinstance(values, list) else []


def evidence_metadata(source_evidence):
    picked = []
    if isinstance(source_evidence, list):
        for item in source_evidence:
            if not isinstance(item, dict):
                continue
            fields = {
                field: value for field in ("source_id", "version_id", "location", "chunk_ids")
                if isinstance(value := item.get(field), str)
                or (field == "chunk_ids" and isinstance(value, list)
                    and all(isinstance(chunk, str) for chunk in value))
            }
            if fields:
                picked.append(fields)
    return picked


def read_capability(path, bundle_id, capability, book):
    if not isinstance(capability, dict):
        raise ValueError("能力条目必须是映射")
    key = validate_key({**capability, "bundle_id": bundle_id})
    upstream_status = capability.get("status")
    if upstream_status not in STATUSES:
        raise ValueError(f"无效能力状态: {upstream_status!r}")
    card = capability.get("card")
    resources = capability.get("resources", [])
    if not isinstance(resources, list) or any(not isinstance(item, str) for item in resources):
        raise ValueError("resources 必须是相对文件路径列表")
    if len(set(resources)) != len(resources):
        raise ValueError("resources 路径重复")
    card_hash = hash_text_file(path.parent, card, CARD_PATH)
    resource_hashes = {
        item: hash_text_file(path.parent, item, RESOURCE_PATH) for item in sorted(resources)
    }
    promotion = capability.get("promotion")
    return {
        "bundle_id": key[0],
        "capability_id": key[1],
        "revision": capability["revision"],
        "upstream_status": upstream_status,
        "title": capability.get("title") if isinstance(capability.get("title"), str) else None,
        "book": book,
        "destination": (promotion.get("destination") if isinstance(promotion, dict)
                        and promotion.get("destination") in ("router", "promoted") else None),
        "source_evidence": evidence_metadata(capability.get("source_evidence")),
        "intents": strings(capability.get("intents")),
        "keywords": strings(capability.get("keywords")),
        "supersedes": strings(capability.get("supersedes")),
        "merged_into": capability.get("merged_into") if isinstance(capability.get("merged_into"), str) else None,
        "split_into": strings(capability.get("split_into")),
        "bundle_path": str(path),
        "card_path": str(path.parent / card),
        "card_sha256": card_hash,
        "resources_sha256": resource_hashes,
    }


def load_bundle(path, yaml, errors):
    raw = yaml.safe_load(regular_file(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or type(raw.get("schema_version")) is not int or raw["schema_version"] != 1:
        raise ValueError("仅支持 schema_version: 1 的仓颉 Bundle")
    bundle_id = raw.get("bundle_id")
    if not isinstance(bundle_id, str) or not BUNDLE_ID.fullmatch(bundle_id):
        raise ValueError("无效 Bundle ID")
    if not isinstance(raw.get("capabilities"), list) or not raw["capabilities"]:
        raise ValueError("Bundle 缺少非空 capabilities 列表")
    book = raw.get("book")
    book = {
        field: book[field] for field in ("title", "author", "source_pack", "baseline_tag")
        if isinstance(book, dict) and isinstance(book.get(field), str)
    }
    records = []
    invalid_keys = set()
    for index, capability in enumerate(raw["capabilities"], 1):
        try:
            records.append(read_capability(path, bundle_id, capability, book))
        except (TypeError, ValueError, OSError) as exc:
            capability_id = capability.get("capability_id") if isinstance(capability, dict) else None
            if isinstance(capability_id, str) and CAPABILITY_ID.fullmatch(capability_id):
                invalid_keys.add((bundle_id, capability_id))
            errors.append({"path": str(path), "entry": index, "error": str(exc)})
    metadata = {"path": str(path), "bundle_id": bundle_id, "book": book, "valid_entries": len(records)}
    return metadata, records, invalid_keys


def collect_paths(bundles, roots, errors):
    paths = list(bundles)
    if not bundles and not roots:
        if DEFAULT_ROOT.is_dir():
            paths.extend(sorted(DEFAULT_ROOT.glob("*/能力线/.cangjie/capabilities/verified.yaml")))
        else:
            errors.append({"path": str(DEFAULT_ROOT), "error": "默认书库不可读"})
    for root in roots:
        if not root.is_dir():
            errors.append({"path": str(root), "error": "扫描根不可读或不是目录"})
            continue
        try:
            if (root / "verified.yaml").is_file():
                paths.append(root / "verified.yaml")
            paths.extend(sorted(root.rglob(".cangjie/capabilities/verified.yaml")))
        except OSError as exc:
            errors.append({"path": str(root), "error": str(exc)})
    # 归口成品优先。其他来源顺序沿用命令行，镜像仍列在各条能力的记录里。
    unique = list(dict.fromkeys(path.expanduser().absolute() for path in paths))
    return sorted(unique, key=lambda path: not path.is_relative_to(DEFAULT_ROOT))


def classify(records, registry, invalid_keys):
    grouped = defaultdict(lambda: defaultdict(list))
    for row in records:
        grouped[(row["bundle_id"], row["capability_id"])][row["revision"]].append(row)
    results = []
    for key, versions in sorted(grouped.items()):
        registered = registry.get(key, {})
        latest_registered = max(registered, default=0)
        latest_adopted = max(
            (revision for revision, (_, disposition) in registered.items() if disposition == "adopted"),
            default=0,
        )
        latest = max(max(versions), latest_registered)
        for revision, rows in sorted(versions.items(), reverse=True):
            distinct = defaultdict(list)
            for row in rows:
                distinct[(row["upstream_status"], fingerprint(row))].append(row)
            registered_decision = registered.get(revision)
            conflict = (
                len(distinct) > 1
                or (registered_decision and any(signature != registered_decision[0] for _, signature in distinct))
                or key in invalid_keys
            )
            first = rows[0]
            if conflict:
                status = "conflict"
            elif first["upstream_status"] != "active" and not latest_adopted:
                status = "skip"
            elif revision < latest:
                status = "historical"
            elif first["upstream_status"] != "active":
                status = "retirement_review"
            elif registered_decision:
                disposition = registered_decision[1]
                status = "unchanged" if disposition == "adopted" else disposition
            elif latest_registered:
                status = "newer_candidate"
            else:
                status = "new_candidate"
            row = {**first, "status": status, "adopted_revision": latest_adopted or None}
            if len(rows) > 1 and len(distinct) == 1:
                mirrors = (item["bundle_path"] for item in rows[1:] if item["bundle_path"] != first["bundle_path"])
                row["mirror_paths"] = list(dict.fromkeys(mirrors))
            if conflict:
                row["variants"] = [{
                    "upstream_status": upstream,
                    "card_sha256": signature[0],
                    "resources_sha256": dict(signature[1]),
                    "bundle_paths": list(dict.fromkeys(item["bundle_path"] for item in variants)),
                } for (upstream, signature), variants in distinct.items()]
                if registered_decision:
                    (card_hash, resource_hashes), disposition = registered_decision
                    prefix = "adopted" if disposition == "adopted" else "reviewed"
                    row[f"{prefix}_card_sha256"] = card_hash
                    row[f"{prefix}_resources_sha256"] = dict(resource_hashes)
                if key in invalid_keys:
                    row["source_validation_failed"] = True
            results.append(row)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, action="append", default=[], help="仓颉 verified.yaml，可重复")
    parser.add_argument("--root", type=Path, action="append", default=[], help="受控扫描根，可重复")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="本地采用登记 JSON")
    args = parser.parse_args()
    registry = args.registry.expanduser().absolute()
    report = {"status": "ok", "registry": str(registry), "bundles": [], "results": [], "summary": {}, "errors": []}
    try:
        import yaml
        registered_capabilities = read_registry(registry)
    except (ImportError, ValueError, OSError) as exc:
        report["status"] = "error"
        report["errors"].append({"path": str(registry), "error": str(exc)})
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1

    records = []
    invalid_keys = set()
    for path in collect_paths(args.bundle, [root.expanduser() for root in args.root], report["errors"]):
        try:
            metadata, entries, invalid = load_bundle(path, yaml, report["errors"])
        except (ValueError, OSError, yaml.YAMLError) as exc:
            report["errors"].append({"path": str(path), "error": str(exc)})
            continue
        report["bundles"].append(metadata)
        records.extend(entries)
        invalid_keys.update(invalid)
    report["results"] = classify(records, registered_capabilities, invalid_keys)
    report["summary"] = dict(sorted(Counter(row["status"] for row in report["results"]).items()))
    if report["errors"]:
        report["status"] = "partial" if report["bundles"] else "error"
    elif not report["bundles"]:
        report["status"] = "no_sources"
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(report["status"] == "error")


if __name__ == "__main__":
    raise SystemExit(main())
