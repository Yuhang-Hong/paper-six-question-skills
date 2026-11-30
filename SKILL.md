---
name: paper-six-questions
description: >-
  Two-phase illustrated critical reading and wolai note-generation framework for
  academic papers using a 6-question workflow (Problem, Core Idea,
  Evidence, Assumptions/Necessity, Limitations/Trade-offs, Takeaway/Next Steps).
  In Phase 1 (first reading + multi-turn Q&A), it selectively crops only figures
  that genuinely aid comprehension (0 to N figures), auto-locating the local PDF
  when needed, and delivers an illustrated reading preview so the user can
  understand the paper visually and ask follow-up questions—WITHOUT creating any
  .zip file. In Phase 2 (triggered ONLY when the user asks to finalize/export,
  e.g., "整理成笔记", "导出笔记", "生成wolai笔记", "定稿打包"), it merges all
  multi-turn insights, reuses the cropped figures, updates the final note, and
  writes a single wolai-ready .zip next to the original PDF.
  Use when the user asks to read, dissect, or analyze a paper's problem, method,
  pros/cons, necessity, or research value (e.g., "六问读论文", "3问速读",
  "帮我拆解这篇论文", "分析这篇文章的问题/方法/优缺点", "找这篇论文的Idea和边界").
  Do NOT use for full-text bilingual translation (use nature-reader) or formal
  3-referee mock peer review reports (use nature-reviewer).
---

# Paper Six-Questions Critical Reader & wolai Note Builder

This skill follows a **Two-Phase Workflow**:
1. **Phase 1 (Visual Reading & Multi-Turn Discussion)**: On the first turn, judge which figures genuinely help understanding (0 to N figures; never crop all figures). If any figure is worth including, auto-locate the local PDF, crop only those helpful figures **once**, and present an **illustrated 6-question reading preview** so the user can understand the paper visually and freely ask follow-up questions—**without generating any `.zip` file**.
2. **Phase 2 (Finalize & Export Single wolai `.zip`)**: Triggered **only** when the user explicitly asks to finalize/export; merges all multi-turn Q&A insights into the note, reuses any already-cropped figures, and writes a **single** wolai `.zip` next to the original PDF.

- **Paper Root Directories (Cross-Platform)**: Configured via `--root` (repeatable) or the `PAPER_ROOTS` environment variable (`:`-separated on macOS/Linux, `;`-separated on Windows). When unset, the helper auto-detects existing common folders (`~/Papers`, `~/Zotero`, `~/Downloads`, `~/Documents`, `~/Desktop`).
- **Helper Script**: `~/.agents/skills/paper-six-questions/scripts/paper_note_helper.py` ([scripts/paper_note_helper.py](./scripts/paper_note_helper.py)) — cross-platform (macOS / Linux / Windows), Python 3 stdlib only, auto-selecting **Poppler** (`pdftoppm` / `pdftotext`) or **PyMuPDF** (`fitz`) fallback. Invoke with `python3` (macOS/Linux; use `/opt/homebrew/bin/python3` if Apple Silicon system Python has arch mismatch) or `python` / `py -3` (Windows).
- **wolai Note Template**: [references/wolai-template.md](./references/wolai-template.md)
- **Cross-Agent Working Directory (`<WorkDir>`)**:
  - In **Antigravity**: use `<ArtifactDir>` so the illustrated draft renders as an inline User-Facing Markdown Artifact preview.
  - In **other agents** (Claude Code, Codex, Cursor, Gemini CLI, etc.): use `<SystemTemp>/paper-six-questions/<short_name>` (`/tmp/...` on macOS/Linux, `%TEMP%\...` on Windows) for cropped PNGs and the draft `.md`, and present the Markdown with image paths directly in chat.

---

## Phase 1: Illustrated First Read & Multi-Turn Discussion (Default)

> **CRITICAL RULE**: During Phase 1, **DO NOT** create `.zip` files and **DO NOT** write any files into the user's paper directory. Crop helpful figures **once** on the initial reading turn to aid comprehension, then handle all follow-up Q&A purely in chat until the user explicitly asks to finalize/export.

### Step 1.1: Determine Title & Venue (No Web Search)
1. Extract the exact paper title and any printed venue/year directly from the paper (first page, header, or footer).
2. **Do NOT search the web for the venue.** If the paper does not state a formal publication venue (e.g., arXiv preprint with no venue printed), leave the venue blank as `（ ）` so the user can fill it in manually.
3. Format the title strictly as:
   - Venue visible in paper: `# <Exact Paper Title>（<Venue Year>）`
   - Venue not visible in paper: `# <Exact Paper Title>（ ）`

### Step 1.2: Choose Reading Mode
Select based on the user's request (default to **Standard 6-Question Deep Read**):
1. **Skim Mode (3问速读)** — triggered by "速读", "快速看", "3问", "筛文献":
   - Answer **Q1 (Problem)**, **Q2 (Core Idea)**, and **Q6 (Takeaway / Relevance)** concisely (crop at most 1–2 key overview figures if genuinely helpful, or keep text-only).
2. **Standard Deep Read (6问精读, Default)** — triggered by general paper reading/dissection requests:
   - Answer all **6 questions (Q1–Q6)**, selectively embedding only figures that genuinely aid comprehension (0 to N figures; never crop all figures).
3. **Critique & Ideation Mode (挑刺 / 找 Idea)** — triggered by "挑刺", "找问题", "找Idea", "边界", "局限性":
   - Give a 2-sentence recap of Q1–Q2, then devote most depth to **Q3 (Evidence audit)**, **Q4 (Assumptions & Necessity)**, **Q5 (Limitations & Failure Modes)**, and **Q6 (How to improve)**, cropping only figures that directly illuminate key evidence or failure modes.

### Step 1.3: Selective Figure Decision & Auto-Locate Local PDF (Once on Initial Read)
1. **Strict Value-Based Figure Selection (Do NOT crop all figures)**:
   - Judge which figures **genuinely help the user understand** the paper's core problem, architecture/dataflow, or critical evidence/failure modes (typically motivation comparisons or method diagrams).
   - **Skip** redundant, low-information, decorative, or easily summarized figures (e.g., routine hyperparameter curves or simple bar charts that one sentence/table explains better).
   - **Zero figures is completely valid**: If the paper has no figures that meaningfully aid comprehension, **skip PDF locating and cropping altogether** and deliver a clean text + table note.
2. **Locate the local PDF (Cross-Platform 4-Tier Search)** *(only when at least one figure is worth cropping, or later in Phase 2 when locating `<orig_pdf_dir>` for ZIP output)*: If the user dragged the PDF as a chat attachment without giving a path, run the helper script using the arXiv ID (preferred) or title keywords. It searches across `--root` / `PAPER_ROOTS` / auto-detected folders via: (1) arXiv ID in filename → (2) title keywords in filename → (3) OS index (`mdfind` on macOS / `es.exe` Everything on Windows) → (4) cross-platform page-1 text scan of recent PDFs (handles renamed PDFs without any OS index):
   ```bash
   python3 ~/.agents/skills/paper-six-questions/scripts/paper_note_helper.py locate \
     --arxiv "<arxiv_id>" \
     --query "<title_keywords>"
   ```
   *(Pass `--root "<dir>"` to target specific directories, or set `PAPER_ROOTS`. On Windows use `python` or `py -3`. In sandboxed agents, try sandboxed first; if blocked outside workspace, retry the single locate/copy step unsandboxed and copy the PDF into `<WorkDir>/scratch/` so inspection and cropping run sandboxed. Remember `<orig_pdf_dir>` for Phase 2.)*
3. **Inspect & Crop ONLY the Selected Helpful Figures**:
   - Run `inspect` at 250 DPI on only the needed pages to get pixel coordinates:
     ```bash
     python3 ~/.agents/skills/paper-six-questions/scripts/paper_note_helper.py inspect \
       --pdf "<scratch_pdf>" --pages "1,3" --dpi 250
     ```
   - Write a JSON crop spec (`[{name, page, x, y, w, h}, ...]`) excluding redundant English figure captions, and run `crop` into `<WorkDir>/<short_name>_assets/`:
     ```bash
     python3 ~/.agents/skills/paper-six-questions/scripts/paper_note_helper.py crop \
       --pdf "<scratch_pdf>" --out-dir "<WorkDir>/<short_name>_assets" --spec "<spec_json>" --dpi 250
     ```
   - **Mandatory Visual Check**: Inspect **every** cropped PNG (via `read_file` or image viewer) to confirm zero clipping and crisp legibility. Re-crop any imperfect figure before delivering.
   - *(Fallback: If the local PDF cannot be located, inform the user briefly and place clean figure hints `> [建议对照原文 Fig. X（Page Y）]` without blocking the reading.)*

### Step 1.4: The 6-Question Framework & Illustrated Draft Preview
Read [references/wolai-template.md](./references/wolai-template.md) and draft the structured analysis (flat Q1–Q6 headings without tier groupings, keeping **延伸追问（Follow-up Hooks）** at the end):

1. **Q1. 真问题是什么？（Problem & Motivation）** — Concrete pain point, where prior SOTA fails, whether it is a genuine bottleneck; embed a motivation/comparison figure only if helpful.
2. **Q2. 核心直觉与方法是什么？（Core Idea & Method）** — Start with a **one-sentence plain-language intuition**, then break into 2–4 logical modules/formulas; embed the architecture/workflow figure if helpful.
3. **Q3. 实验到底证明了什么？（Evidence & Results）** — Quantitative table (benchmarks, metrics, baselines, `Table`/`Fig.` citations) + ablation & reporting rigor audit; embed a key result plot only if it conveys trends better than a table.
4. **Q4. 核心假设与设计是否必要？（Assumptions & Necessity）** — Explicit/implicit assumptions, necessity evaluation, and boundary conditions where simpler baselines suffice.
5. **Q5. 代价与失效边界在哪里？（Limitations & Trade-offs）** — Explicitly separate **论文 / 实验直接暴露的不足** (with citations and figures only if informative) from **基于方法结构的分析推断**.
6. **Q6. 启发与下一步怎么改？（Takeaway & Next Steps）** — 1–2 transferable ideas + 1–2 concrete improvement directions targeting Q5's biggest limitation.

### Step 1.5: Phase 1 Delivery & Multi-Turn Follow-up Rules
- **Deliver the Illustrated Draft**: Write `<WorkDir>/<short_name>_paper_note.md` (as a User-Facing Markdown Artifact in Antigravity, or local Markdown + chat response in other agents), embedding any cropped figures via absolute paths inside `<WorkDir>/<short_name>_assets/`.
- **Evidence grounding**: Anchor claims to specific sections, equations, tables, or figures (`Sec. 3.4`, `Table 1`, `Fig. 4`). Never guess missing numbers on partial inputs.
- **Follow-up hooks**: End with **1–2 sharp follow-up questions** targeting the paper's most debatable assumption, and remind the user they can keep asking questions and say **"定稿 / 导出 wolai 笔记"** whenever ready to pack the final `.zip`.
- **Subsequent Follow-up Turns**: Answer all follow-up questions directly in chat. **Do NOT re-crop existing figures and do NOT generate any `.zip` file during follow-up turns.**

---

## Phase 2: Finalize & Export Single wolai `.zip`

**Trigger ONLY when the user explicitly asks to finalize/export** (e.g., "整理成笔记", "导出笔记", "生成wolai笔记", "定稿", "定稿打包").

### Step 2.1: Synthesize All Multi-Turn Insights into the Final Note
1. Update `<WorkDir>/<short_name>_paper_note.md` following [references/wolai-template.md](./references/wolai-template.md):
   - Fold deepened explanations, corrections, and insights uncovered during Phase 1 follow-up turns directly into Q1–Q6;
   - Populate the **深度讨论沉淀（Multi-Turn Q&A Synthesis）** section with concise takeaways from every key follow-up Q&A;
   - Confirm the H1 title follows `# <Exact Paper Title>（<Venue Year>）` (or `# <Exact Paper Title>（ ）` if venue is not in the paper; never search the web).
2. **Reuse Phase 1 Figures (or Skip if None Needed)**: Reuse any PNGs already cropped in `<WorkDir>/<short_name>_assets/`. Only crop additional figures if the user requested them during follow-up discussion. If no figures were needed in Phase 1, still locate `<orig_pdf_dir>` via `locate` (if not already known) so the `.zip` is saved next to the original PDF.

### Step 2.2: Pack One Single wolai `.zip` Next to the Original PDF
1. Run `pack` to rewrite absolute image paths (POSIX, Windows backslash, or `file://`) to `./assets/` and convert GitHub alerts to wolai-friendly blockquotes (handles 0-figure notes cleanly):
   ```bash
   python3 ~/.agents/skills/paper-six-questions/scripts/paper_note_helper.py pack \
     --md "<WorkDir>/<short_name>_paper_note.md" \
     --assets-dir "<WorkDir>/<short_name>_assets" \
     --out-zip "<WorkDir>/scratch/<short_name>_wolai.zip" \
     --note-filename "<short_name>_paper_note.md"
   ```
2. Save the `.zip` into the **original PDF's sibling directory** (`<orig_pdf_dir>/<short_name>_wolai.zip`). *(In sandboxed agents where `<orig_pdf_dir>` is outside the sandbox, copy with a single copy command unsandboxed.)*
3. **No duplicate ZIP clutter**: If the user requests further edits after finalizing, update the preview first and **overwrite the same `<short_name>_wolai.zip`**—never create `_v2`, `_v3` duplicates.
4. Reply concisely with clickable links to the finalized note and `<orig_pdf_dir>/<short_name>_wolai.zip`.
