#!/usr/bin/env python3
"""check_draft.py —— 复习资料成品的机器自查

用法：
    python check_draft.py <文件1> [文件2 ...]

支持 .docx（直接读 word/document.xml，不需要 python-docx）和 .md。
对每份文档输出段落数、表格数、图片数、字符数与违规清单；
发现违规时退出码为 1。

检查项：
  禁词        课堂 / 课上 / 老师 / 板书 / 课件（“课堂优化版”“课堂口径”等版本与口径术语豁免）
  方括号标签  【……】 这类分类标签
  Markdown 列表   行首 "- " "* " "+ " "1. " 等，正文应把编号写进句首
  内联分点    一行里出现“一是／二是”、①②③、（1）（2），应拆成独立段落
  圆点符号    ● •
  盘符路径    正文出现 C:\\ 或 F:\\ 之类路径
  残留标签    <sub> <sup> <b> 等 HTML 标签与 &nbsp;
  占位符      TODO / XXX / 待填 / （待补）
"""

import sys
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

EXEMPT = ("课堂优化版", "课堂口径", "课堂讲解", "课堂录音", "课堂原话")

RULES = [
    ("禁词", "error", re.compile(r"课堂|课上|老师|板书|课件")),
    ("方括号标签", "error", re.compile(r"【[^】]{0,20}】")),
    ("Markdown 列表", "error", re.compile(r"^[\s>]*(?:[-*+]\s+|\d+[.、]\s+)")),
    ("圆点符号", "error", re.compile(r"[●•]")),
    ("盘符路径", "error", re.compile(r"[CcFf]:\\")),
    ("残留标签", "error", re.compile(r"</?[a-zA-Z][^>]*>|&nbsp;|&lt;|&gt;")),
    ("占位符", "error", re.compile(r"TODO|XXX|待填|（待补）")),
]

INLINE_NUMBER = re.compile(r"(一是|二是|三是)|[①②③④⑤⑥⑦⑧⑨]|（[1-9]）")


def read_docx(path):
    """返回 (段落文本列表, 表格数, 图片数)"""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        images = len([n for n in names if n.startswith("word/media/")])
        xml = z.read("word/document.xml")
    root = ET.fromstring(xml)
    paras = []
    for p in root.iter(W + "p"):
        buf = []
        for node in p.iter():
            if node.tag == W + "t" and node.text:
                buf.append(node.text)
            elif node.tag == W + "tab":
                buf.append("\t")
        paras.append("".join(buf))
    tables = len(list(root.iter(W + "tbl")))
    return paras, tables, images


def read_md(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    paras = [ln for ln in lines if ln.strip()]
    tables = len([ln for ln in lines if ln.strip().startswith("|") and ln.count("|") >= 3])
    images = len(re.findall(r"!\[[^\]]*\]\(", text))
    return paras, tables, images


def check(name, paras):
    hits = []
    for idx, raw in enumerate(paras, 1):
        if not raw.strip():
            continue
        scan = raw
        for token in EXEMPT:
            scan = scan.replace(token, "")
        for label, level, pattern in RULES:
            if pattern.search(scan if label == "禁词" else raw):
                hits.append((level, label, idx, raw.strip()[:80]))
        m = INLINE_NUMBER.search(raw)
        if m and len(raw.strip()) > 30:
            hits.append(("warn", "内联分点", idx, raw.strip()[:80]))
    return hits


def report(path):
    p = Path(path)
    if not p.exists():
        print(f"[缺失] {path}")
        return 1
    if p.suffix.lower() == ".docx":
        paras, tables, images = read_docx(p)
    elif p.suffix.lower() in (".md", ".markdown", ".txt"):
        paras, tables, images = read_md(p)
    else:
        print(f"[跳过] {path}：只支持 .docx 与 .md")
        return 0

    chars = sum(len(x) for x in paras)
    print(f"\n==== {p.name} ====")
    print(f"段落 {len(paras)}　表格 {tables}　图片 {images}　字符 {chars}")

    hits = check(p.name, paras)
    errors = [h for h in hits if h[0] == "error"]
    warns = [h for h in hits if h[0] == "warn"]
    if not hits:
        print("违规 0 条，通过。")
        return 0
    for level, label, idx, snippet in errors + warns:
        tag = "错误" if level == "error" else "复核"
        print(f"  [{tag}] {label}　第 {idx} 段：{snippet}")
    print(f"合计 错误 {len(errors)} 条，需复核 {len(warns)} 条。")
    return 1 if errors else 0


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    code = 0
    for arg in sys.argv[1:]:
        code |= report(arg)
    sys.exit(code)


if __name__ == "__main__":
    main()
