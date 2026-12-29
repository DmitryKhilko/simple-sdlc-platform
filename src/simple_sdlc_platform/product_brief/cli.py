"""Командная строка анализа продуктового брифа."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

from simple_sdlc_platform.config import load_codex_config
from simple_sdlc_platform.errors import AnalysisError
from simple_sdlc_platform.product_brief.analysis import run_analysis


def main() -> int:
    """Читает настройки, запускает анализ и сообщает результат аналитикам."""
    parser = argparse.ArgumentParser(description="Одна сессия анализа продуктового брифа.")
    parser.add_argument(
        "--timeout",
        type=int,
        help="Разовое переопределение тайм-аута из configs/codex.toml (секунды).",
    )
    args = parser.parse_args()
    if args.timeout is not None and args.timeout <= 0:
        parser.error("--timeout должен быть положительным.")

    try:
        config = load_codex_config()
        if args.timeout is not None:
            config = replace(config, timeout_seconds=args.timeout)
        number, path = run_analysis(Path.cwd(), config=config)
    except (AnalysisError, OSError, UnicodeError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1
    print(f"Сессия {number} сохранена: {path}")
    return 0
