#!/usr/bin/env ruby
# frozen_string_literal: true
# 案卷 Markdown 清洗：去水印、还原中文字间空格
#
# 用法：
#   ruby clean_md.rb <输入目录> <输出目录> [水印词]
#   例：ruby clean_md.rb .../md_raw .../md "龙岗区院"
#
# 为什么需要：
#   OpenDataLoader 用 PDFBox 抽取文字，会把页边水印一并抽出（如「龙岗区院」逐行重复），
#   同时 PDF 字间距被还原成空格（「犯 罪 嫌 疑 人」）。不清理则正文不可读、不可检索。
#   注意：清洗只针对 Markdown 文本，不改动原 PDF；核对原文时回查 PDF 页码。

require 'fileutils'

src = ARGV[0] or abort('用法: ruby clean_md.rb <输入目录> <输出目录> [水印词]')
dst = ARGV[1] or abort('用法: ruby clean_md.rb <输入目录> <输出目录> [水印词]')
watermark = ARGV[2] || '龙岗区院'

# 水印可能出现繁体「⻰」（部首形式），统一构造正则
wm_chars = watermark.chars
wm_chars[0] = "[⻰龙]" if wm_chars[0] == '龙'
WM = Regexp.new(wm_chars.join)

FileUtils.mkdir_p(dst)
cjk = '\u4e00-\u9fa5'

Dir.glob(File.join(src, '*.md')).sort.each do |path|
  raw = File.read(path, encoding: 'UTF-8')
  out_lines = []

  raw.each_line do |line|
    # 1) 行内水印直接抹掉
    cleaned = line.gsub(WM, '')

    # 2) 抹掉后只剩空白/标点 → 该行是纯水印行，丢弃
    next if cleaned.strip.empty?

    # 3) 字间空格还原：同一行若出现 3 处以上「汉字/数字 空格 汉字/数字」，判定为被打散的正文
    #    （表格与列表行以 - | # 开头，跳过压缩以保住列结构）
    unless cleaned.start_with?('-', '|', '#')
      pairs = cleaned.scan(/(?<=[#{cjk}0-9])\s(?=[#{cjk}0-9])/).size
      if pairs >= 3
        cleaned = cleaned.gsub(/(?<=[#{cjk}0-9])\s(?=[#{cjk}0-9])/, '')
        cleaned = cleaned.gsub(/(?<=[#{cjk}0-9])\s(?=[：，。；、！？（）《》])/, '')
        cleaned = cleaned.gsub(/(?<=[：，。；、！？（）《》])\s(?=[#{cjk}0-9])/, '')
      end
    end

    # 4) 连续空白压缩；保留行首缩进语义（列表/表格）
    cleaned = cleaned.sub(/[ \t]{2,}/, ' ') unless cleaned.start_with?('|', '-', '#', ' ')

    out_lines << cleaned.rstrip
  end

  # 5) 折叠连续空行
  text = out_lines.join("\n").gsub(/\n{3,}/, "\n\n")
  File.write(File.join(dst, File.basename(path)), text, encoding: 'UTF-8')
  puts "#{File.basename(path)}  #{raw.length} → #{text.length} chars"
end
