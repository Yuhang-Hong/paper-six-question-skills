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

- **Phase 1（图文精读 + 多轮追问与按需补图）**：把 6 个问题作为灵活提纲，输出深度随你的提问自适应（可直接定向追问某张图、3 问速读、6 问精读或挑刺找 Idea）；**只裁剪真正有助于理解的关键图（0 到 N 张）**，后续追问若涉及未裁的新图可**当场补裁讲解**，全过程**绝不反复生成 `.zip`**。
- **Phase 2（理解后定稿打包）**：仅在你明确说出「整理成笔记 / 定稿 / 导出 wolai 笔记」时触发，将多轮对话中所有深入讨论与按需补裁的图合入笔记，严格校验所有图片引用后，生成唯一一个 wolai 可直接导入的 `.zip`（已知本地原 PDF 时自动存其同级目录，纯附件则直接在工作目录交付）。

---

## 核心特性

- **真正易懂的六问精读框架（读懂优先 + 批判宁缺毋滥）**：
  - **Q1. 真问题是什么？（Problem & Motivation）**：附 **3 行「旧做法 vs 本文改动（Baseline → Delta）」** 锚点，首次出现陌生基线/术语即刻白话解释，跨方向读者也能接住。
  - **Q2. 核心直觉与方法是什么？（Core Idea & Method）**：先给不堆黑话的大白话直觉，再用 **1 条具体样本的端到端走查（Toy Walkthrough，含训练 vs 推理差异）+ 关键符号/维度速查表** 把机制彻底讲透，再展开模块与公式。
  - **Q3. 核心证据到底证明了什么？（Evidence & Support）**：实验类看定量表与消融核查，理论/综述/系统类自动切为定理假设与边界权衡。
  - **Q4–Q6（假设必要性 / 失效边界 / 启发与改法）**：严格区分「论文直接暴露」与「方法结构推断」，聚焦 1–2 个真正打在七寸上的具体洞见，**拒绝凑万能审稿套话**；末尾附 1–2 个直击核心假设的**延伸追问**。
- **四种阅读深度 + 极速无图模式**：支持 `定向提问`（快速直达，如只讲图 2 的横轴，不强行输出整套六问笔记）、`3问速读`（默认 0 裁图 1 轮直出）、`6问精读`（默认，首轮控制在 800–1200 字 3 分钟扫读）与 `挑刺 / 找 Idea` 模式；说「极速读 / 先不裁图」可跳过裁图直接一轮出稿。
- **首轮限图（0–2 张）+ 轻量预览与并发裁图 + 指图导读**：首轮仅裁最核心的 0–2 张图（其余留给追问按需补裁）；`inspect` 支持 **120 DPI 轻量预览 + 200 DPI 裁图坐标解耦**，多页预览、多图裁剪与首页扫描均内置多线程并发（兼容 0°/90°/180°/270° 旋转页）；每张图配 **2–3 条「怎么看这张图」**，直接把图中模块/箭头/曲线映射到正文和公式，而非只翻译英文图注。
- **跨平台本地 PDF 反查（可选，带版本与多副本严格核对）**：直接把 PDF 拖进对话附件无需手贴路径，脚本按 **arXiv 文件名 → 首页核对后的标题关键词（支持单词标题如 `AlexNet`）→ 系统索引（macOS Spotlight / Windows Everything CLI）→ 跨平台首页正文扫描** 递进定位；严格区分版本号（`v2` 绝不误命中 `v20` 或 `v1`，无版本号 `2301.00002.pdf` 正常命中），多目录重名副本返回 `MULTI_MATCH` 交由用户确认，纯附件未命中时优雅降级不卡住导出。
- **安全严格的打包校验与隐私清理**：仅允许打包笔记/素材目录内的图片文件（拦截越界路径），自动跳过代码块中的示例语法，支持空格、括号（`figure(2).png`）、英文单引号（`author's.png`）与引用式图片（`![图][fig]`）；导出时自动清理引用式图片的本机路径定义防泄漏，缺图时立即报错并列出缺失文件，绝不静默产出残缺 ZIP。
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
