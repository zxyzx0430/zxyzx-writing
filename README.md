# zxyzx-writing

一个中文写作 Skill：从你自己的好口播模板里提取规则，按你的语气写短视频口播稿，检测并去掉中文 AI 味。

不是禁用词表。AI 味来自「伪人逻辑」：用关系词搭空骨架、跟空气辩论、先报数再灌水、用重动词装力量、用陪伴腔装深情。只换词，骨架还在，读完还是 AI。

## 它做什么

- **学**：把你觉得好的 3–5 条口播模板放进 `templates/`，量化统计 + 人工提取规则，写成 `references/06-owner-rules.md`。
- **写**：按你的模板规则和语气写口播稿、文章、笔记；内置黄金前 5 秒、停/留/感/收/传、按片长选结构。
- **改**：先诊断，再按「结构 → 句法 → 措辞 → 语气 → 补真实素材」改；不编事实。
- **校对**：拿规则库逐条对照，标命中/未命中，改动用【等义】【猜的】【删除】【校对】标签。
- **诊**：11 类 AI 味 + 4 个维度，只出候选，不判生死。
- **发布前审**：第一句 ≤30 字、标题 ≤20 字、单句 10–20 字、不报菜名、不空头预告、不踩一捧一。

## 工作流

```
模板（templates/）→ 规则（06-owner-rules.md）→ 写作/改稿 → 校对（逐条规则 + 你确认）→ 规则更新
```

先有你的模板，再有规则；先有规则，再谈「像你」。没有模板时，它会先向你要，而不是凭空写。

## 快速开始

### 1. 装成 Agent Skill

```bash
git clone https://github.com/zxyzx0430/zxyzx-writing.git ~/.claude/skills/zxyzx-writing
```

Claude Code、Codex、Cursor 等支持 `SKILL.md` 的 Agent 都能用；路径按你的工具调整。

### 2. 放模板、提规则

把 3–5 条你觉得好的口播模板/成稿放进 `templates/`（每条带标题、片长、数据、好在哪里、全文）。然后：

```bash
python -X utf8 -I scripts/profile_templates.py --dir templates/
```

按 `references/05-template-to-rules.md` 的 8 个维度提取规则，写进 `references/06-owner-rules.md`。

**这一步是这个 skill 和你自己写作习惯对齐的关键。**

### 3. 填语气档案

打开 `references/03-style-profile.md`，把你的 5–10 篇真实文字（文章、聊天记录、口播稿）按结构提取进去。样本放进 `references/samples/`。

**这一步不做，写出来只会像「一个普通人」，不会像你。**

### 4. 跑扫描器

```bash
python -X utf8 -I scripts/check_ai_flavor.py --file 稿子.md --mode script
python -X utf8 -I scripts/check_ai_flavor.py --file 稿子.md --mode script --title '标题'
python -X utf8 -I scripts/check_ai_flavor.py --file 稿子.md --mode article --json
```

无第三方依赖，Python 3.8+。

## 目录

```
zxyzx-writing/
├── SKILL.md                     # 入口：学模板/写/改/校对/发布前审
├── references/
│   ├── 01-ai-flavor-patterns.md # 11 类 AI 味、4 维、阈值、误判边界
│   ├── 02-douyin-retention.md   # 黄金 5 秒、停/留/感/收/传、片长结构
│   ├── 03-style-profile.md      # 语气档案模板（要你填）
│   ├── 04-rewrite-and-qa.md     # 改写顺序、红线、输出格式、验收
│   ├── 05-template-to-rules.md  # 模板 → 规则的提取协议
│   ├── 06-owner-rules.md        # 从你的模板提取的规则库（要你填）
│   └── samples/                 # 你的语气样本放这里
├── templates/                   # 你觉得好的口播模板放这里
├── scripts/
│   ├── check_ai_flavor.py       # 本地扫描器
│   └── profile_templates.py     # 模板量化统计
└── examples/
    └── before-after.md          # 5 组前后对比
```

## 三条原则

1. **先改逻辑，再改句子，最后改词。** 只换近义词，骨架还在。
2. **像作者，不是像「一般人」。** 「先给结论」「一次不是…是…」「第一次/第二次」不是 AI 味，是人的正常表达。
3. **不制造二次 AI 味。** 不把长句硬砍成短句，不用「我认。这不是 A，是 B」的新模板。

## 边界

- 扫描器只出候选，最终按语境复核。
- 不编事实、数据、故事、引言；缺素材标「[补真实素材]」。
- 不生成封面设计。
- 模板质量决定规则质量：拿 AI 代写的、或你自己都不满意的稿当模板，会把 AI 味学进来。
- 语气档案样本越真实，效果越好；没有样本，它只能写「通用人话」。

## 和现有去 AI 味 Skill 的区别

大多数去 AI 味 skill 做的是「通用文本」；这个 skill 多做了三件事：

1. **模板驱动**：先从你自己的好稿子里提取规则，再用规则写和校对；不是拿一套通用清单往你身上套。
2. **个人语气档案**：不是把文章改得「像人」，是改得「像你」。
3. **短视频留存结构**：黄金 5 秒、停/留/感/收/传、按片长选结构，写稿时就把完播率考虑进去。

它不是语料统计工具，也不承诺「通过 AI 检测」。它的目标只有一个：**读起来像你自己会说的话，同时留得住人。**

## 同类项目

写这个 skill 时参考过、也对比过这些项目：

- [makarkee/de-ai-writing](https://github.com/makarkee/de-ai-writing)：四维框架与 11 类句式的参考。
- [lieflat-less-ai-tone](https://github.com/larashero3-dotcom/lieflat-less-ai-tone)：520 万字语料、100+ 指标，先量化再改；值得借鉴的是「指标先行」。
- [sepia](https://github.com/Nanako0129/sepia)：叙事结构优先、persona/voice skill 组合；值得借鉴的是「架构先于措辞」。
- [shuorenhua](https://github.com/MrGeDiao/shuorenhua)：中文优先、保事实、修订清单可撤销；值得借鉴的是【等义】【猜的】【删除】标签。
- [unslop](https://github.com/theclaymethod/unslop)：三层扫描、voice teach/mimic；值得借鉴的是「扫描器只出候选」和「改写门禁」。
- [weibo-like-someone](https://github.com/superzhang21/weibo-like-someone)：提取思维逻辑、微观语法、负特征；值得借鉴的是「负特征」。
- [writing-style-imitator](https://github.com/Ruij-Wang/writing-style-imitator)：上传自己的文章学风格，最接近本项目的个人化思路。
- [llms-implicit-writing-styles-imitation](https://github.com/jaaack-wang/llms-implicit-writing-styles-imitation)：EMNLP 2025 研究，LLM 对隐性风格模仿仍弱——所以需要显式语气档案 + 真实样例。

## 致谢

- 四维框架与 11 类 AI 味句式参考了 `makarkee/de-ai-writing`（MIT）。
- 抖音留存骨架参考了公开流传的短视频脚本经验，按本项目重写。
- 扫描器的阈值和误判边界是在实际改稿中调出来的，不是通用清单。

## License

MIT
