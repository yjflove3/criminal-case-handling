#!/bin/bash
# 案卷 PDF 批量转 Markdown（OpenDataLoader）+ 可续跑 + 完整性校验
#
# 用法：
#   bash batch_odl.sh <案卷目录> [输出目录]
#
# 说明：
#   - 逐卷转换，已存在的 md 自动跳过 → 中断后重跑即断点续传
#   - 每卷记录起止时间与字节数到 转换日志.txt
#   - 转换完自动用 pdfinfo 页数做完整性校验，生成 校验清单.md
#
# 依赖：~/.clacky/bin/odl（OpenDataLoader）、pdfinfo（poppler）

set -u
SRC="${1:?用法: bash batch_odl.sh <案卷目录> [输出目录]}"
SRC="${SRC%/}"
OUT="${2:-$SRC/01_提取结果/md_raw}"
LOG="$(dirname "$OUT")/转换日志.txt"
mkdir -p "$OUT"
: > "$LOG"

cd "$SRC" || { echo "无法进入 $SRC"; exit 1; }

total=$(ls *.pdf 2>/dev/null | wc -l | tr -d ' ')
if [ "$total" -eq 0 ]; then echo "目录内没有 PDF：$SRC"; exit 1; fi

i=0
for f in *.pdf; do
  i=$((i+1))
  name="${f%.pdf}"
  if [ -s "$OUT/$name.md" ]; then
    echo "[$i/$total] skip $name" | tee -a "$LOG"
    continue
  fi
  echo "[$i/$total] start $name $(date +%H:%M:%S)" | tee -a "$LOG"
  "$HOME/.clacky/bin/odl" "$f" -f markdown -o "$OUT" -q >>"$LOG" 2>&1
  echo "[$i/$total] done  $name $(date +%H:%M:%S) bytes=$(wc -c < "$OUT/$name.md" 2>/dev/null)" | tee -a "$LOG"
done

# ---- 完整性校验：页数 vs 提取字符数 ----
check="$(dirname "$OUT")/校验清单.md"
{
  echo "# 卷宗转换完整性校验"
  echo
  echo "| 卷名 | PDF 页数 | md 字节 | 每页字符数 | 判定 |"
  echo "| --- | --- | --- | --- | --- |"
  for f in *.pdf; do
    name="${f%.pdf}"
    pages=$(pdfinfo "$f" 2>/dev/null | awk '/^Pages/{print $2}')
    [ -z "${pages:-}" ] && pages="?"
    bytes=$(wc -c < "$OUT/$name.md" 2>/dev/null | tr -d ' ')
    [ -z "${bytes:-}" ] && bytes=0
    per="?"
    verdict="❌ 缺失"
    if [ "$bytes" -gt 0 ]; then
      if [ "$pages" != "?" ] && [ "$pages" -gt 0 ] 2>/dev/null; then
        per=$(( bytes / pages ))
        # 中文卷宗正文每页通常 400~2000 字节；<150 基本可判定为只抽到水印/图片引用
        if [ "$per" -lt 150 ]; then verdict="⚠️ 疑无文字层，需OCR"; else verdict="✅"; fi
      else
        verdict="✅（页数未知）"
      fi
    fi
    echo "| $name | $pages | $bytes | $per | $verdict |"
  done
} > "$check"

echo "ALL DONE $(date +%H:%M:%S) → 校验清单: $check" | tee -a "$LOG"
