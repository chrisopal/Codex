from __future__ import annotations

import argparse
from pathlib import Path

from .content import ContentComposer
from .directory import DirectoryPlanner
from .extractors import RequirementExtractor


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Analyze tender docs and draft bid response plan")
    parser.add_argument("input", type=Path, help="Path to raw tender text (txt/markdown)")
    parser.add_argument("--style", choices=["government", "enterprise", "smart", "product"], default="government")
    parser.add_argument("--max-depth", type=int, default=3, help="Maximum directory depth (1-5)")
    parser.add_argument("--output", type=Path, default=Path("output.md"), help="Where to write the plan")
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_argument_parser()
    args = parser.parse_args(argv)

    text = args.input.read_text(encoding="utf-8")
    extractor = RequirementExtractor()
    analysis = extractor.parse(text)

    planner = DirectoryPlanner(max_depth=max(min(args.max_depth, 5), 1))
    directory = planner.plan(analysis.requirements)

    composer = ContentComposer(style=args.style)
    output = composer.summarize(analysis, directory)

    args.output.write_text(output, encoding="utf-8")
    print(f"分析完成：{analysis.tender_title}")
    print(f"目录结构 (深度<= {planner.max_depth}):")
    print(composer._render_directory(directory))
    print(f"结果已写入 {args.output}")


if __name__ == "__main__":
    main()
