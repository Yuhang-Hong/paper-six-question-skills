# paper-six-questions

> 面向学术论文的 **两阶段图文批判性精读 & wolai 笔记导出 Agent Skill**（支持 macOS / Linux / Windows，兼容 Antigravity、Claude Code、Codex、Cursor、Gemini CLI 等主流 Coding Agents）。
>
> *A cross-platform, two-phase Agent Skill for illustrated critical paper reading (6-question framework) and one-click wolai Markdown `.zip` note export.*

---

## 为什么做这个 Skill？

读论文往往不是“一键总结”就能结束的过程：
1. **看懂需要图文结合**，但全量裁图又太臃肿，只应裁剪真正帮助理解原理或关键证据的图；
2. **理解需要多轮追问**，如果每聊一轮都重新导出压缩包，目录里会堆满重复文件；
3. **沉淀笔记不想折腾图床**，wolai（我来）原生支持导入包含相对路径图片的 `.zip`，可以零图床自动上传插图。

`paper-six-questions` 将这套科研精读工作流标准化为 **两阶段闭环**：

- **Phase 1（首次图文精读 + 多轮追问）**：按 6 个核心问题拆解论文，**只裁剪真正有助于理解的关键图（0 到 N 张）**，呈现图文并茂的阅读草稿；后续任意多轮追问均在对话内直接深入，**绝不反复生成 `.zip`**。
- **Phase 2（理解后定稿打包）**：仅在你明确说出「整理成笔记 / 定稿 / 导出 wolai 笔记」时触发，将多轮对话中所有深入讨论沉淀合并回正文与“深度讨论沉淀”区，复用已裁图片，在**原论文 PDF 同级目录**生成唯一一个 wolai 可直接导入的 `.zip`。

---

## 核心特性

- **六问批判性拆解 + 延伸追问**：
  - **Q1. 真问题是什么？（Problem & Motivation）**
  - **Q2. 核心直觉与方法是什么？（Core Idea & Method）**
  - **Q3. 实验到底证明了什么？（Evidence & Results）**
  - **Q4. 核心假设与设计是否必要？（Assumptions & Necessity）**
  - **Q5. 代价与失效边界在哪里？（Limitations & Trade-offs）**（严格区分「论文直接暴露」与「方法结构推断」）
  - **Q6. 启发与下一步怎么改？（Takeaway & Next Steps）**
  - **延伸追问（Follow-up Hooks）**：每次精读末尾自动抛出 1–2 个直击核心假设的追问，引导深度讨论。
- **三种阅读模式**：支持 `3问速读`（筛文献）、`6问精读`（默认）与 `挑刺 / 找 Idea` 模式。
- **按需裁图（0 到 N 张）**：只裁有助于理解核心机制或关键结论的图，拒绝机械全裁；纯文字/表格更清晰时可 0 图输出。
- **跨平台四级本地 PDF 自动反查**：直接把 PDF 拖进对话附件无需手贴路径，脚本按 **arXiv ID 文件名 → 标题关键词文件名 → 系统索引（macOS Spotlight / Windows Everything CLI）→ 跨平台首页正文扫描** 四级递进定位本地原文件。
- **标题与 Venue 克制原则**：严格按 `# <论文原标题>（<Venue Year>）` 命名；仅从论文本身提取发表出处，**绝不私自联网猜测**，无出处时留空 `（ ）` 供手动填写。
- **零外部 Python 依赖 & 双后端回退**：纯 Python 3 标准库实现，优先调用 Poppler（`pdftoppm` / `pdftotext`），未安装时自动回退至 `pymupdf`（`fitz`）。

---

## 安装指南

### 1. 安装 Skill 到通用目录

推荐直接克隆到跨智能体通用的 `~/.agents/skills/` 目录（Antigravity、Codex 等原生自动发现）：

```bash
mkdir -p ~/.agents/skills
git clone https://github.com/Yuhang-Hong/paper-six-question-skills.git ~/.agents/skills/paper-six-questions
```

如果你的智能体使用独立 skills 目录，创建软链接即可同步共享：

```bash
# Claude Code
mkdir -p ~/.claude/skills
ln -s ~/.agents/skills/paper-six-questions ~/.claude/skills/paper-six-questions

# Cursor
mkdir -p ~/.cursor/skills
ln -s ~/.agents/skills/paper-six-questions ~/.cursor/skills/paper-six-questions
```

> **Windows (PowerShell)**：
> ```powershell
> New-Item -ItemType Directory -Force "$HOME\.agents\skills"
> git clone https://github.com/Yuhang-Hong/paper-six-question-skills.git "$HOME\.agents\skills\paper-six-questions"
> ```

### 2. 安装 PDF 处理后端（二选一）

脚本本身无需安装任何 Python 第三方库，只需本机具备 **Poppler**（推荐）或 **PyMuPDF** 之一即可支持自动裁图与首页文本反查：

- **macOS**：
  ```bash
  brew install poppler
  # 或 pip install pymupdf
  ```
- **Ubuntu / Debian Linux**：
  ```bash
  sudo apt update && sudo apt install -y poppler-utils
  # 或 pip install pymupdf
  ```
- **Windows**：
  ```powershell
  winget install oschwartz10612.Poppler
  # 或 scoop install poppler
  # 或 pip install pymupdf
  ```

### 3. 配置本地论文根目录（可选，推荐）

默认自动搜索 `~/Papers`、`~/Zotero`、`~/Downloads`、`~/Documents`、`~/Desktop`。如果你的论文放在其他目录，建议设置环境变量 `PAPER_ROOTS`（支持多个路径）：

- **macOS / Linux（写入 `~/.zshrc` 或 `~/.bashrc`）**：
  ```bash
  export PAPER_ROOTS="$HOME/Research/Papers:$HOME/Downloads"
  ```
- **Windows (PowerShell)**：
  ```powershell
  [Environment]::SetEnvironmentVariable("PAPER_ROOTS", "D:\Papers;C:\Users\$env:USERNAME\Downloads", "User")
  ```

---

## 使用方式

### Phase 1：图文精读与多轮追问
直接把论文 PDF 拖进对话框（或贴出本地路径），输入以下任意触发词：
- 「用六问读论文帮我拆解这篇 paper」
- 「3问速读这篇论文，看看值不值得精读」
- 「帮我挑刺这篇论文，找找它的边界和可以改的 Idea」

随后针对你不理解的公式、实验设计或假设自由追问（此阶段不会生成 `.zip`）。

### Phase 2：定稿导出 wolai 笔记
当你完全理解这篇论文后，在对话中回复：
- 「整理成笔记」 / 「定稿打包」 / 「导出 wolai 笔记」

Agent 会自动整合全部多轮问答，在原 PDF 同级目录生成 `<short_name>_wolai.zip`。

### 导入到 wolai
打开 wolai → 点击页面右上角或侧边栏 **导入 → Markdown** → 直接选择生成的 `<short_name>_wolai.zip`，正文、表格、LaTeX 公式与所有裁剪插图将自动完整导入。

---

## 仓库结构

```text
paper-six-questions/
├── SKILL.md                      # Agent Skill 核心工作流指令
├── README.md                     # 项目说明文档
├── LICENSE                       # MIT License
├── .gitignore
├── references/
│   └── wolai-template.md         # wolai 友好型 Markdown 笔记模板
└── scripts/
    └── paper_note_helper.py      # 跨平台辅助脚本（locate / inspect / crop / pack）
```

---

## License

[MIT](./LICENSE)
