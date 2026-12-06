# 通用 Markdown / wolai 论文阅读笔记模板（paper-six-questions）

Use this template in **Phase 2 (Finalize & Export)**—after the user has finished progressive interactive reading and multi-turn Q&A in Phase 1—to synthesize all insights and cropped figures into one cohesive 6-question Markdown note before exporting portable Markdown (default) or packing a single wolai `.zip`. Do **not** prematurely generate this full note file during Phase 1 unless the user explicitly asks to finalize/crystallize the note.

## Title & Venue Format

```markdown
# <Exact Paper Title> (<Venue Year>)
```

- Venue & language rule (**no web search**):
  1. Keep English paper titles strictly in pure English with ASCII parentheses `(...)` — never mix Chinese text or full-width Chinese punctuation into an English title.
  2. If a formal conference/journal venue and year are visible in the paper (first page, header, footer, or PDF metadata), fill them in directly (e.g., `(CVPR 2026)`). When a PDF prints only the venue without a year (e.g., CVF Open Access watermarks), an unambiguous venue + year token in a verified original local PDF filename (e.g., `..._CVPR_2026_paper.pdf`) may be used to complete the year — still never search the web or guess from references.
  3. If the paper does not indicate a venue (e.g., arXiv preprint without venue info), **do NOT search the web** — leave it blank as `# <Exact Paper Title> ()` (and leave the venue field blank in the metadata card) for the user to fill in manually.

## Markdown Structure (Portable GFM: Obsidian / Typora / VS Code / wolai)

- Use standard GFM tables, standard LaTeX (`$...$` inline, `$$...$$` display), and standard `>` blockquotes (avoid GitHub-only `[!WARNING]` syntax in exported notes; convert it to `> **⚠️ ...**` so it renders cleanly across Obsidian, Typora, VS Code, Notion, and wolai).
- **Selective Figure & Guided Reading Rule**: Cap the initial read at **0–2 essential figures** (typically the architecture diagram + at most 1 motivation figure; defer secondary plots to follow-up turns). Whenever a figure is embedded, pair it with 2–3 **怎么看这张图** bullets mapping specific visual blocks/arrows/curves directly to the prose and equations — never just translate the English caption.
- **Comprehension First, User-Driven Depth & Anti-Boilerplate Rule**: Keep unasked baseline sections crisp (~800–1200 Chinese characters for a clean baseline skeleton; gloss unfamiliar acronyms on first use; keep Q4–Q6 to 1–2 sharp, paper-specific insights without generic reviewer boilerplate). **Crucially, do NOT enforce a rigid word cap on sections the user explicitly asked to dive deeper into during Phase 1** (e.g., detailed method derivations, layer-by-layer flows, or specific figure/table audits) — preserve those user-driven deep dives in full clarity inside the corresponding `Q1`–`Q6` section. When a concept took multiple explanations to click, keep **only the final version that clicked** (never a raw Q&A transcript), fusing its intuitive analogy/example directly ahead of the formal equations.
- In the **preview**, use absolute paths inside `<WorkDir>/<short_name>_assets/` (`![caption](/abs/path/to/assets/fig1.png)`).
- In **portable Markdown export (`export`, default)**, the helper script rewrites image paths to relative `./<short_name>_assets/figX.png` (preventing cross-paper collisions in shared folders, and creating no empty folder when 0 images are referenced).
- In **wolai `.zip` export (`pack`, on request)**, the helper script uses the leading `# <Title>` H1 as the in-ZIP `.md` filename (so wolai sets the page title directly to the paper title instead of `<short_name>_paper_note`), strips the duplicate leading H1 from the body, and rewrites image paths to relative `./assets/figX.png` so wolai uploads them automatically on ZIP import.

```markdown
# <Exact Paper Title> (<Venue Year>)

> **一句话总结**：<One-sentence plain-language synthesis of problem + core mechanism (no jargon stack)>

## 论文信息卡片

| 字段 | 内容 |
| :--- | :--- |
| **论文标题** | <Exact Paper Title> |
| **作者 / 机构** | <First author et al. (Affiliations)> |
| **发表出处** | <Venue Year if visible in paper, else blank>（arXiv: <ID if available>） |
| **研究任务** | <Task & setting> |
| **基准数据集** | <Datasets & metrics> |
| **关键词** | `#Tag1` `#Tag2` `#Tag3` |

---

## Q1. 真问题是什么？（Problem & Motivation）
- **痛点与真问题判定**：...（首次出现陌生基线/缩略语时顺手用括号解释）

> **旧做法 vs 本文改动（Baseline → Delta）**
> - **前人基线怎么干**：<1–2 句白话交代主流旧做法的完整链路>
> - **卡在哪一步**：<旧链路具体在哪一环失效>
> - **本文只改了哪一刀**：<本文最小的核心改动>

<!-- Optional: embed Fig. 1 only if it helps understand the problem -->
![Fig. 1 <中文图注>](./assets/fig1.png)
- **怎么看这张图（原论文 Fig. 1）**：
  - <指出图中左/中/右哪个区域对应旧做法失败点>
  - <指出新做法在哪一步绕开了该问题>

## Q2. 核心直觉与方法是什么？（Core Idea & Method）
> **核心直觉**：<1–2 句真正的大白话或类比，不堆砌黑话>

<!-- Optional: embed Fig. 2 only if it helps understand the architecture -->
![Fig. 2 <中文图注>](./assets/fig2.png)
- **怎么看这张图（原论文 Fig. 2）**：
  - <图左/上哪个模块是输入或冻结骨干，对应正文哪一节>
  - <图中间哪条实线/分支对应核心公式 Eq. X，数据如何流向输出>
  - <哪条虚线/损失模块仅在训练时生效、推理时无需运行>

### 具体样本走查（Toy Walkthrough）
*(拿 1 条具体输入样本从头走到尾；纯理论/综述论文改用 1 个极简反例或具体样例展示定理/分类如何起作用)*
1. **输入样本**：假设输入是 `<具体例子>`...
2. **前向推理怎么算**：Step 1 → Step 2 → 输出结果（与旧基线算出来的区别在于...）
3. **训练 vs 推理差异**：训练时额外计算 `<损失/正则>`，推理时仅需 `<精简路径>`。

### 关键符号与维度速查
*(正文出现核心公式时保留；无复杂公式可省略)*
| 符号 | 含义与维度 / 类型 | 与基线的区别 |
| :--- | :--- | :--- |
| $...$ | <含义及张量形状，如 $\in \mathbb{R}^d$> | <相对旧做法变了什么> |

### 核心模块与公式
1. ...
2. ...

## Q3. 核心证据到底证明了什么？（Evidence & Support）
*(实验类论文用定量表 + 消融核查；理论 / 综述 / 系统类论文改用核心定理假设、边界条件或架构权衡)*
| 评估维度 | 代表设定 | 原基线 | 本文方法 | 关键结论 |
| :--- | :--- | :---: | :---: | :--- |
| ... | ... | ... | ... | ... |

<!-- Optional: embed a key result plot only if trends beat a table -->
<!-- Pair with 2–3 bullets under **怎么看这张图** pointing to exact curves/axes/inflection points -->

> **⚠️ 证据与严谨性核查**：<Ablation verification, proof assumptions, or any concrete reporting gaps/inconsistencies>

## Q4. 核心假设与设计是否必要？（Assumptions & Necessity）
*(聚焦 1–2 个决定成败的关键假设与退化边界；不凑泛化套话)*
- ...

## Q5. 代价与失效边界在哪里？（Limitations & Trade-offs）
*(宁缺毋滥：只写 1–2 个真正打在方法或实验七寸上的硬伤，严禁凑“超参数多/未报方差/难扩其他任务”等万能模板句，除非原文数据直接暴露)*
### 1. 论文 / 实验直接暴露的不足
- ...
### 2. 基于方法结构的分析推断
- ...

## Q6. 启发与下一步怎么改？（Takeaway & Next Steps）
- **可迁移思想**：...（1–2 条）
- **针对 Q5 的具体改进方向**：...（1–2 条，直接对准最痛的失效边界）

---

## 深度讨论沉淀（Multi-Turn Q&A Synthesis）
*(Include this section in Phase 2 whenever the user had follow-up questions during Phase 1; merge concise takeaways of each key Q&A so nothing discussed is lost!)*

- **Q：<用户追问 1>**
  - **结论**：...

---

## 我的复述（Teach-Back，可选）
*(Output ONLY if the user went through Guided Teach-Back AND asked to keep it; otherwise omit this section. Use the user's own wording, 3–5 sentences: 问题 → 核心思想 → 怎么解决.)*

> ...

---

## 延伸追问（Follow-up Hooks）
> 1. ...
> 2. ...
```
