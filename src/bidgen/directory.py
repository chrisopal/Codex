from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List

from .models import DirectoryNode, Requirement


@dataclass
class DirectoryPlanner:
    """Plan a bid response directory structure based on requirements."""

    max_depth: int = 3

    def plan(self, requirements: Iterable[Requirement]) -> DirectoryNode:
        root = DirectoryNode(title="投标文件")
        tech = DirectoryNode(title="技术方案")
        business = DirectoryNode(title="商务响应")
        implementation = DirectoryNode(title="实施与交付")
        visuals = DirectoryNode(title="架构与图示")

        for requirement in requirements:
            parent = self._select_parent(requirement, tech, business, implementation, visuals)
            node = DirectoryNode(title=requirement.description, content_hint=requirement.category)
            self._attach(node, parent)

        for node in (tech, business, implementation, visuals):
            if node.children:
                root.add(node)

        root.add(DirectoryNode(title="附录与资质"))
        return root

    def _select_parent(self, requirement: Requirement, tech: DirectoryNode, business: DirectoryNode, implementation: DirectoryNode, visuals: DirectoryNode) -> DirectoryNode:
        if requirement.category == "technical":
            return tech
        if requirement.category == "business":
            return business
        if requirement.category == "deliverable":
            return visuals
        return implementation

    def _attach(self, node: DirectoryNode, parent: DirectoryNode) -> None:
        if self.max_depth <= 1:
            parent.add(node)
            return

        if len(parent.children) < 4:
            parent.add(node)
        else:
            last_child = parent.children[-1]
            if self._depth(last_child) < self.max_depth - 1:
                last_child.add(node)
            else:
                parent.add(node)

    def _depth(self, node: DirectoryNode) -> int:
        if not node.children:
            return 1
        return 1 + max(self._depth(child) for child in node.children)

    def render_tree(self, node: DirectoryNode, level: int = 0) -> str:
        indent = "  " * level
        lines = [f"{indent}- {node.title}"]
        for child in node.children:
            lines.append(self.render_tree(child, level + 1))
        return "\n".join(lines)
