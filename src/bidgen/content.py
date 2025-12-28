from __future__ import annotations

import textwrap
from typing import Iterable, List

from .models import AnalysisResult, DirectoryNode, Requirement, ScoringItem, TemplateStyle


STYLE_PRESETS = {
    "government": TemplateStyle(
        name="政府招标",
        tone="正式、合规、突出风险管控",
        paragraph_lead="本方案严格遵循国家及行业标准，",
        bullet_style="（1）",
        closing="我们将以严谨态度确保项目顺利达成。",
    ),
    "enterprise": TemplateStyle(
        name="企业服务",
        tone="务实、ROI导向、强调快速交付",
        paragraph_lead="为提升投资回报，",
        bullet_style="-",
        closing="期待与贵司共同推进业务增长。",
    ),
    "smart": TemplateStyle(
        name="智能化解决方案",
        tone="前瞻、数据驱动、强调智能算法",
        paragraph_lead="方案以数据智能为核心，",
        bullet_style="➤",
        closing="将以持续算法迭代保障成效。",
    ),
    "product": TemplateStyle(
        name="标准产品",
        tone="标准化、可复制、强调稳定性",
        paragraph_lead="基于成熟产品体系，",
        bullet_style="*",
        closing="提供稳定可扩展的交付能力。",
    ),
}


class ContentComposer:
    """Compose draft responses, diagrams, and visual placeholders."""

    def __init__(self, style: str = "government"):
        self.style = STYLE_PRESETS.get(style, STYLE_PRESETS["government"])

    def compose_section(self, requirement: Requirement) -> str:
        lead = self.style.paragraph_lead
        tone = self.style.tone
        return textwrap.dedent(
            f"""
            {lead}{requirement.description}
            - 风格：{tone}
            - 响应策略：分解需求、设计交付物、制定验收指标。
            - 风险与缓解：识别潜在阻碍，设计备选方案与责任人。
            """
        ).strip()

    def compose_directory_content(self, node: DirectoryNode, level: int = 0) -> List[str]:
        lines: List[str] = []
        if node.content_hint:
            lines.append(self.compose_section(Requirement(node.content_hint, node.title)))
        for child in node.children:
            lines.extend(self.compose_directory_content(child, level + 1))
        return lines

    def scoring_matrix(self, scoring: Iterable[ScoringItem]) -> str:
        rows = ["| 指标 | 分值 | 响应策略 |", "| --- | --- | --- |"]
        for item in scoring:
            rows.append(f"| {item.name} | {item.score:.1f} | 针对《{item.notes}》提供可量化方案 |")
        if len(rows) == 2:
            rows.append("| 暂无 | 0 | 标书未明确评分项 |")
        return "\n".join(rows)

    def architecture_diagram(self, requirements: Iterable[Requirement]) -> str:
        nodes = ["flowchart TB", "  A[业务需求] --> B[方案架构]"]
        for idx, req in enumerate(requirements, start=1):
            nodes.append(f"  B --> C{idx}[{req.category}:{req.description[:16]}]")
        nodes.append("  B --> D[实施与交付]")
        return "\n".join(nodes)

    def flow_diagram(self) -> str:
        return textwrap.dedent(
            """
            flowchart LR
              Kickoff --> Design --> Develop --> Test --> Delivery --> Review
              Test -->|并行| Security
            """
        ).strip()

    def ui_wireframe(self) -> str:
        return textwrap.dedent(
            """
            graph TD
              Login[登录页] --> Dashboard[总览]
              Dashboard --> ReqInput[上传标书]
              Dashboard --> PlanView[目录与评分矩阵]
              Dashboard --> DiagramView[架构与流程图]
            """
        ).strip()

    def appendix(self) -> str:
        return textwrap.dedent(
            f"""
            {self.style.closing}
            - 交付物清单：技术方案书、商务报价、项目计划、测试与培训材料。
            - 资质材料：企业资质、同类项目案例、核心团队履历。
            """
        ).strip()

    def summarize(self, analysis: AnalysisResult, directory: DirectoryNode) -> str:
        sections = [
            f"## 项目名称\n{analysis.tender_title}",
            "## 技术与商务需求",
            *[f"- [{req.category}] {req.description}（优先级{req.priority}）" for req in analysis.requirements],
            "## 评分矩阵",
            self.scoring_matrix(analysis.scoring_items),
            "## 目录结构",
            self._render_directory(directory),
            "## 内容草稿",
            *self.compose_directory_content(directory),
            "## 架构图 (Mermaid)",
            f"```mermaid\n{self.architecture_diagram(analysis.requirements)}\n```",
            "## 流程图 (Mermaid)",
            f"```mermaid\n{self.flow_diagram()}\n```",
            "## 系统界面原型 (Mermaid)",
            f"```mermaid\n{self.ui_wireframe()}\n```",
            "## 附录",
            self.appendix(),
        ]
        return "\n\n".join(sections)

    def _render_directory(self, node: DirectoryNode, level: int = 0) -> str:
        indent = "  " * level
        lines = [f"{indent}- {node.title}"]
        for child in node.children:
            lines.append(self._render_directory(child, level + 1))
        return "\n".join(lines)
