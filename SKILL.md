---
name: paper-six-questions
description: >-
  Illustrated critical paper reading with a 6-question framework (problem, core
  idea, evidence, necessity, limitations, takeaway), multi-turn follow-up Q&A
  with on-demand figure cropping, and a wolai-importable Markdown .zip exported
  only when the user explicitly asks to finalize. Use for "六问读论文", "3问速读",
  "帮我拆解这篇论文", "分析优缺点/局限", "找Idea和边界". Final export triggers:
  "整理成笔记", "导出笔记", "生成wolai笔记", "定稿打包". Not for full-text
  bilingual translation (nature-reader) or formal mock peer review
  (nature-reviewer).
---

# Paper Six-Questions Critical Reader & wolai Note Builder

This skill follows a **Two-Phase Workflow**:
1. **Phase 1 (Visual Reading & Multi-Turn Discussion)**: Treat the 6 questions as a flexible outline whose depth follows the user's question. Crop only figures that genuinely aid comprehension (0 to N figures; never crop all figures). Reuse cropped figures across follow-up turns, and crop additional figures **on demand** whenever a follow-up question refers to an uncropped figure—**without generating any `.zip` file**.
2. **Phase 2 (Finalize & Export Single wolai `.zip`)**: Triggered **only** when the user explicitly asks to finalize/export; merges all multi-turn Q&A insights and on-demand figures into the final note, validates every image reference, and writes a **single** wolai `.zip` next to the original PDF (or directly in `<WorkDir>` when working from a standalone attachment).

- **Paper Root Directories (Cross-Platform, Optional)**: Configured via `--root` (repeatable) or the `PAPER_ROOTS` environment variable (`:`-separated on macOS/Linux, `;`-separated on Windows). When unset, the helper auto-detects existing common folders (`~/Papers`, `~/Zotero`, `~/Downloads`, `~/Documents`, `~/Desktop`).
- **`<SKILL_DIR>`**: the directory that contains this `SKILL.md` (wherever the skill is installed). Always build helper commands from it so a different installed copy is never invoked by mistake.
- **Helper Script**: `<SKILL_DIR>/scripts/paper_note_helper.py` ([scripts/paper_note_helper.py](./scripts/paper_note_helper.py)) — cross-platform (macOS / Linux / Windows), Python 3 stdlib only, auto-selecting **Poppler** (`pdftoppm` / `pdftotext`) or **PyMuPDF** (`fitz`) fallback. Invoke with `python3` (macOS/Linux; use `/opt/homebrew/bin/python3` if Apple Silicon system Python has arch mismatch) or `python` / `py -3` (Windows).
- **wolai Note Template**: [references/wolai-template.md](./references/wolai-template.md)
- **Cross-Agent Working Directory (`<WorkDir>`)**:
  - In **Antigravity**: use `<ArtifactDir>` so the illustrated draft renders as an inline User-Facing Markdown Artifact preview.
  - In **other agents** (Claude Code, Codex, Cursor, Gemini CLI, etc.): use `<SystemTemp>/paper-six-questions/<short_name>` (`/tmp/...` on macOS/Linux, `%TEMP%\...` on Windows) for cropped PNGs and the draft `.md`, and present the Markdown with image paths directly in chat.

---

## Phase 1: Illustrated Reading & Multi-Turn Discussion (Default)

> **CRITICAL RULE**: During Phase 1, **DO NOT** create `.zip` files and **DO NOT** write any files into the user's paper directory. Crop helpful figures on demand (both on initial read and when follow-up questions inspect new figures), reuse already-cropped PNGs without re-cropping, and wait for an explicit finalize/export request before packing.

### Step 1.1: Determine Title & Venue (No Web Search)
1. Extract the exact paper title and any printed venue/year directly from the paper (first page, header, or footer).
2. **Do NOT search the web for the venue.** If the paper does not state a formal publication venue (e.g., arXiv preprint with no venue printed), leave the venue blank as `（ ）` so the user can fill it in manually.
3. Format the title strictly as:
   - Venue visible in paper: `# <Exact Paper Title>（<Venue Year>）`
   - Venue not visible in paper: `# <Exact Paper Title>（ ）`

### Step 1.2: Adapt Reading Depth to the User's Request
Use the 6 questions as a flexible outline rather than a rigid wall of text:
1. **Focused Q&A Mode (定向提问)** — when the user asks a specific question (e.g., "只讲图 2", "图 2 的横轴是什么", "它比 SOTA 多做了什么", "这个公式怎么推导"):
   - **Fast-path rule (overrides Steps 1.4–1.5 full-note defaults)**: Answer that exact question directly in chat with only the figure(s) needed (0–1 figure via Step 1.3 if helpful), anchored to exact sections/figures/tables. When embedding a figure, **point directly to its visual regions, arrows, axes, or curves** instead of just translating the caption. Do **not** generate a full 6-question draft note, do **not** append generic follow-up hooks, and do **not** append a wolai export reminder unless the user later asks for a full note or export. You may add one short optional sentence offering to expand into the 6-question breakdown if desired.
2. **Skim Mode (3问速读)** — triggered by "速读", "快速看", "3问", "筛文献":
   - Answer **Q1 (Problem & Baseline → Delta)**, **Q2 (Plain Intuition & Core Idea)**, and **Q6 (Takeaway / Relevance)** concisely. **Default to 0 cropped figures (1-turn fast delivery)** unless the user explicitly asks for figures.
3. **Standard Deep Read (6问精读, Default)** — triggered by general paper reading/dissection requests:
   - Answer all **6 questions (Q1–Q6)** with **comprehension first, sharp critique second** — make Q1–Q3 crystal clear before critiquing, and keep the initial pass to **at most 1–2 essential figures** (leave extra plots for on-demand follow-up cropping).
4. **Critique & Ideation Mode (挑刺 / 找 Idea)** — triggered by "挑刺", "找问题", "找Idea", "边界", "局限性":
   - Give a 2-sentence recap of Q1–Q2 (including the Baseline → Delta anchor), then devote most depth to **Q3 (Evidence audit)**, **Q4 (Assumptions & Necessity)**, **Q5 (Limitations & Failure Modes)**, and **Q6 (How to improve)**, cropping at most 1–2 figures that directly illuminate key evidence or failure modes.

- **Reader-Friendly Terminology Calibration (All Modes)**: By default, write so a reader from an adjacent subfield can follow without looking up every prior acronym — briefly gloss unfamiliar baseline names or technical terms on first mention. Switch to terse expert shorthand only if the user explicitly asks for it.
- **Fast Text-Only Option**: If the user asks for "极速读", "快速版", or "先不裁图", skip Step 1.3 (`locate`/`inspect`/`crop`) completely and deliver in a single turn.

### Step 1.3: Selective Figure Decision & Optional Local PDF Lookup
1. **Strict Value-Based Figure Budget (Default 0–2 Figures on Initial Pass)**:
   - On the initial read, cap cropping at **0–2 essential figures** (typically **1 architecture/workflow diagram**, plus at most **1 motivation/comparison figure**). Defer secondary experiment/ablation curves to follow-up turns on demand.
   - **Skip** redundant, low-information, decorative, or easily summarized figures (e.g., routine hyperparameter curves or simple bar charts that one sentence/table explains better).
   - **Zero figures is completely valid**: If no figure meaningfully aids comprehension (or in Skim / Fast Text-Only mode), **skip PDF locating and cropping altogether** and deliver immediately.
2. **Resolve the PDF Path (Skip `locate` Whenever Possible)**:
   - If the user provided a local PDF path or the environment already exposes the uploaded attachment file path, **use it directly and do NOT run `locate`**.
   - Only when cropping is needed and no usable PDF file path is available, run `locate` using the full arXiv ID (with version if known) and/or title keywords:
     ```bash
     python3 "<SKILL_DIR>/scripts/paper_note_helper.py" locate \
       --arxiv "<arxiv_id>" \
       --query "<title_keywords>"
     ```
     *(Pass `--root "<dir>"` or set `PAPER_ROOTS` to target specific directories. On Windows use `python` or `py -3`. Explicit versions are boundary-matched strictly: `v2` never matches `v20` or `v1`. Exit codes: `0` = single unique verified match; `4` = `MULTI_MATCH` (multiple verified copies — show the paths and ask the user which copy/directory is preferred before treating any folder as `<orig_pdf_dir>`); `3` = `WEAK_MATCH` (unverified or different-version candidates — **ask the user to confirm before cropping from them**); `2` = not found. In sandboxed agents, try sandboxed first; if blocked outside workspace, retry the single locate/copy step unsandboxed and copy the PDF into `<WorkDir>/scratch/` so inspection and cropping run sandboxed. Remember `<orig_pdf_dir>` only when a single directory is uniquely confirmed.)*
3. **Inspect & Crop Fast (120 DPI Preview → 200 DPI Crop, Parallel Visual Check)**:
   - Run `inspect` with `--dpi 200 --preview-dpi 120` on only the needed pages (multi-page runs in parallel). `--preview-dir` saves lightweight 120 DPI PNGs (`page_<N>_preview.png`, ~4× lighter for vision) while all reported coordinates (`px=...`) are already in the **200 DPI crop frame** (including rotated pages):
     ```bash
     python3 "<SKILL_DIR>/scripts/paper_note_helper.py" inspect \
       --pdf "<scratch_pdf>" --pages "1,3" --dpi 200 --preview-dpi 120 --preview-dir "<WorkDir>/scratch/preview"
     ```
   - **Batch-inspect all preview PNGs in ONE parallel turn** (`read_file` in parallel, never sequentially) to read the four edges of each figure, write a single JSON crop spec (`[{name, page, x, y, w, h}, ...]`) excluding redundant English captions, and run `crop` (multi-figure runs in parallel) into `<WorkDir>/<short_name>_assets/`:
     ```bash
     python3 "<SKILL_DIR>/scripts/paper_note_helper.py" crop \
       --pdf "<scratch_pdf>" --out-dir "<WorkDir>/<short_name>_assets" --spec "<spec_json>" --dpi 200
     ```
   - **Parallel Visual Check**: Inspect **all** cropped PNGs **in parallel in a single turn** (`read_file` in parallel) to confirm zero clipping and crisp legibility. Re-crop only if a figure is actually clipped or unreadable.
   - *(Fallback: If no local PDF is available for cropping, inform the user briefly and place clean figure hints `> [建议对照原文 Fig. X（Page Y）]` without blocking the reading.)*

### Step 1.4: The 6-Question Framework & Illustrated Draft Preview
*(Applies to **Skim**, **Standard Deep Read**, and **Critique** modes; **skip in Focused Q&A mode**.)*

Read [references/wolai-template.md](./references/wolai-template.md) and draft the structured analysis (flat Q1–Q6 headings without tier groupings, keeping **延伸追问（Follow-up Hooks）** at the end). Follow three core readability & speed principles:
- **Guided Visual Reading (指图导读)**: Whenever a figure is embedded (here or in follow-up turns), **do NOT merely translate its English caption**. Pair it with 2–3 concise bullets (**怎么看这张图**) mapping specific visual blocks, arrows, colors, axes, or curves directly to the method modules, equations, or claims.
- **Comprehension First, Sharpness Over Quota (读懂优先，批判宁缺毋滥)**: Spend primary clarity budget on Q1–Q3 so the reader genuinely grasps how the paper works. In Q4–Q6, highlight **1–2 paper-specific, mechanism-grounded hard insights**; **do NOT pad with generic AI reviewer clichés** (e.g., "超参数偏多", "未报多次随机种子方差", "未测更大规模/其他任务", "推理/训练开销增加") unless the paper's own data or structure directly exposes that specific failure or undercuts a core claim.
- **3-Minute Scan Budget (精炼篇幅，提速生成与扫读)**: Aim for **~800–1200 Chinese characters** on the initial Phase 1 draft so both generation and human scanning stay crisp: keep Toy Walkthrough to **3–4 crisp numbered lines**, Symbol Table to **3–5 core symbols**, and Q4–Q6 to **1–2 points each (<= 2 sentences per point)**. Save exhaustive derivations and appendix details for follow-up turns.

1. **Q1. 真问题是什么？（Problem & Motivation）** — Concrete pain point, whether it is a genuine bottleneck, plus a tight **3-line "旧做法 vs 本文改动（Baseline → Delta）"** anchor bridging into Q2:
   - *前人基线怎么干* (1–2 plain lines explaining the prior mainstream pipeline; gloss unfamiliar acronyms on first use);
   - *卡在哪一步* (exact failure point in that baseline);
   - *本文只改了哪一刀* (the minimal conceptual change introduced by this paper).
   - Embed a motivation/comparison figure only if helpful (with **怎么看这张图**).
2. **Q2. 核心直觉与方法是什么？（Core Idea & Method）** — Make the mechanism truly click before/alongside math:
   - **Plain-language intuition**: 1–2 short everyday sentences with **no jargon stacking** (gloss unavoidable terms in parentheses).
   - **Concrete Single-Sample Walkthrough (具体样本端到端走查)**: Trace **one concrete input example** step-by-step from input → intermediate states → output, and explicitly note **train vs. inference differences**. *(For pure theory/survey papers without a data pipeline, give one minimal toy case or counterexample showing the theorem/taxonomy in action.)*
   - **Symbol & Shape Quick Reference (符号与维度速查)** *(whenever equations appear)*: Briefly define the 3–6 key symbols (meaning + tensor shape/type, and how they differ from the baseline) so no notation is left unexplained.
   - Break into 2–4 logical modules/formulas; embed the architecture/workflow figure if helpful, with **怎么看这张图** tying diagram blocks/arrows directly to the modules and equations.
3. **Q3. 核心证据到底证明了什么？（Evidence & Support）** — Adapt to paper type:
   - *Empirical / ML / Systems papers*: Quantitative table (benchmarks, metrics, baselines, `Table`/`Fig.` citations) + ablation & reporting rigor audit; embed a key result plot only if it conveys trends better than a table (with **怎么看这张图** calling out the decisive curves/regions).
   - *Theory / Survey / Design papers*: Core theorems/proofs and which assumptions they depend on, tightness/failure bounds, or architectural trade-offs with exact section/theorem citations.
4. **Q4. 核心假设与设计是否必要？（Assumptions & Necessity）** — 1–2 decisive implicit/explicit assumptions, necessity evaluation, and the exact boundary conditions where simpler baselines suffice.
5. **Q5. 代价与失效边界在哪里？（Limitations & Trade-offs）** — Explicitly separate **论文 / 实验直接暴露的不足** (with citations and figures only if informative) from **基于方法结构的分析推断**; keep to the 1–2 sharpest paper-specific failure modes (no boilerplate padding).
6. **Q6. 启发与下一步怎么改？（Takeaway & Next Steps）** — 1–2 transferable ideas + 1–2 concrete improvement directions targeting Q5's biggest limitation.

### Step 1.5: Phase 1 Delivery & Multi-Turn Follow-up Rules
- **Evidence grounding (all modes)**: Anchor claims to specific sections, equations, tables, or figures (`Sec. 3.4`, `Table 1`, `Fig. 4`). Never guess missing numbers on partial inputs.
- **In Focused Q&A Mode**: Reply directly and concisely in chat (embedding only the figure(s) cropped for that question). Do **not** write a full 6-question draft file, do **not** add generic follow-up hooks, and do **not** add a wolai export reminder unless the user asks to expand or export.
- **In Note Modes (Skim / Standard Deep Read / Critique)**:
  - **Deliver the Illustrated Draft**: Write `<WorkDir>/<short_name>_paper_note.md` (as a User-Facing Markdown Artifact in Antigravity, or local Markdown + chat response in other agents), embedding any cropped figures via absolute paths inside `<WorkDir>/<short_name>_assets/`.
  - **Follow-up hooks**: End with **1–2 sharp follow-up questions** targeting the paper's most debatable assumption, and remind the user they can keep asking questions and say **"定稿 / 导出 wolai 笔记"** whenever ready to pack the final `.zip`.
- **Subsequent Follow-up Turns (On-Demand Figure Cropping Allowed)**:
  - Answer follow-up questions directly in chat and reuse any PNGs already cropped in `<WorkDir>/<short_name>_assets/` (never re-crop existing figures).
  - If a follow-up question focuses on an **uncropped figure** (e.g., "图 3 两条曲线为什么分开"), crop that specific figure on demand into `<WorkDir>/<short_name>_assets/`, visually check it, and explain directly alongside the figure.
  - **Still do NOT generate any `.zip` file during follow-up turns.**

---

## Phase 2: Finalize & Export Single wolai `.zip`

**Trigger ONLY when the user explicitly asks to finalize/export** (e.g., "整理成笔记", "导出笔记", "生成wolai笔记", "定稿", "定稿打包").

### Step 2.1: Synthesize All Multi-Turn Insights into the Final Note
1. Update `<WorkDir>/<short_name>_paper_note.md` following [references/wolai-template.md](./references/wolai-template.md):
   - Fold deepened explanations, corrections, and insights uncovered during Phase 1 follow-up turns directly into Q1–Q6;
   - Include any figures cropped during initial read **or** follow-up turns in `<WorkDir>/<short_name>_assets/`;
   - Populate the **深度讨论沉淀（Multi-Turn Q&A Synthesis）** section with concise takeaways from every key follow-up Q&A;
   - Confirm the H1 title follows `# <Exact Paper Title>（<Venue Year>）` (or `# <Exact Paper Title>（ ）` if venue is not in the paper; never search the web).
2. **Optional Destination Lookup**:
   - If `<orig_pdf_dir>` is already known and uniquely confirmed, save the final `.zip` there.
   - If `<orig_pdf_dir>` is not yet known and the user wants it saved next to the original PDF, run `locate` once:
     - Exit `0` (single unique verified match): copy the `.zip` into `<orig_pdf_dir>`.
     - Exit `4` (`MULTI_MATCH`, multiple verified copies in different directories): **never silently pick a directory** — list the matching directories and ask the user where to copy the `.zip` (or deliver `<WorkDir>/scratch/<short_name>_wolai.zip` directly).
     - Exit `2` / `3` (`NOT_FOUND` / unconfirmed `WEAK_MATCH`): **do not block export or guess a directory** — deliver `<WorkDir>/scratch/<short_name>_wolai.zip` directly in chat.

### Step 2.2: Pack One Single wolai `.zip`
1. Run `pack` to rewrite image references (inline, `<...>`, parenthesized filenames, and reference-style `![alt][id]`, while ignoring fenced/inline code) to `./assets/` and convert GitHub alerts to wolai-friendly blockquotes. `pack` strictly restricts images to `<WorkDir>/<short_name>_assets` and the note directory, and exits non-zero if any referenced image is missing or outside allowed directories:
   ```bash
   python3 "<SKILL_DIR>/scripts/paper_note_helper.py" pack \
     --md "<WorkDir>/<short_name>_paper_note.md" \
     --assets-dir "<WorkDir>/<short_name>_assets" \
     --out-zip "<WorkDir>/scratch/<short_name>_wolai.zip" \
     --note-filename "<short_name>_paper_note.md"
   ```
2. If `<orig_pdf_dir>` is known and verified, copy the `.zip` into `<orig_pdf_dir>/<short_name>_wolai.zip`. *(In sandboxed agents where `<orig_pdf_dir>` is outside the sandbox, copy with a single copy command unsandboxed.)* Otherwise keep and link `<WorkDir>/scratch/<short_name>_wolai.zip`.
3. **No duplicate ZIP clutter**: If the user requests further edits after finalizing, update the preview first and **overwrite the same `<short_name>_wolai.zip`**—never create `_v2`, `_v3` duplicates.
4. Reply concisely with clickable links to the finalized note and the exported `.zip`.
