#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quantitative profiler for Chinese writing templates.

Usage:
  python -X utf8 -I profile_templates.py --file template.md
  python -X utf8 -I profile_templates.py --dir templates/
  python -X utf8 -I profile_templates.py --text '...' --json

No third-party dependencies. The numbers are a starting point for rule
extraction, not a verdict.
"""

import argparse
import json
import os
import re
import statistics
import sys

CJK_RE = re.compile(r"[一-鿿]")
SPOKEN_RE = re.compile(r"[一-鿿A-Za-z0-9]")
SENT_SPLIT_RE = re.compile(r"(?<=[。！？!?；;])\s*|\n+")
PARA_SPLIT_RE = re.compile(r"\n\s*\n+")
BODY_HEADING_RE = re.compile(r"^##\s*(?:口播稿|全文|正文|脚本)[^\n]*$", re.MULTILINE)

TRANSITIONS = [
    "但是", "所以", "万一", "更狠的是", "而且", "然后", "另外",
    "因为", "其实", "说白了", "不过", "于是", "接下来", "最后",
]
PUNCTUATION = "，。！？：；—、"


def spoken_len(text):
    return len(SPOKEN_RE.findall(text))


def cjk_len(text):
    return len(CJK_RE.findall(text))


def split_sentences(text):
    parts = SENT_SPLIT_RE.split(text)
    return [p.strip() for p in parts if p.strip()]


def split_paragraphs(text):
    return [p.strip() for p in PARA_SPLIT_RE.split(text.strip()) if p.strip()]


def clip(text, limit=48):
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def strip_frontmatter(lines):
    """Drop a leading YAML frontmatter block if present."""
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return lines[i + 1:]
    return lines


def extract_title(text):
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            m = re.match(r"title\s*:\s*(.+)", line.strip(), re.IGNORECASE)
            if m:
                return m.group(1).strip().strip("\"'")
    for line in strip_frontmatter(lines):
        line = line.strip()
        if not line:
            continue
        if line.startswith("# "):
            return line[2:].strip()
        if line.startswith("标题："):
            return line[3:].strip()
        return ""
    return ""


def split_title_and_body(text):
    """Return (title, body) with frontmatter and the title line removed."""
    title = extract_title(text)
    body_lines = []
    first_nonempty_seen = False
    for line in strip_frontmatter(text.splitlines()):
        stripped = line.strip()
        if not first_nonempty_seen and stripped:
            first_nonempty_seen = True
            if stripped.startswith("# ") or stripped.startswith("标题："):
                continue
        body_lines.append(line)
    return title, "\n".join(body_lines)


def select_script_section(body):
    """If a '## 口播稿/全文/正文/脚本' section exists, profile only that section."""
    match = BODY_HEADING_RE.search(body)
    if not match:
        return body
    rest = body[match.end():]
    next_heading = re.search(r"^##\s+", rest, re.MULTILINE)
    if next_heading:
        rest = rest[: next_heading.start()]
    return rest


def profile(text, name):
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    title, body = split_title_and_body(text)
    body = select_script_section(body)
    sentences = split_sentences(body)
    paragraphs = split_paragraphs(body)
    lengths = [spoken_len(s) for s in sentences]
    p_lengths = [spoken_len(p) for p in paragraphs]
    chars = spoken_len(body)
    n = len(lengths) or 1
    avg = sum(lengths) / n if lengths else 0.0
    std = statistics.pstdev(lengths) if len(lengths) > 1 else 0.0
    cv = std / avg if avg else 0.0
    short = sum(1 for x in lengths if x <= 12)
    long_ = sum(1 for x in lengths if x >= 35)
    one_sentence_paras = sum(1 for p in paragraphs if len(split_sentences(p)) == 1)
    punct = {ch: body.count(ch) for ch in PUNCTUATION}
    trans = {w: body.count(w) for w in TRANSITIONS if body.count(w) > 0}
    return {
        "name": name,
        "chars": chars,
        "sentences": len(sentences),
        "paragraphs": len(paragraphs),
        "title": title,
        "title_cjk": cjk_len(title),
        "title_len": spoken_len(title),
        "first_sentence": clip(sentences[0]) if sentences else "",
        "first_sentence_len": spoken_len(sentences[0]) if sentences else 0,
        "second_sentence_len": spoken_len(sentences[1]) if len(sentences) > 1 else 0,
        "first_two_total": (
            spoken_len(sentences[0]) + spoken_len(sentences[1])
            if len(sentences) > 1
            else (spoken_len(sentences[0]) if sentences else 0)
        ),
        "avg_sentence_len": round(avg, 1),
        "sentence_cv": round(cv, 3),
        "short_ratio": round(short / n, 3) if lengths else 0.0,
        "long_ratio": round(long_ / n, 3) if lengths else 0.0,
        "max_sentence_len": max(lengths) if lengths else 0,
        "avg_paragraph_len": round(sum(p_lengths) / len(p_lengths), 1) if p_lengths else 0.0,
        "max_paragraph_len": max(p_lengths) if p_lengths else 0,
        "one_sentence_paragraph_ratio": (
            round(one_sentence_paras / len(paragraphs), 3) if paragraphs else 0.0
        ),
        "punctuation_per_1000": {
            ch: round(count / chars * 1000, 1) if chars else 0.0
            for ch, count in punct.items()
        },
        "transitions": trans,
        "opening": clip(sentences[0]) if sentences else "",
        "ending": clip(sentences[-1]) if sentences else "",
    }


def render_markdown(profiles):
    lines = ["# 模板统计", ""]
    lines.append(
        "| 模板 | 字数 | 句数 | 段数 | 第一句 | 前两句 | 平均句长 | 句长CV | 短句% | 长句% | 一段一句% | 标题 |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for p in profiles:
        lines.append(
            f"| {p['name']} | {p['chars']} | {p['sentences']} | {p['paragraphs']} | "
            f"{p['first_sentence_len']} | {p['first_two_total']} | {p['avg_sentence_len']} | "
            f"{p['sentence_cv']} | {p['short_ratio'] * 100:.0f}% | {p['long_ratio'] * 100:.0f}% | "
            f"{p['one_sentence_paragraph_ratio'] * 100:.0f}% | {p['title'] or '—'}（{p['title_cjk']}字） |"
        )
    lines.append("")
    for p in profiles:
        lines.append(f"## {p['name']}")
        lines.append("")
        lines.append(f"- 开头：{p['opening']}")
        lines.append(f"- 结尾：{p['ending']}")
        lines.append(
            f"- 第一句 {p['first_sentence_len']} 字；前两句 {p['first_two_total']} 字；最长句 {p['max_sentence_len']} 字。"
        )
        lines.append(
            f"- 平均段长 {p['avg_paragraph_len']} 字；最长段 {p['max_paragraph_len']} 字；一段一句占比 {p['one_sentence_paragraph_ratio'] * 100:.0f}%。"
        )
        if p["transitions"]:
            trans = " / ".join(f"{w} {c}" for w, c in sorted(p["transitions"].items(), key=lambda x: -x[1]))
            lines.append(f"- 转折词：{trans}。")
        punct = " / ".join(f"{ch} {v}" for ch, v in p["punctuation_per_1000"].items() if v > 0)
        if punct:
            lines.append(f"- 标点/千字：{punct}。")
        lines.append("")
    lines.append("> 数字是规则提取的起点，不是判决。先看数字，再回到原文找证据。")
    return "\n".join(lines)


def read_file(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def main():
    parser = argparse.ArgumentParser(description="Profile Chinese writing templates")
    parser.add_argument("--file", help="one UTF-8 template")
    parser.add_argument("--dir", help="directory of .md/.txt templates")
    parser.add_argument("--text", help="inline text")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    items = []
    if args.text is not None:
        items.append(("inline", args.text))
    elif args.file:
        items.append((os.path.basename(args.file), read_file(args.file)))
    elif args.dir:
        for name in sorted(os.listdir(args.dir)):
            if name.lower() == "readme.md" or not name.lower().endswith((".md", ".txt")):
                continue
            path = os.path.join(args.dir, name)
            if os.path.isfile(path):
                items.append((os.path.splitext(name)[0], read_file(path)))
    else:
        print("Provide --file, --dir or --text.", file=sys.stderr)
        return 2

    if not items:
        print("No templates found.", file=sys.stderr)
        return 2

    profiles = [profile(text, name) for name, text in items]
    if args.json:
        print(json.dumps(profiles, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(profiles))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
