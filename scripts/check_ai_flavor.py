#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic first-pass checker for Chinese AI-flavor and Douyin script rules.

This is a candidate finder, not a judge. The writing model must review every
hit in context. No third-party dependencies.

Usage:
  python -X utf8 -I check_ai_flavor.py --file draft.md --mode script
  python -X utf8 -I check_ai_flavor.py --file draft.md --mode article --json
  python -X utf8 -I check_ai_flavor.py --text '...' --mode script --title '标题'
"""

import argparse
import json
import re
import statistics
import sys
from collections import Counter

CJK_RE = re.compile(r"[一-鿿]")
SPOKEN_RE = re.compile(r"[一-鿿A-Za-z0-9]")

SEV_ORDER = {"高": 0, "中": 1, "低": 2}


def spoken_len(text: str) -> int:
    return len(SPOKEN_RE.findall(text))


def cjk_len(text: str) -> int:
    return len(CJK_RE.findall(text))


def split_sentences(text: str):
    parts = re.split(r"(?<=[。！？!?；;])\s*|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def split_paragraphs(text: str):
    return [p.strip() for p in re.split(r"\n\s*\n+", text.strip()) if p.strip()]


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def clip(text: str, limit: int = 60) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def add_hit(hits, pid, name, dim, sev, text, pos, match, reason, note=""):
    hits.append(
        {
            "id": pid,
            "name": name,
            "dim": dim,
            "sev": sev,
            "line": line_of(text, pos),
            "match": clip(match),
            "reason": reason,
            "note": note,
        }
    )


PATTERNS = [
    (
        "P01",
        "占位符逻辑句",
        "结构",
        "中",
        r"(一层|那条线|落点|两头|中间一环|本质上|归根结底|底层逻辑|认知差|闭环|抓手|逻辑上|表面上|真正决定|真正起作用|方法论|颗粒度|组合拳|核心在于)",
        "关系词/抽象概念搭骨架，缺少可验证的事实",
    ),
    (
        "P03",
        "预告式开头",
        "结构",
        "低",
        r"(?m)^\s*(就两点|一句话|先说一个|先分清|先分两层|结论先不急着下|关键在于|总结一下|一步步拆开|说白了|核心是)\s*[:：]?",
        "先承诺干货/先报数；看后面是否真的给到具体内容",
    ),
    (
        "P04",
        "单字评价/无参照比较",
        "措辞",
        "低",
        r"((很|太|挺|更|稍微)(稳|平|直|沉|轻|重|狠|准|顺|松|紧|硬|软)|比(刚才|之前|上一版|那版|上一稿)[^。！？\n]{0,8}(稳|沉|轻|重|强|好|顺))",
        "模糊质感词/比较级缺少参照物",
    ),
    (
        "P05",
        "承诺腔/陪伴腔",
        "语气",
        "高",
        r"(我认|我记下了|这话我收下了|我先接住|你去，我跟|睡吧，我守着|我不拦|我不催|我守着)",
        "姿态很足，但情绪没有前情托底",
    ),
    (
        "P06",
        "打分/导师腔",
        "语气",
        "高",
        r"(这句话(稳|接得漂亮|我不接)|没接你的|这话是[^。！？\n]{0,12}告诉你的，还是你自己想明白的|行，你|我教你)",
        "把焦点从内容转到措辞，居高临下",
    ),
    (
        "P07",
        "重动词+短句加力",
        "措辞",
        "中",
        r"(死死|狠狠|一刀|掰开揉碎|戳人肺管子|锁住[^。！？\n]{0,8}注意力|切开[^。！？\n]{0,6}表象|砸开|撕开|碾碎|钉死|焊死)",
        "极端修饰+重动词，句句用力",
    ),
    (
        "P08",
        "情绪跳步",
        "语气",
        "中",
        r"(怕，但更怕|难过，但更多|累，但值得|不是不爱|不是不[^。！？\n]{0,6}，是[^。！？\n]{0,6}不起|疼，但)",
        "承认情绪后立刻升华，省掉了消化过程",
    ),
    (
        "P10",
        "标准答案/端水",
        "语气",
        "中",
        r"(这取决于|各有利弊|关键还是看|既要[^。！？\n]{0,15}也要|不能忽视|视情况而定|因人而异|没有标准答案|看具体情况)",
        "万能免责/端水，剥离了具体判断",
    ),
]

P02_RE = re.compile(
    r"(不是[^。！？\n]{0,18}?而是|不是[^。！？\n]{0,18}?，是|没有[^。！？\n]{0,12}?不等于|别把[^。！？\n]{0,18}?读反|先承认[^。！？\n]{0,18}?再否认|不是[^。！？\n]{0,10}?也不是)"
)

LONG_ATTR_RE = re.compile(r"[^。！？\n]{0,30}的[^。！？\n]{0,30}的[^。！？\n]{0,30}的[^。！？\n]{0,30}")
TRANS_RE = re.compile(
    r"(当[^。！？\n]{0,20}时|对于[^。！？\n]{0,12}来说|作为[^。！？\n]{0,8}[，,]|基于[^。！？\n]{0,8}[，,]|进行[^。！？\n]{0,6})"
)
TEASER_RE = re.compile(r"(下期|下一条|下集|后面我们|之后我们)[^。！？\n]{0,15}(带你|告诉你|揭秘|看|讲)")
ATTACK_RE = re.compile(r"(同行|其他博主|那些博主|别人)[^。！？\n]{0,12}(割韭菜|骗|垃圾|智商税)")
ENUM_RE = re.compile(r"^\s*(第[一二三四五六七八九十]+[步个]|首先|其次|最后)")
INLINE_ENUM_RE = re.compile(r"第[一二三四五六七八九十]+[、，,][^。！？\n]{0,20}第[一二三四五六七八九十]+[、，,]")
REPEAT_PHRASE_RE = re.compile(r"(记下了|记住了|心里记着)")


def bigrams(text: str):
    cleaned = re.sub(r"[^一-鿿A-Za-z0-9]", "", text)
    return {cleaned[i : i + 2] for i in range(len(cleaned) - 1)}


def jaccard(a, b) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def scan_ai_patterns(text: str):
    hits = []

    for pid, name, dim, sev, pattern, reason in PATTERNS:
        for m in re.finditer(pattern, text):
            if pid == "P03":
                # Only flag as low: the owner's direct conclusion is allowed.
                pass
            add_hit(hits, pid, name, dim, sev, text, m.start(), m.group(0), reason)

    p02_matches = list(P02_RE.finditer(text))
    p02_count = len(p02_matches)
    p02_positions = [m.start() for m in p02_matches]

    def max_in_window(positions, width=800):
        best = 0
        for p in positions:
            c = sum(1 for q in positions if p <= q < p + width)
            best = max(best, c)
        return best

    p02_dense = max_in_window(p02_positions, 800)
    for m in p02_matches:
        if p02_dense >= 3:
            sev = "高"
            note = f"800 字窗口内最多 {p02_dense} 次；检查是否在跟空气辩论"
        elif p02_dense == 2:
            sev = "中"
            note = "800 字窗口内出现两次；看是否都是真实纠偏"
        else:
            sev = "低"
            note = "一次可能是正常纠偏，结合语境判断"
        add_hit(
            hits,
            "P02",
            "虚空立靶/翻案腔",
            "结构",
            sev,
            text,
            m.start(),
            m.group(0),
            "否定一个观点再反转；如果是真实纠偏可留",
            note,
        )

    # P09: adjacent sentence similarity + repeated near-synonym phrases.
    for para in split_paragraphs(text):
        sentences = split_sentences(para)
        for i in range(len(sentences) - 1):
            a, b = sentences[i], sentences[i + 1]
            if min(len(a), len(b)) < 8:
                continue
            sim = jaccard(bigrams(a), bigrams(b))
            if sim > 0.62:
                pos = text.find(b)
                add_hit(
                    hits,
                    "P09",
                    "车轱辘话",
                    "结构",
                    "中",
                    text,
                    pos if pos >= 0 else 0,
                    b,
                    "相邻两句高度相似，信息量可能没有增加",
                    f"相似度 {sim:.2f}",
                )
        repeats = REPEAT_PHRASE_RE.findall(para)
        if len(repeats) >= 2:
            pos = text.find(para)
            add_hit(
                hits,
                "P09",
                "车轱辘话",
                "结构",
                "中",
                text,
                pos if pos >= 0 else 0,
                para,
                "同一段用近义词反复表态",
                f"重复词：{'、'.join(repeats)}",
            )

    # Syntax: long attributives and translationese.
    for sentence in split_sentences(text):
        if sentence.count("的") >= 3 and spoken_len(sentence) > 30:
            pos = text.find(sentence)
            add_hit(
                hits,
                "S08",
                "长定语/多层修饰",
                "句法",
                "低",
                text,
                pos if pos >= 0 else 0,
                sentence,
                "修饰语套得太长，考虑拆成两个短句",
            )
    for m in TRANS_RE.finditer(text):
        add_hit(
            hits,
            "S09",
            "翻译腔/书面路标",
            "句法",
            "低",
            text,
            m.start(),
            m.group(0),
            "「当…时/对于…来说/作为/基于/进行」是常见翻译腔",
        )

    return hits, p02_count, p02_dense


def scan_script_rules(text: str, title: str):
    hard = []
    notes = []
    sentences = split_sentences(text)

    if sentences:
        first = sentences[0]
        n = spoken_len(first)
        if n > 30:
            hard.append(
                {
                    "id": "S01",
                    "name": "黄金前 5 秒第一句",
                    "sev": "高",
                    "match": clip(first),
                    "reason": f"第一句 {n} 字，超过 30 字；5 秒念不完",
                }
            )
        elif n > 25:
            notes.append(f"第一句 {n} 字，接近 30 字上限。")
        if len(sentences) >= 2:
            total = spoken_len(first) + spoken_len(sentences[1])
            if total > 35:
                notes.append(f"前两句合计 {total} 字（>35），5 秒可能念不完；第二句只开缺口，别解释。")

    if title:
        c = cjk_len(title)
        s = spoken_len(title)
        if c > 20 or s > 20:
            hard.append(
                {
                    "id": "S02",
                    "name": "标题长度",
                    "sev": "高",
                    "match": title,
                    "reason": f"汉字 {c} / 字符 {s}，超过 20；信息流会截断",
                }
            )

    enum_sentences = [s for s in sentences if ENUM_RE.match(s)]
    if len(enum_sentences) >= 3:
        hard.append(
            {
                "id": "S03",
                "name": "报菜名",
                "sev": "高",
                "match": clip(" / ".join(enum_sentences[:3])),
                "reason": f"{len(enum_sentences)} 处「第…步/首先/其次」起句；机械转场要删，故事节拍可留",
            }
        )
    elif enum_sentences:
        notes.append(f"有 {len(enum_sentences)} 处「第…步/首先/其次」起句；如果只是故事节拍可留。")

    inline = INLINE_ENUM_RE.search(text)
    if inline:
        hard.append(
            {
                "id": "S04",
                "name": "连续报数",
                "sev": "中",
                "match": clip(inline.group(0)),
                "reason": "一句话里连续「第一、第二」；序号放画面角标，嘴里用场景转折",
            }
        )

    for m in TEASER_RE.finditer(text):
        hard.append(
            {
                "id": "S05",
                "name": "空头预告",
                "sev": "中",
                "match": clip(m.group(0)),
                "reason": "具体的下一集交付物可留；空头预告才删",
            }
        )

    for m in ATTACK_RE.finditer(text):
        hard.append(
            {
                "id": "S06",
                "name": "踩一捧一",
                "sev": "高",
                "match": clip(m.group(0)),
                "reason": "和观众站一边吐槽共同痛点，不贬低同行",
            }
        )

    long_sentences = [s for s in sentences if spoken_len(s) > 35]
    if len(long_sentences) >= 3:
        notes.append(f"{len(long_sentences)} 句超过 35 字，检查是否要拆。")

    return hard, notes


def build_stats(text: str, sentences, paragraphs, hits):
    lengths = [spoken_len(s) for s in sentences]
    n = len(lengths) or 1
    avg = sum(lengths) / n if lengths else 0.0
    std = statistics.pstdev(lengths) if len(lengths) > 1 else 0.0
    short_ratio = sum(1 for x in lengths if x <= 12) / n if lengths else 0.0
    long_count = sum(1 for x in lengths if x >= 35)
    uniformity = std / avg if avg else 0.0
    chars = spoken_len(text)
    dim_counts = Counter(h["dim"] for h in hits)
    return {
        "chars": chars,
        "sentences": len(sentences),
        "paragraphs": len(paragraphs),
        "avg_sentence_len": round(avg, 1),
        "short_ratio": round(short_ratio, 3),
        "long_sentences": long_count,
        "uniformity": round(uniformity, 3),
        "hits": len(hits),
        "hits_per_800": round(len(hits) / chars * 800, 1) if chars else 0.0,
        "dimensions": dict(dim_counts),
    }


def dedupe(hits):
    seen = set()
    out = []
    for h in sorted(hits, key=lambda x: (SEV_ORDER.get(x["sev"], 9), x["line"], x["id"])):
        key = (h["id"], h["line"], h["match"])
        if key in seen:
            continue
        seen.add(key)
        out.append(h)
    return out


def render_markdown(mode, stats, hard, hits, notes):
    lines = ["# AI 味扫描报告", ""]
    lines.append(f"- 模式：{mode}")
    lines.append(f"- 字数（汉字/字母/数字）：{stats['chars']}")
    lines.append(f"- 句数：{stats['sentences']}；段数：{stats['paragraphs']}")
    lines.append(
        f"- 平均句长：{stats['avg_sentence_len']}；短句占比：{stats['short_ratio'] * 100:.0f}%；长句（≥35字）：{stats['long_sentences']}"
    )
    if stats["uniformity"] and stats["uniformity"] < 0.35 and stats["sentences"] >= 8:
        lines.append(f"- 句长均匀度：{stats['uniformity']}（<0.35，偏均匀；只报告，不硬改）")
    else:
        lines.append(f"- 句长均匀度：{stats['uniformity']}（只报告，不硬改）")
    lines.append(f"- AI 味候选：{stats['hits']}；密度：{stats['hits_per_800']}/800字")
    if stats["dimensions"]:
        dims = " / ".join(f"{k} {v}" for k, v in sorted(stats["dimensions"].items()))
        lines.append(f"- 维度：{dims}")
    lines.append("")

    if hard:
        lines.append("## 硬红线")
        lines.append("")
        lines.append("| 行/规则 | 级别 | 原文 | 说明 |")
        lines.append("| --- | --- | --- | --- |")
        for h in hard:
            match = h["match"].replace("|", "\\|")
            lines.append(f"| {h['id']} {h['name']} | {h['sev']} | {match} | {h['reason']} |")
        lines.append("")

    if hits:
        lines.append("## AI 味候选（按严重度）")
        lines.append("")
        lines.append("| 行 | 类型 | 维度 | 级别 | 原文 | 为什么 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for h in hits:
            match = h["match"].replace("|", "\\|")
            reason = h["reason"]
            if h.get("note"):
                reason += f"（{h['note']}）"
            lines.append(f"| {h['line']} | {h['id']} {h['name']} | {h['dim']} | {h['sev']} | {match} | {reason} |")
        lines.append("")
    else:
        lines.append("没有命中 AI 味候选。仍然建议出声读一遍，检查语气和事实。")
        lines.append("")

    if notes:
        lines.append("## 只报告")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")

    lines.append("> 这是候选清单，不是判决。按语境复核；一次「不是…是…」可能是正常纠偏。")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Chinese AI-flavor and Douyin script checker")
    parser.add_argument("--file", help="UTF-8 text file; use - for stdin")
    parser.add_argument("--text", help="inline text")
    parser.add_argument("--mode", choices=["script", "article", "note"], default="article")
    parser.add_argument("--title", default="", help="Douyin title, checked in script mode")
    parser.add_argument("--json", action="store_true", help="output JSON")
    args = parser.parse_args()

    if args.text is not None:
        text = args.text
    elif args.file:
        if args.file == "-":
            text = sys.stdin.read()
        else:
            with open(args.file, "r", encoding="utf-8") as f:
                text = f.read()
    else:
        text = sys.stdin.read()

    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        print("No text provided.", file=sys.stderr)
        return 2

    sentences = split_sentences(text)
    paragraphs = split_paragraphs(text)
    hits, p02_count, p02_dense = scan_ai_patterns(text)
    hard, notes = ([], [])
    if args.mode == "script":
        hard, notes = scan_script_rules(text, args.title)

    stats = build_stats(text, sentences, paragraphs, hits)
    if stats["short_ratio"] > 0.55 and p02_dense >= 2:
        pos = text.find("不是")
        add_hit(
            hits,
            "P11",
            "二次 AI 味风险",
            "语气",
            "高",
            text,
            pos if pos >= 0 else 0,
            "短句 + 否定 + 新定义",
            "可能是新的去 AI 模板；回到作者的具体经历和节奏",
        )

    hits = dedupe(hits)
    stats = build_stats(text, sentences, paragraphs, hits)

    if args.json:
        payload = {
            "mode": args.mode,
            "stats": stats,
            "hard": hard,
            "hits": hits,
            "notes": notes,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(args.mode, stats, hard, hits, notes))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
