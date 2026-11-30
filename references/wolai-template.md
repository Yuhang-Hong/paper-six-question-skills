# wolai 论文阅读笔记模板（paper-six-questions）

Use this template in **Phase 1** to generate the illustrated reading draft (embedding only figures that genuinely aid comprehension, **NO `.zip` export yet**), and update it in **Phase 2 (Finalize & Export)** by merging all multi-turn Q&A insights before packing the single wolai `.zip`.

## Title & Venue Format

```markdown
# <Exact Paper Title>（<Venue Year>）
```

- Venue rule (**no web search**):
  1. If a formal conference/journal venue and year are visible in the paper (first page, header, or footer), fill them in directly (e.g., `（CVPR 2026）`).
  2. If the paper does not indicate a venue (e.g., arXiv preprint without venue info), **do NOT search the web** — leave it blank as `# <Exact Paper Title>（ ）` (and leave the venue field blank in the metadata card) for the user to fill in manually.

## Markdown Structure (wolai-friendly)

- Use standard GFM tables, standard LaTeX (`$...$` inline, `$$...$$` display), and standard `>` blockquotes (avoid GitHub-only `[!WARNING]` syntax in the exported wolai `.md`; convert it to `> **⚠️ ...**`).
- **Selective Figure Rule**: Embed a figure ONLY when it genuinely clarifies the problem, architecture/dataflow, or critical evidence/failure mode. Do NOT crop all figures from the paper; omit images cleanly in any section (or the entire note) where prose or a table explains the point better.
- In the **preview**, use absolute paths inside `<WorkDir>/<short_name>_assets/` (`![caption](/abs/path/to/assets/fig1.png)`).
- In the **wolai `.zip`**, the helper script rewrites image paths to relative `./assets/figX.png` so wolai uploads them automatically on ZIP import.

```markdown
# <Exact Paper Title>（<Venue Year>）

> **一句话总结**：<One-sentence plain-language synthesis of problem + core mechanism>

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
- ...
<!-- Optional: embed Fig. 1 only if it helps understand the problem -->
![Fig. 1 <中文图注>](./assets/fig1.png)
*图 1（原论文 Fig. 1）：<简明解读>*

## Q2. 核心直觉与方法是什么？（Core Idea & Method）
> **核心直觉**：<一句话大白话>

<!-- Optional: embed Fig. 2 only if it helps understand the architecture -->
![Fig. 2 <中文图注>](./assets/fig2.png)
*图 2（原论文 Fig. 2）：<简明解读>*

1. ...
2. ...

## Q3. 核心证据到底证明了什么？（Evidence & Support）
*(实验类论文用定量表 + 消融核查；理论 / 综述 / 系统类论文改用核心定理假设、边界条件或架构权衡)*
| 评估维度 | 代表设定 | 原基线 | 本文方法 | 关键结论 |
| :--- | :--- | :---: | :---: | :--- |
| ... | ... | ... | ... | ... |

> **⚠️ 证据与严谨性核查**：<Ablation verification, proof assumptions, or any reporting gaps/inconsistencies>

## Q4. 核心假设与设计是否必要？（Assumptions & Necessity）
- （整合多轮对话中对“是否必要 / 边界条件”的深入讨论）

## Q5. 代价与失效边界在哪里？（Limitations & Trade-offs）
### 1. 论文 / 实验直接暴露的不足
- ...
### 2. 基于方法结构的分析推断
- ...

## Q6. 启发与下一步怎么改？（Takeaway & Next Steps）
- **可迁移思想**：...
- **针对 Q5 的改进方向**：...

---

## 深度讨论沉淀（Multi-Turn Q&A Synthesis）
*(Include this section in Phase 2 whenever the user had follow-up questions during Phase 1; merge concise takeaways of each key Q&A so nothing discussed is lost!)*

- **Q：<用户追问 1>**
  - **结论**：...

---

## 延伸追问（Follow-up Hooks）
> 1. ...
> 2. ...
```
