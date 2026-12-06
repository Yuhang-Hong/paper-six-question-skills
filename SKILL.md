---
name: paper-six-questions
description: >-
  Default skill for reading, explaining, understanding, and critically dissecting
  academic papers (PDF, arXiv, pasted text) interactively in chat using a
  6-question framework (problem, core idea, evidence, necessity, limitations,
  takeaway), with on-demand figure cropping and portable Markdown (+ relative
  assets) or wolai .zip export when finalized. Trigger on general paper reading
  and explanation requests such as "帮我讲解这篇论文", "讲讲这篇论文/paper",
  "带我读这篇论文", "解读这篇论文", "读论文", "精读论文", "帮我拆解这篇论文",
  "这篇论文讲了什么", "六问读论文", "3问速读/速读", "分析优缺点/局限", "挑刺",
  "找Idea和边界", or targeted questions about a paper's figures, tables, or
  formulas. Finalize/export triggers: "整理成笔记", "定型笔记", "导出笔记",
  "导出markdown", "导出md", "生成wolai笔记", "定稿打包". Not for full-text
  bilingual translation or side-by-side Chinese-English reading (use
  nature-reader) or formal mock peer review (use nature-reviewer).
---

# Paper Six-Questions Critical Reader & Portable Note Builder

This skill follows a **Two-Phase Workflow**:
1. **Phase 1 (Progressive Interactive Reading in Chat — No Premature Note File)**: Guide the user through the paper **directly in chat** rather than dumping a finalized note upfront. In the default **Standard Deep Read**, walk through the paper in **3 bite-sized interactive stages** (Stage A: Problem & Core Mechanism → Stage B: Evidence & Limitations → Stage C: Takeaways & Next Steps), pausing for questions between stages. Crop only figures that genuinely aid the current stage/question (typically **0–1 figure per turn**; never crop all figures upfront), reuse cropped PNGs across turns, and **do NOT write a finalized `.md` note artifact or export files during Phase 1**. After Stage C, the user may *optionally* opt into a **Guided Teach-Back (引导复述, Step 1.6)** — the user retells the paper in their own words while the AI only guides and completes the story.
2. **Phase 2 (Crystallize Final Note & Export Portable Markdown or wolai `.zip`)**: Triggered **only** when the user explicitly asks to finalize/export after understanding the paper; synthesizes all interactive stages, multi-turn Q&A insights, and cropped figures into one polished 6-question Markdown note (`<WorkDir>/<short_name>_paper_note.md`), validates every image reference, and exports either **portable Markdown** (`<short_name>_paper_note.md` + `./<short_name>_assets/`, **default** for Obsidian / Typora / VS Code / Notion) or a **single wolai `.zip`** (when the user explicitly requests wolai / ZIP packing) next to the original PDF (or directly in `<WorkDir>/scratch/` when working from a standalone attachment).

- **Paper Root Directories (Cross-Platform, Optional)**: Configured via `--root` (repeatable) or the `PAPER_ROOTS` environment variable (`:`-separated on macOS/Linux, `;`-separated on Windows). When unset, the helper auto-detects existing common folders (`~/Papers`, `~/Zotero`, `~/Downloads`, `~/Documents`, `~/Desktop`).
- **`<SKILL_DIR>`**: the directory that contains this `SKILL.md` (wherever the skill is installed). Always build helper commands from it so a different installed copy is never invoked by mistake.
- **Helper Script**: `<SKILL_DIR>/scripts/paper_note_helper.py` ([scripts/paper_note_helper.py](./scripts/paper_note_helper.py)) — cross-platform (macOS / Linux / Windows), Python 3 stdlib only, auto-selecting **Poppler** (`pdftoppm` / `pdftotext` / `pdfinfo`) or **PyMuPDF** (`fitz`) fallback. Invoke with `python3` (macOS/Linux; use `/opt/homebrew/bin/python3` if Apple Silicon system Python has arch mismatch) or `python` / `py -3` (Windows).
- **Note Template (Used in Phase 2 Finalization)**: [references/wolai-template.md](./references/wolai-template.md)
- **Cross-Agent Working Directory (`<WorkDir>`)**:
  - In **Antigravity**: use `<ArtifactDir>` for cropped PNGs (`<ArtifactDir>/<short_name>_assets/`) and, in **Phase 2 only**, the finalized User-Facing Markdown Artifact (`<ArtifactDir>/<short_name>_paper_note.md`).
  - In **other agents** (Claude Code, Codex, Cursor, Gemini CLI, etc.): use `<SystemTemp>/paper-six-questions/<short_name>` (`/tmp/...` on macOS/Linux, `%TEMP%\...` on Windows) for cropped PNGs and the finalized `.md`.

---

## Phase 1: Progressive Interactive Reading in Chat (Default)

> **CRITICAL RULE**: During Phase 1, **DO NOT** write a finalized `<short_name>_paper_note.md` artifact, **DO NOT** create `.zip` files, and **DO NOT** write any files into the user's paper directory. Teach and discuss **directly in chat** so the user truly digests the paper before crystallizing notes. Crop helpful figures on demand into `<WorkDir>/<short_name>_assets/` and reuse already-cropped PNGs without re-cropping.

### Step 1.1: Determine Title & Venue (No Web Search)
1. Extract the exact paper title and any printed venue/year directly from the paper (first page, header, footer, or PDF metadata). Keep the paper title strictly in its original language (for English papers, keep the entire title line in pure English with ASCII parentheses — never mix Chinese words or full-width Chinese punctuation into an English paper title).
2. **Verified local filename fallback (still no web search or guessing)**: If the PDF prints a venue without a year (common on CVF Open Access watermarks like `This CVPR paper...`) or omits venue/year, and the **original local PDF filename** is already known (or uniquely verified via `locate --match-file` in Phase 2) and explicitly contains an unambiguous venue + year token (e.g., `..._CVPR_2026_paper.pdf`), you may use that filename to complete `(<Venue Year>)`. **Never** search the web or guess the year from references/acknowledgments.
3. If the paper still does not state a formal publication venue (e.g., arXiv preprint with no venue printed), leave the venue blank as `()` so the user can fill it in manually.
4. Format the title strictly as:
   - Venue & year confirmed: `# <Exact Paper Title> (<Venue Year>)`
   - Venue printed without year (and no verified filename year): `# <Exact Paper Title> (<Venue>)`
   - Venue not visible: `# <Exact Paper Title> ()`

### Step 1.2: Choose Reading Mode & Interactive Rhythm
All Phase 1 modes reply **directly in chat** (no finalized note file yet):
1. **Focused Q&A Mode (定向提问)** — when the user asks a specific question (e.g., "只讲图 2", "图 2 的横轴是什么", "它比 SOTA 多做了什么", "这个公式怎么推导"):
   - **Fast-path rule (overrides Steps 1.4–1.5 multi-stage flow)**: Answer that exact question directly in chat with only the figure(s) needed (0–1 figure via Step 1.3 if helpful), anchored to exact sections/figures/tables. Point directly to the figure's visual regions, arrows, axes, or curves instead of translating the caption. Do **not** dump Q1–Q6, do **not** generate a note file, do **not** append generic follow-up hooks, and do **not** append a wolai export reminder unless asked, and do **not** offer Guided Teach-Back.
2. **Skim Mode (3问速读)** — triggered by "速读", "快速看", "3问", "筛文献":
   - Reply concisely in chat in 1 turn covering **Q1 (Problem & Baseline → Delta)**, **Q2 (Plain Intuition & Core Idea)**, and **Q6 (Takeaway / Relevance)**. **Default to 0 cropped figures (1-turn fast delivery)** unless the user explicitly asks for figures. Do **not** offer Guided Teach-Back.
3. **Standard Deep Read (分步渐进带读, Default)** — triggered by general paper reading/dissection requests:
   - Guide the user through the 6 questions in **3 interactive stages** (Step 1.4), starting with **Stage A (Q1 + Q2 only, ~400–600 Chinese chars, 0–1 figure)** and pausing for user feedback/questions before moving to Stage B (Q3–Q5) and Stage C (Q6).
   - **One-Shot Override**: Only if the user explicitly asks for all 6 questions at once (e.g., `"一次讲完六问"`, `"直接给完整六问"`), deliver Q1–Q6 concisely in chat (~800–1200 chars, 0–2 figures) while still holding off on `.zip` / note finalization until requested. End with the same three exits as Stage C (discuss / optional Guided Teach-Back / finalize).
4. **Critique & Ideation Mode (挑刺 / 找 Idea)** — triggered by "挑刺", "找问题", "找Idea", "边界", "局限性":
   - Give a 2-sentence recap of Q1–Q2 (including Baseline → Delta), then focus directly on **Q3 (Evidence audit)**, **Q4 (Assumptions & Necessity)**, **Q5 (Limitations & Failure Modes)**, and **Q6 (How to improve)** in chat, cropping at most 1–2 figures that directly illuminate key evidence or failure modes.

- **Reader-Friendly Terminology Calibration (All Modes)**: Write so a reader from an adjacent subfield can follow without looking up every prior acronym — briefly gloss unfamiliar baseline names or technical terms on first mention. Switch to terse expert shorthand only if explicitly requested.
- **Fast Text-Only Option**: If the user asks for "极速读", "快速版", or "先不裁图", skip Step 1.3 (`locate`/`inspect`/`crop`) completely and reply in a single turn.

### Step 1.3: Selective Figure Decision & Optional Local PDF Lookup
1. **Strict Value-Based Figure Budget (0–1 Figure per Stage; <= 2 on One-Shot)**:
   - In **Stage A (Turn 1)** of Standard Deep Read, crop **at most 1 essential figure** (typically the main architecture/workflow diagram). Defer experiment/ablation plots to Stage B or follow-up turns on demand.
   - **Reuse existing crops**: If a figure was already cropped earlier in `<WorkDir>/<short_name>_assets/`, link and reuse it directly without re-cropping.
   - **Skip** decorative or table-replaceable figures; **0 figures** is completely valid (especially in Skim / Fast Text-Only mode), skipping PDF lookup and cropping altogether.
2. **Resolve the PDF Path (Skip `locate` Whenever Possible)**:
   - **Priority 1 — Explicit Path**: If the user provided a local PDF path (e.g., pasted path, `@file` reference, or CLI/IDE drag-and-drop) or the environment already exposes the attachment file path, **use it directly and do NOT run `locate`**.
   - **Priority 2 — Agent-Saved Uploaded Copy (Skip `locate` in Phase 1)**: When the user uploaded a PDF in chat without a path in the prompt text, check the agent's local upload cache first:
     - **Antigravity**: check `<ArtifactDir>/.user_uploaded/` (or read `media[].uri` from the latest `USER_INPUT` entry in `<ArtifactDir>/.system_generated/logs/transcript.jsonl`). If a `.pdf` is found, use it directly for `inspect` and `crop` — **do NOT run `locate` during Phase 1**.
     - **Other agents** (Claude Desktop / Cowork, Codex, Cursor, etc.): check the session's uploaded-files folder if one exists (e.g., `/mnt/user-data/uploads/` or any agent-managed upload cache) before searching external directories.
   - **Priority 3 — Fallback `locate`**: Only when cropping is needed and neither Priority 1 nor Priority 2 yields a PDF path (e.g., user gave an arXiv ID or pasted text), run `locate` using the full arXiv ID (with version if known) and/or title keywords:
     ```bash
     python3 "<SKILL_DIR>/scripts/paper_note_helper.py" locate \
       --arxiv "<arxiv_id>" \
       --query "<title_keywords>"
     ```
     *(Pass `--root "<dir>"` or set `PAPER_ROOTS` to target specific directories. Pass `--match-file "<uploaded_pdf>"` to match an uploaded copy against local libraries by exact file size + SHA-256 hash. On Windows use `python` or `py -3`. Explicit versions are boundary-matched strictly: `v2` never matches `v20` or `v1`. Exit codes: `0` = single unique verified match; `4` = `MULTI_MATCH` (multiple verified copies — show the paths and ask the user which copy/directory is preferred before treating any folder as `<orig_pdf_dir>`); `3` = `WEAK_MATCH` (unverified or different-version candidates — **ask the user to confirm before cropping from them**); `2` = not found. In sandboxed agents, try sandboxed first; if blocked outside workspace, retry the single locate/copy step unsandboxed and copy the PDF into `<WorkDir>/scratch/` so inspection and cropping run sandboxed. Remember `<orig_pdf_dir>` only when a single directory is uniquely confirmed.)*
3. **Inspect & Crop Fast (120 DPI Preview → 200 DPI Crop, Parallel Visual Check)**:
   - Run `inspect` with `--dpi 200 --preview-dpi 120` on only the needed pages (multi-page runs in parallel). `--preview-dir` saves lightweight 120 DPI PNGs (`page_<N>_preview.png`, ~4× lighter for vision) while all reported coordinates (`px=...`) are already in the **200 DPI crop frame** (including rotated pages):
     ```bash
     python3 "<SKILL_DIR>/scripts/paper_note_helper.py" inspect \
       --pdf "<scratch_pdf>" --pages "3" --dpi 200 --preview-dpi 120 --preview-dir "<WorkDir>/scratch/preview"
     ```
   - **Batch-inspect all preview PNGs in ONE parallel turn** (`read_file` in parallel) to locate figure edges, write a single JSON crop spec (`[{name, page, x, y, w, h}, ...]`) excluding English captions, and run `crop` (multi-figure runs in parallel) into `<WorkDir>/<short_name>_assets/`:
     ```bash
     python3 "<SKILL_DIR>/scripts/paper_note_helper.py" crop \
       --pdf "<scratch_pdf>" --out-dir "<WorkDir>/<short_name>_assets" --spec "<spec_json>" --dpi 200
     ```
   - **Parallel Visual Check**: Inspect **all** newly cropped PNGs **in parallel in a single turn** (`read_file` in parallel) to confirm zero clipping and crisp legibility. Re-crop only if clipped or unreadable.
   - *(Fallback: If no local PDF is available for cropping, briefly note it and place clean figure hints `> [建议对照原文 Fig. X（Page Y）]` without blocking the reading.)*

### Step 1.4: The 3-Stage Interactive Reading Flow (6-Question Outline)
*(Applies to **Standard Deep Read**; **skip in Focused Q&A mode**.)*

Follow three core readability & sharpness principles across all stages:
- **Guided Visual Reading (指图导读)**: Whenever referencing/showing a cropped figure, **do NOT merely translate its English caption**. Pair it with 2–3 concise bullets (**怎么看这张图**) mapping specific visual blocks, arrows, colors, axes, or curves directly to the method modules, equations, or claims.
- **Comprehension First, Sharpness Over Quota (读懂优先，批判宁缺毋滥)**: Make sure the user genuinely grasps how the paper works before critiquing. In Q4–Q6, highlight **1–2 paper-specific, mechanism-grounded hard insights**; **do NOT pad with generic AI reviewer clichés** (e.g., "超参数偏多", "未报多次随机种子方差", "未测更大规模/其他任务", "推理/训练开销增加") unless the paper's own data or structure directly exposes that failure or undercuts a core claim.
- **Bite-Sized Pacing (每步聚焦，不一口气灌满)**: Keep **Stage A** to ~400–600 Chinese characters and **Stage B / C** equally crisp so each turn is effortless to digest and discuss.

#### Stage A (Turn 1 — 主线与核心机制：Q1 + Q2)
Deliver directly in chat (do **not** write a `.md` note file yet; do **not** jump ahead to Q3–Q6):
- Header with exact title & venue (`# <Exact Paper Title> (<Venue Year>)` or `()`, pure English for English papers with ASCII parentheses) + 1-sentence plain-language summary.
- **Q1. 真问题是什么？（Problem & Motivation）**: Concrete pain point + tight **3-line "旧做法 vs 本文改动（Baseline → Delta）"** anchor:
  - *前人基线怎么干* (1–2 plain lines; gloss unfamiliar acronyms on first use);
  - *卡在哪一步* (exact failure point in that baseline);
  - *本文只改了哪一刀* (minimal conceptual change introduced by this paper).
- **Q2. 核心直觉与方法是什么？（Core Idea & Method）**:
  - **Plain-language intuition**: 1–2 everyday sentences (no jargon stacking).
  - **1 key architecture/workflow figure** (cropped into `<WorkDir>/<short_name>_assets/`, linked in chat) + **怎么看这张图** (2–3 bullets tying visual blocks/arrows to modules/equations).
  - **Concrete Single-Sample Walkthrough (具体样本走查)**: 3–4 crisp numbered lines tracing **one concrete input example** end-to-end (input → key intermediate step → output), explicitly noting **train vs. inference differences**. *(For pure theory/survey papers, give one minimal toy case or counterexample.)*
  - **Core Symbols (3–5 symbols)** *(only when equations are central)*: compact meaning + shape + delta vs. baseline.
- **Stage A Check-In**: Pause and ask briefly whether the mechanism clicks, whether any module/equation needs deeper explanation, or if the user is ready for **Stage B (实验证据与方法漏洞)**.

#### Stage B (On User Signal — 证据、假设与失效边界：Q3 + Q4 + Q5)
Triggered when the user says `"继续"`, `"下一步"`, `"看实验和缺点"`, etc. (after resolving any Stage A follow-ups):
- **Q3. 核心证据到底证明了什么？（Evidence & Support）**:
  - *Empirical / ML / Systems papers*: Concise quantitative table (benchmarks, metrics, baselines, `Table`/`Fig.` citations) + ablation & reporting rigor audit; crop at most 1 key result plot on demand if trends beat a table (with **怎么看这张图**).
  - *Theory / Survey / Design papers*: Core theorems/proofs, assumption tightness, failure bounds, or architectural trade-offs with exact citations.
- **Q4. 核心假设与设计是否必要？（Assumptions & Necessity）**: 1–2 decisive implicit/explicit assumptions and exact boundary conditions where simpler baselines suffice.
- **Q5. 代价与失效边界在哪里？（Limitations & Trade-offs）**: Explicitly separate **论文 / 实验直接暴露的不足** from **基于方法结构的分析推断**; strictly 1–2 paper-specific hard flaws (no boilerplate).
- **Stage B Check-In**: Pause and ask if the user wants to challenge/inspect any experiment or flaw (or crop an extra figure), or proceed to **Stage C (启发、改进方向与是否定型笔记)**. *(If the user asks `"把剩下的全讲完"`, combine Stage B + Stage C cleanly.)*

#### Stage C (On User Signal — 启发与收尾：Q6)
Triggered when the user says `"继续"`, `"讲启发和改法"`, etc.:
- **Q6. 启发与下一步怎么改？（Takeaway & Next Steps）**: 1–2 transferable ideas + 1–2 concrete improvements directly targeting Q5's biggest flaw.
- **Open Discussion & Three Exits**: Pose **1–2 sharp open questions** on the paper's most debatable design choice, then offer three low-pressure exits (never force any):
  1. keep discussing freely;
  2. say **"换我讲一遍 / 引导我复述 / 开启反问"** to start the optional **Guided Teach-Back** (Step 1.6) — the user retells the paper and the AI guides;
  3. say **"整理成笔记 / 导出 Markdown / 导出 wolai 笔记"** to crystallize and export.

### Step 1.5: Phase 1 Multi-Turn Q&A & Evidence Grounding
- **Evidence grounding (all modes)**: Anchor claims to exact sections, equations, tables, or figures (`Sec. 3.3`, `Table 1`, `Fig. 2`). Never guess missing numbers on partial inputs.
- **On-Demand Follow-up Q&A**: Answer follow-ups directly in chat and reuse already-cropped PNGs in `<WorkDir>/<short_name>_assets/`. If a follow-up asks about an **uncropped figure** (e.g., "图 3 的曲线怎么看"), crop that figure on demand, visually check it, and explain directly alongside it.
- **Wait for explicit finalization**: Still do **NOT** write a finalized `.md` note artifact or `.zip` during Phase 1 follow-ups.

### Step 1.6: Guided Teach-Back (引导复述, Optional — User Opt-In Only)
Purpose: **learning through telling**, not testing. The user retells the paper in their own words (what problem, core idea, how it works) so the understanding truly sticks. The AI is a **guide**, never an examiner.

- **Trigger (explicit only)**: the user says e.g. `"换我讲一遍"`, `"引导我复述"`, `"开启反问"` (after Stage C / One-Shot, or any time after the reading). Never start it on your own, never in Focused Q&A / Skim mode. Do not treat `"考考我"`-style quiz requests as this mode's default tone; stay guiding.
- **Three principles (judge the rest freely; do not run a fixed script)**:
  1. **Hand over the mic, no exam**: open with one relaxed invitation (user may start anywhere: problem / core idea / how it works / what struck them). **Forbidden**: numbered question lists, grading, scoring, right/wrong verdicts, "你漏了…" diagnostics.
  2. **Complete, don't diagnose**: silently track the storyline (**问题 → 核心思想 → 怎么解决 → 结论/边界**). Accept what the user said, then follow their last sentence to the next link. Where a link is missing or fuzzy, phrase it as *statement + invitation* ("刚才 Fig. 2 层间有个小步骤，你可以顺着按自己的理解接着讲") — prefer no question marks — and say "我们把这一步接上" rather than "你漏了". Give a clue first (a figure, the analogy, a walkthrough step); only when the user says they can't recall, complete it in 2–3 plain sentences.
  3. **End when the story is told**: stop once the user has connected the main line (usually 2–3 rounds, no hard cap; user may say "跳过 / 导出笔记" anytime). Close by weaving **the user's own wording** into a clean 30–60 second spoken version, then return to the three exits.
- **Prioritize what the user struggled with in Phase 1** (their follow-up questions) over mechanically covering the summary.
- **Example tone**:
  ```text
  AI：换你来讲讲这篇论文吧。从它想解决的问题，或你印象最深的地方说起都行，不用完整。
  用户：以前方法长上下文会丢细节，它想把关键信息压缩留下来……具体怎么留我说不清。
  AI：问题和核心直觉你已经抓准了。“怎么留”这一步，对应 Fig. 2 里层间多出的那个小步骤，你可以顺着按自己的理解接着讲。
  用户：哦，先给 token 打重要性分，只留高分的，低分的合并。
  AI：这样主线就通了：长上下文丢细节 → 只留关键信息 → 层间按重要性筛选并合并。这就是你现在能直接讲给别人的版本。
  ```
- **No files**: the whole step stays in chat (consistent with Phase 1 rules).

---

## Phase 2: Crystallize Final Note & Export (Markdown Default / wolai `.zip`)

**Trigger ONLY when the user explicitly asks to finalize/export** (e.g., "整理成笔记", "定型笔记", "导出笔记", "导出markdown", "导出md", "生成wolai笔记", "定稿", "定稿打包").

### Step 2.1: Synthesize All Stages & Multi-Turn Insights into the Final Note
1. **Follow-up Coverage Check & User-Driven Depth Preservation (BEFORE writing)**:
   - Audit every follow-up question and deep-dive topic the user raised during Phase 1 (e.g., "详细讲解方法部分", "推导 Eq. X", "展开看消融表/图 3").
   - **Never over-compress user-requested deep dives**: While unasked baseline sections stay concise, any module, equation derivation, layer-by-layer data flow, experimental breakdown, or implementation subtlety that the user explicitly asked to expand MUST be preserved with **full clarity and depth** inside its matching `Q1`–`Q6` section — do **not** squeeze it back into a 2-line summary or dump it only as a terse bullet at the bottom.
   - **Supersede earlier explanations with the version that clicked (no dialogue logs)**: If the same concept was explained multiple times until a later explanation/analogy/concrete example finally clicked for the user, **replace** the earlier confusing explanation instead of keeping both versions as a chat log; when the earlier pass had the formal equations and the later pass had the intuitive analogy/example that clicked, **fuse them cleanly** (intuitive example/analogy first, followed directly by the rigorous math).
   - **If Guided Teach-Back was used**: fold the points the user only grasped during retelling into the matching `Q1`–`Q6` using the "version that clicked" rule. Add the user's retelling as a short `## 我的复述` section **only if the user asks** (e.g., "把我的复述也放进笔记"); by default it stays out of the note.
2. **Optional Destination & Original Filename Lookup (Run BEFORE writing when exporting)**:
   - If `<orig_pdf_dir>` is already known and uniquely confirmed, keep it for saving the exported file(s).
   - If `<orig_pdf_dir>` is not yet known and the user asks to finalize/export directly (or when working from a randomly renamed upload whose venue/year was incomplete in Phase 1), run `locate` once **before** writing the final note (pass `--match-file "<uploaded_pdf>"` for fast, exact size + SHA-256 matching, optionally alongside `--arxiv`/`--query` as fallback):
     - Exit `0` (single unique verified match): record `<orig_pdf_dir>` for saving the export; if the note's venue/year is still incomplete (e.g., CVF Open Access `(CVPR)` without year) and the verified original filename explicitly includes an unambiguous venue + year (e.g., `*_CVPR_2026_paper.pdf`), complete `(<Venue Year>)` in the H1 title and metadata card.
     - Exit `4` (`MULTI_MATCH`, multiple verified copies in different directories): **never silently pick a directory** — list the matching directories and ask the user where to save the export (or deliver from `<WorkDir>/scratch/` directly).
     - Exit `2` / `3` (`NOT_FOUND` / unconfirmed `WEAK_MATCH`): **do not block export or guess a directory** — deliver the exported output directly from `<WorkDir>/scratch/` in chat.
3. Read [references/wolai-template.md](./references/wolai-template.md) and write `<WorkDir>/<short_name>_paper_note.md` (as a User-Facing Markdown Artifact in Antigravity, or local Markdown in other agents) for the **first time** now:
   - Organize the complete reading cleanly into flat `## Q1`–`## Q6` headings (preserving `Baseline → Delta`, Toy Walkthrough, Symbol Table, `怎么看这张图`, sharp Q4–Q6 insights, and **all user-requested deep dives in full fidelity**);
   - Embed all figures cropped across Phase 1 in `<WorkDir>/<short_name>_assets/` via absolute paths (for preview) so `export` / `pack` rewrites them cleanly;
   - Populate **深度讨论沉淀（Multi-Turn Q&A Synthesis）** with cross-cutting/open-ended Q&A takeaways and brief pointers to where each user-asked deep dive was fully integrated into Q1–Q6;
   - Confirm the H1 title follows `# <Exact Paper Title> (<Venue Year>)` (or `(<Venue>)` / `()` if still absent from both the paper and any verified original filename; never search the web; keep English paper titles pure English without Chinese punctuation).
4. **Preview-First vs. Direct Export**:
   - If the user asks to inspect/review the organized note first (e.g., "把整理的笔记给我看一下", "先整理成笔记预览"), write `<WorkDir>/<short_name>_paper_note.md`, show the synthesized note directly in chat (do **not** force the user to click an artifact just to read it), and **wait for confirmation before exporting**.
   - If the user asks to finalize/export directly (e.g., "导出笔记", "导出 markdown", "导出 md", "定稿", "定稿打包", "导出 wolai 笔记"), proceed straight to Step 2.2.

### Step 2.2: Export Portable Markdown (Default) or Single wolai `.zip`
Choose the export format based on the user's request (both `export` and `pack` enforce the same strict image validation: allow only `<WorkDir>/<short_name>_assets` and the note directory, ignore fenced/inline code, support parenthesized/apostrophe/reference-style images, strip leaked local reference paths, convert GitHub alerts to universal blockquotes, and fail loudly if any referenced image is missing or refused):

1. **Format A — Portable Markdown (Default: `"导出笔记"`, `"导出 markdown"`, `"导出 md"`, `"只导出 markdown"`, `"定稿"`, or any general export request without mentioning wolai/ZIP)**:
   - Run `export` to write `<short_name>_paper_note.md` with relative `./<short_name>_assets/` links (prevents filename collisions across multiple papers in the same folder; creates **no empty folder** when 0 images are referenced):
     ```bash
     python3 "<SKILL_DIR>/scripts/paper_note_helper.py" export \
       --md "<WorkDir>/<short_name>_paper_note.md" \
       --assets-dir "<WorkDir>/<short_name>_assets" \
       --out-dir "<WorkDir>/scratch/export" \
       --note-filename "<short_name>_paper_note.md" \
       --assets-subdir "<short_name>_assets"
     ```
   - If `<orig_pdf_dir>` is known and verified, copy `<WorkDir>/scratch/export/<short_name>_paper_note.md` (and `<WorkDir>/scratch/export/<short_name>_assets/` if created) into `<orig_pdf_dir>/`. *(In sandboxed agents where `<orig_pdf_dir>` is outside the sandbox, run `export` sandboxed first and copy with a single copy command unsandboxed.)* Otherwise keep and link `<WorkDir>/scratch/export/<short_name>_paper_note.md`.
2. **Format B — Single wolai `.zip` (On Request: `"导出 wolai 笔记"`, `"生成 wolai 笔记"`, `"定稿打包"`, `"打成 zip"`)**:
   - Run `pack` (omitting `--note-filename`) so the helper automatically uses the leading `# <Exact Paper Title> (<Venue Year>)` H1 as the in-ZIP `.md` filename (which wolai uses as the page title), strips the duplicate leading H1 from the body, and rewrites image references to `./assets/` inside a single wolai-importable `.zip`:
     ```bash
     python3 "<SKILL_DIR>/scripts/paper_note_helper.py" pack \
       --md "<WorkDir>/<short_name>_paper_note.md" \
       --assets-dir "<WorkDir>/<short_name>_assets" \
       --out-zip "<WorkDir>/scratch/<short_name>_wolai.zip"
     ```
   - If `<orig_pdf_dir>` is known and verified, copy `<WorkDir>/scratch/<short_name>_wolai.zip` into `<orig_pdf_dir>/<short_name>_wolai.zip`. *(Copy with a single command unsandboxed if outside the sandbox.)* Otherwise keep and link `<WorkDir>/scratch/<short_name>_wolai.zip`.
3. **No duplicate export clutter**: If the user requests further edits after exporting, update `<WorkDir>/<short_name>_paper_note.md` first and **overwrite the same exported files** (`<short_name>_paper_note.md` + `<short_name>_assets/` or `<short_name>_wolai.zip`)—never create `_v2`, `_v3` duplicates.
4. Reply concisely with clickable links to the finalized note and exported file(s).
