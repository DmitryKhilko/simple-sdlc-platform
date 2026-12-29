"""Управление одной сессией анализа продуктового брифа."""

from pathlib import Path

from simple_sdlc_platform.codex_cli import invoke_codex
from simple_sdlc_platform.config import CodexConfig, load_codex_config
from simple_sdlc_platform.errors import AnalysisError
from simple_sdlc_platform.product_brief.documents import (
    ANALYSIS_PATH,
    BRIEF_PATH,
    RULES_PATH,
    append_session_bytes,
    next_session_number,
    read_optional,
    validate_response,
    write_atomic,
)
from simple_sdlc_platform.product_brief.prompt import build_prompt


def run_analysis(
    project_root: Path,
    rules_path: Path = RULES_PATH,
    config: CodexConfig | None = None,
) -> tuple[int, Path]:
    """Выполняет анализ и добавляет одну сессию, не изменяя бриф."""
    if config is None:
        config = load_codex_config()

    project_root = project_root.resolve()
    if not (project_root / ".git").exists():
        raise AnalysisError("Запустите команду из корня Git-репозитория продукта.")

    # 1. Получение актуальных исходных документов.
    brief_path = project_root / BRIEF_PATH
    analysis_path = project_root / ANALYSIS_PATH

    if not analysis_path.resolve().is_relative_to(project_root):
        raise AnalysisError("Путь анализа находится за пределами репозитория продукта.")
    if not brief_path.is_file():
        raise AnalysisError(f"Продуктовый бриф не найден: {brief_path}")
    if not rules_path.is_file():
        raise AnalysisError(f"Правила анализа не найдены: {rules_path}")

    brief_bytes = brief_path.read_bytes()
    rules = rules_path.read_text(encoding="utf-8")
    brief = brief_bytes.decode("utf-8")
    if not brief.strip() or not rules.strip():
        raise AnalysisError("Бриф или документ правил пуст.")

    history_bytes = read_optional(analysis_path)
    number = next_session_number(history_bytes)
    history = None if history_bytes is None else history_bytes.decode("utf-8")

    # 2. Формирование контекста и вызов ИИ-аналитика.
    prompt = build_prompt(rules, brief, history, number)
    print(f"Начат анализ: {project_root.name}, сессия {number}.", flush=True)
    print(f"Запрошены: {config.describe()}.", flush=True)
    body = validate_response(invoke_codex(prompt, project_root, config))

    # 3. Проверка неизменности документов и сохранение новой сессии.
    # Если человек отредактировал бриф во время анализа, устаревший результат
    # не должен попасть в историю. Смысловую оценку выполняет только ИИ.
    if brief_path.read_bytes() != brief_bytes:
        raise AnalysisError("Бриф изменился во время анализа. Запустите анализ повторно.")
    if read_optional(analysis_path) != history_bytes:
        raise AnalysisError("История анализа изменилась. Запустите анализ повторно.")

    contents = append_session_bytes(
        history_bytes, project_root.name, number, body, config.describe()
    )
    write_atomic(analysis_path, contents)
    return number, analysis_path
