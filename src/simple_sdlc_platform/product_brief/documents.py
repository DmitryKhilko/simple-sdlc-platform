"""Чтение Markdown и сохранение накопительного документа анализа."""

import os
from pathlib import Path
import re
import tempfile

from simple_sdlc_platform.config import PLATFORM_ROOT
from simple_sdlc_platform.errors import AnalysisError

RULES_PATH = PLATFORM_ROOT / "methodology/product-initiation/analyze-product-brief.md"
BRIEF_PATH = Path("docs/requirements/business-context/product-brief.md")
ANALYSIS_PATH = Path("artifacts/product-initiation/product-brief-analysis.md")

# Нумеруем только заголовки сессий, создаваемые самой платформой.
SESSION_HEADING = re.compile(r"^## Сессия ([1-9]\d*)[ \t]*\r?$", re.MULTILINE)
TOP_LEVEL_HEADING = re.compile(r"^#{1,2}[ \t]+", re.MULTILINE)


def read_optional(path: Path) -> bytes | None:
    """Читает файл побайтно либо возвращает None, если его еще нет."""
    return path.read_bytes() if path.exists() else None


def next_session_number(history: bytes | None) -> int:
    """Определяет следующий номер сессии, не изменяя имеющуюся историю."""
    if history is None:
        return 1
    numbers = [int(n) for n in SESSION_HEADING.findall(history.decode("utf-8"))]
    if not numbers or numbers != list(range(1, len(numbers) + 1)):
        raise AnalysisError(
            "Существующий анализ не содержит последовательных заголовков "
            "«## Сессия N». Документ не изменен; проверьте его вручную."
        )
    return numbers[-1] + 1


def validate_response(response: str) -> str:
    """Проверяет пригодность ответа к добавлению, не оценивая его смысл."""
    body = response.strip()
    if not body:
        raise AnalysisError("Codex вернул пустой результат.")
    if body.startswith("```") or TOP_LEVEL_HEADING.search(body):
        raise AnalysisError(
            "Codex вернул заголовок документа/сессии или обернул ответ в блок кода. "
            "Анализ не изменен: ожидается только содержимое новой сессии."
        )
    return body


def append_session_bytes(
    history: bytes | None, project_name: str, number: int, body: str,
    settings: str
) -> bytes:
    """Добавляет новую сессию, побайтно сохраняя историю."""
    prefix = (
        f"# Анализ продуктового брифа — {project_name}\n\n".encode("utf-8")
        if history is None
        else history
    )
    if prefix.endswith((b"\n\n", b"\r\n\r\n")):
        separator = b""
    elif prefix.endswith(b"\n"):
        separator = b"\n"
    else:
        separator = b"\n\n"
    return prefix + separator + f"## Сессия {number}\n\nЗапрошенные параметры: {settings}.\n\n{body}\n".encode("utf-8")


def write_atomic(path: Path, data: bytes) -> None:
    """Сохраняет документ атомарной заменой без усечения прежней версии."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # Временный файл создается в том же каталоге: замена происходит в пределах диска.
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp_path = Path(stream.name)
            stream.write(data)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


