from __future__ import annotations

import re
from collections import defaultdict
from typing import Iterable, List

from .models import AnalysisResult, Requirement, ScoringItem


class RequirementExtractor:
    """Lightweight extractor that detects sections, requirements, and scoring rules."""

    SECTION_PATTERNS = {
        "technical": re.compile(r"(技术要求|technical requirement|solution)", re.I),
        "business": re.compile(r"(商务|商业|business|服务)", re.I),
        "scoring": re.compile(r"(评分|打分|score|评标)", re.I),
        "deliverable": re.compile(r"(图|diagram|流程|计划|交付|进度)", re.I),
    }

    SCORE_PATTERN = re.compile(r"(?P<name>[\w\u4e00-\u9fa5]{2,20}).{0,10}?(?P<score>\d{1,3})(?:分|point)")

    def parse(self, raw_text: str, title: str | None = None) -> AnalysisResult:
        normalized = self._normalize(raw_text)
        lines = [line.strip() for line in normalized.splitlines() if line.strip()]
        buckets = defaultdict(list)

        for line in lines:
            matched = False
            for name, pattern in self.SECTION_PATTERNS.items():
                if pattern.search(line):
                    buckets[name].append(line)
                    matched = True
                    break
            if not matched:
                buckets["general"].append(line)

        requirements = self._build_requirements(buckets)
        scoring_items = self._build_scoring_items(buckets.get("scoring", []))
        tender_title = title or self._guess_title(lines)

        return AnalysisResult(requirements=requirements, scoring_items=scoring_items, tender_title=tender_title)

    def _normalize(self, text: str) -> str:
        text = text.replace("\u3000", " ")
        text = re.sub(r"\s+", " ", text)
        text = text.replace("。", "。\n")
        text = text.replace("；", "；\n")
        return text

    def _build_requirements(self, buckets: dict[str, List[str]]) -> List[Requirement]:
        requirements: List[Requirement] = []
        for category, lines in buckets.items():
            if category == "scoring":
                continue
            for line in lines:
                priority = self._score_priority(line)
                requirements.append(
                    Requirement(
                        category=category,
                        description=line,
                        priority=priority,
                        source=category,
                    )
                )
        return sorted(requirements, key=lambda req: req.priority)

    def _build_scoring_items(self, lines: Iterable[str]) -> List[ScoringItem]:
        items: List[ScoringItem] = []
        for line in lines:
            for match in self.SCORE_PATTERN.finditer(line):
                score = float(match.group("score"))
                items.append(
                    ScoringItem(
                        name=match.group("name"),
                        score=score,
                        notes=line,
                        source="scoring",
                    )
                )
        return items

    def _score_priority(self, text: str) -> int:
        if any(keyword in text for keyword in ["必须", "须", "必需", "应" ]):
            return 1
        if any(keyword in text for keyword in ["推荐", "建议", "可" ]):
            return 2
        return 3

    def _guess_title(self, lines: List[str]) -> str:
        for line in lines[:5]:
            if len(line) <= 50:
                return line
        return "未命名招标项目"
