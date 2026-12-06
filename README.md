# paper-six-questions

![Agents](https://img.shields.io/badge/Agents-Antigravity%20%7C%20Claude%20Code%20%7C%20Codex%20%7C%20Cursor%20%7C%20Gemini%20CLI-4F46E5)
![Platform](https://img.shields.io/badge/OS-macOS%20%7C%20Linux%20%7C%20Windows-0EA5E9)
![Python](https://img.shields.io/badge/Python-3%20Stdlib%20Only-10B981)
![License](https://img.shields.io/badge/License-MIT-F59E0B)

> **面向学术论文的两阶段渐进式图文精读 & 笔记导出 Agent Skill**——先在对话里分步聊透论文，读懂后再一键定型导出为**通用便携 Markdown（Obsidian / Typora / VS Code 直接打开）**，或按需打包为**零图床 wolai `.zip`**。
>
> *A cross-platform, two-phase Agent Skill for progressive illustrated paper reading (6-question framework) with portable Markdown (+ relative assets) or wolai `.zip` export.*

[为什么用它](#为什么用它) | [工作流一览](#工作流一览) | [六问框架](#六问框架为什么更好读懂) | [使用模式速查](#使用模式与触发词速查) | [对话示例](#典型对话示例) | [快速安装](#快速安装)

---

## 为什么用它

读一篇好论文从来不是“一键总结”就能结束的事。对比常见痛点：

| 常见 AI 读论文痛点 | `paper-six-questions` 的做法 |
| :--- | :--- |
| 一上来吐 3000 字长文并定型笔记，信息过载反而没看懂 | **3 步渐进带读（Phase 1）**：先讲清「痛点 + 核心机制 + 单样本走查」，听懂再进实验与漏洞，绝不提前定型文件 |
| 追问了半天公式和图，最后整理笔记又缩回两行，或堆满对话流水账 | **深度保留 + 只留听懂版（Phase 2）**：主动追问展开的推导与细节全深度写进对应章节；同一概念多次解释后只保留最终听懂的那一版，直觉例子与公式融合 |
| 听 AI 讲完觉得懂了，合上论文却讲不出来 | **引导复述（可选）**：读完后由你来讲，AI 只递线索、补全，不考试，帮你把“听懂”变成“能讲出来” |
| 手动截图、折腾图床、换软件断图、每聊一轮导出一堆 `_v2` 副本 | **按需精准裁图 + 双格式无痛导出**：每阶段只裁 0–1 张核心图并配「指图导读」；定稿默认导出**通用 Markdown（`.md` + `./<short_name>_assets/`）**，也支持按需打包唯一 **wolai `.zip`**，零图床且原地覆盖不留冗余 |

---

## 工作流一览

![paper-six-questions 两阶段工作流](./docs/workflow.svg)

---

## 六问框架：为什么更好读懂？

| 维度 | 核心问题 | 阅读体验设计 |
| :--- | :--- | :--- |
| **Q1** | **真问题是什么？** | 附 3 行 **Baseline → Delta**（旧做法 / 卡在哪一步 / 本文只改了哪一刀），陌生术语首次出现即白话解释 |
| **Q2** | **核心直觉与方法？** | 大白话直觉 → **单样本端到端走查（显式区分训练 vs 推理）** → 关键符号表 → 展开模块与公式 |
| **Q3** | **证据到底证明了什么？** | 实验类给定量主表与消融核查；理论 / 综述 / 系统类自动切为定理假设与边界权衡 |
| **Q4** | **核心假设是否必要？** | 挖出 1–2 个决定成败的隐含前提，指出“什么条件下更简单的基线就够用” |
| **Q5** | **代价与失效边界？** | 明确区分「论文/实验直接暴露」与「基于结构的分析推断」，**宁缺毋滥，拒绝万能 AI 审稿套话** |
| **Q6** | **启发与下一步怎么改？** | 1–2 条可迁移思路 + 针对 Q5 最大短板的直接改法，文末附 1–2 个直击核心的开放追问 |

配套两项核心体验保障：
- **指图导读**：每张裁剪插图都附 2–3 条 **「怎么看这张图」**，直接把图里的模块、箭头、曲线映射到正文和公式，而不只是翻译英文图注。
- **智能笔记沉淀（Phase 2）**：你追问要求详讲的章节**完整保留深度**，不被二次压扁；同一难点解释多遍才懂时，**用最终听懂的版本覆盖旧版**，并把通俗例子融在严格公式之前，产出干净可读的长期笔记。

---

## 使用模式与触发词速查

### Phase 1：阅读与追问（全程在对话内进行，不提前生成导出文件）

| 模式 | 推荐说法 | 节奏与裁图策略 |
| :--- | :--- | :--- |
| **分步精读（默认）** | `帮我讲解这篇论文` / `带我读这篇论文` / `解读这篇论文` / `用六问读论文帮我拆解这篇 paper` | Stage A → B → C 三步互动推进，每步按需 0–1 张图 |
| **3 问速读** | `3问速读这篇论文，看值不值得精读` | 1 轮直出 Q1 + Q2 + Q6，默认 0 裁图，极速筛文献 |
| **定向提问** | `只讲图 2` / `Eq. 5 怎么推导` / `比 SOTA 改了啥` | 直达问题本身，不强行展开六问，不附带导出推销 |
| **挑刺 / 找 Idea** | `帮我挑刺这篇论文，找边界和可改的 Idea` | 2 句回顾后直奔 Q3–Q6，最多裁 1–2 张关键证据图 |
| **一次讲完 / 极速无图** | `一次讲完六问` / `极速读，先不裁图` | 1 轮在对话内输出完整六问精简版，仍等确认后再定型 |
| **引导复述（可选）** | `换我讲一遍` / `引导我复述` / `开启反问` | 读完后由你用自己的话讲论文，AI 只引导、补全，不出题不打分；讲通为止（通常 2–3 轮），最后帮你整理成一段口述版 |

### Phase 2：定型与导出（读透后手动触发）

| 动作 | 推荐说法 | 产出行为 |
| :--- | :--- | :--- |
| **先看笔记预览** | `把整理的笔记给我看一下` / `先整理成笔记预览` | 综合全部阶段与追问生成定型笔记并直接在对话展示，**暂不落盘导出** |
| **导出通用 Markdown（默认）** | `导出笔记` / `导出 markdown` / `导出 md` / `定稿` | 校验插图后输出 `<short_name>_paper_note.md` + `./<short_name>_assets/`（0 图时不建空目录；Obsidian / Typora / VS Code / Notion 通用，修改后原地覆盖） |
| **导出 wolai `.zip`（按需）** | `导出 wolai 笔记` / `生成 wolai 笔记` / `定稿打包` | 校验插图后打包**唯一一个** `<short_name>_wolai.zip`（相对 `./assets/`，零图床直导 wolai，修改后原地覆盖） |

---

## 典型对话示例

```text
你：[拖入 paper.pdf] 用六问读论文帮我拆解这篇 paper
AI：[Stage A] 给出纯英文标题 + 一句话总结 + Q1 (Baseline → Delta) + Q2 (直觉 / 架构图与指图导读 / 单样本走查)
    → 暂停询问：机制听懂了吗？需要展开公式，还是继续看实验和缺点？

你：详细讲一下方法里的模块 B 和公式 (5)-(6)
AI：深入拆解模块 B 的前向流程、维度变化与公式细节（若没听懂可继续追问“举个具体例子再讲一遍”）

你：懂了，继续
AI：[Stage B] Q3 定量主表与消融核查（按需补裁结果曲线图）+ Q4 隐含假设 + Q5 硬核失效边界

你：（Stage C 后）换我讲一遍
AI：换你来讲讲这篇论文吧，从问题或印象最深处说起都行 → 顺着你的话递线索、接上缺的一步 → 用你自己的话整理成 30–60 秒口述版

你：继续，然后把整理的笔记给我看一下
AI：[Stage C + 预览] 补完 Q6 启发与改法，将全部讨论（含完整方法推导与最终听懂版例子）整理成结构化笔记并在对话展示

你：没问题，导出笔记（或：导出 wolai 笔记）
AI：校验插图并默认导出 <short_name>_paper_note.md + ./<short_name>_assets/（若指定 wolai 则打包 <short_name>_wolai.zip；如能唯一定位本地原 PDF，自动存至其同级目录）
```

- **通用 Markdown 使用**：直接用 Obsidian、Typora、VS Code 等打开 `<short_name>_paper_note.md`，正文、表格、LaTeX 公式与相对路径插图即刻完整渲染（多篇论文放在同一目录时，各自独立使用 `./<short_name>_assets/`，互不覆盖）。
- **导入 wolai**：如选择导出 `.zip`，打开 wolai → 点击右上角或侧边栏 **导入 → Markdown** → 直接选择 `<short_name>_wolai.zip`，自动零图床上传所有插图。

---

## 快速安装

### 1. 克隆 Skill 到通用目录

推荐安装到 `~/.agents/skills/`（Antigravity、Codex 等原生自动发现）：

```bash
mkdir -p ~/.agents/skills
git clone https://github.com/Yuhang-Hong/paper-six-question-skills.git ~/.agents/skills/paper-six-questions
```

如使用 Claude Code 或 Cursor，建一条软链接共享即可：

```bash
# Claude Code
mkdir -p ~/.claude/skills && ln -s ~/.agents/skills/paper-six-questions ~/.claude/skills/paper-six-questions

# Cursor
mkdir -p ~/.cursor/skills && ln -s ~/.agents/skills/paper-six-questions ~/.cursor/skills/paper-six-questions
```

<details>
<summary>Windows (PowerShell) 安装命令</summary>

```powershell
New-Item -ItemType Directory -Force "$HOME\.agents\skills"
git clone https://github.com/Yuhang-Hong/paper-six-question-skills.git "$HOME\.agents\skills\paper-six-questions"
```

</details>

### 2. 安装 PDF 后端（二选一）

辅助脚本纯 Python 3 标准库编写，无需 `pip` 依赖；本机具备 **Poppler（推荐）** 或 **PyMuPDF** 之一即可支持自动裁图与首页文本反查：

| 平台 | 推荐安装（Poppler） | 备选回退（PyMuPDF） |
| :--- | :--- | :--- |
| **macOS** | `brew install poppler` | `pip install pymupdf` |
| **Ubuntu / Debian** | `sudo apt update && sudo apt install -y poppler-utils` | `pip install pymupdf` |
| **Windows** | `winget install oschwartz10612.Poppler` 或 `scoop install poppler` | `pip install pymupdf` |

### 3. 配置本地论文根目录（可选）

直接上传 PDF 附件时，Phase 1 会优先读取 Agent 本地上传缓存直接裁图（免扫本地文献库）；仅在未上传 PDF（如只提供 arXiv 号）或 Phase 2 导出笔记需要通过文件哈希反查原 PDF 同级目录时才会检索本地根目录。默认检索 `~/Papers`、`~/Zotero`、`~/Downloads`、`~/Documents`、`~/Desktop`，如有自定义文献目录可配置环境变量 `PAPER_ROOTS`（支持多路径）：

```bash
# macOS / Linux（写入 ~/.zshrc 或 ~/.bashrc）
export PAPER_ROOTS="$HOME/Research/Papers:$HOME/Downloads"
```

```powershell
# Windows (PowerShell)
[Environment]::SetEnvironmentVariable("PAPER_ROOTS", "D:\Papers;C:\Users\$env:USERNAME\Downloads", "User")
```

---

## 仓库结构

```text
paper-six-questions/
├── SKILL.md                      # Agent Skill 核心工作流指令
├── README.md                     # 项目说明文档
├── LICENSE                       # MIT License
├── .gitignore
├── docs/
│   └── workflow.svg              # 两阶段工作流矢量示意图
├── references/
│   └── wolai-template.md         # 通用 Markdown / wolai 论文笔记模板
└── scripts/
    └── paper_note_helper.py      # 跨平台辅助脚本（locate / inspect / crop / export / pack）
```

## License

[MIT](./LICENSE)
