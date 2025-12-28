# Codex Bid Generator

一个轻量级的标书智能分析与投标文件目录生成工具。提供以下能力：

- 自动解析标书文本，提取技术/商务需求与评分项。
- 根据需求自动规划目录结构，层级可控（1-5级）。
- 按政府招标、企业服务、智能化方案、标准产品等风格生成内容草稿。
- 输出可视化目录、评分矩阵，并生成架构图、流程图、界面原型的 Mermaid 代码。
- 支持附录与资质清单生成，可用于评审对照评分项。

## 快速开始

1. 准备一个包含标书原文的文本文件，例如 `tender.txt`。
2. 运行 CLI：

```bash
PYTHONPATH=src python -m bidgen.cli tender.txt --style government --max-depth 4 --output plan.md
```

- `--style`：`government` | `enterprise` | `smart` | `product`
- `--max-depth`：目录最大层级（1-5）。
- `--output`：输出 Markdown 文件，包含目录树、评分矩阵与示例内容。

## 输出示例

- 评分矩阵（Markdown 表格）。
- 目录树：嵌套无序列表。
- 架构/流程/界面图：Mermaid 代码块，可在文档或看板直接预览。
- 内容草稿：针对每条需求生成的响应策略与风险提示。

## 设计说明

核心模块：

- `bidgen.extractors.RequirementExtractor`：识别需求与评分项，支持中英文关键词。
- `bidgen.directory.DirectoryPlanner`：根据需求类别生成目录，并限制深度。
- `bidgen.content.ContentComposer`：按风格输出草稿、评分矩阵、Mermaid 图形。
- `bidgen.cli`：命令行入口，读取标书文本并生成整合报告。

工具不依赖外部模型，便于在本地或 CI 环境快速验证与扩展。
