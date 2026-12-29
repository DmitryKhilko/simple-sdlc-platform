"""Адаптер неинтерактивного запуска Codex CLI.

Модуль ничего не знает о продуктовом брифе и пригоден для других шагов
жизненного цикла: получает промпт и возвращает итоговый ответ модели.
"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from simple_sdlc_platform.config import CodexConfig
from simple_sdlc_platform.errors import AnalysisError


def find_codex(windows: bool = os.name == "nt") -> str:
    """Находит исполняемый файл Codex; на Windows учитывает оболочки npm."""
    candidates = ("codex.exe", "codex.cmd", "codex.bat") if windows else ("codex",)
    for name in candidates:
        executable = shutil.which(name)
        if executable:
            return executable
    raise AnalysisError("Codex CLI не найден в PATH. Проверьте codex --version.")


def build_command(executable: str, response_path: Path, config: CodexConfig) -> list[str]:
    """Формирует команду с учетом заданной модели и уровня рассуждения."""
    command = [executable, "--ask-for-approval", "never", "exec", "--sandbox", "read-only"]
    if config.model:
        command.extend(["--model", config.model])
    if config.reasoning_effort:
        command.extend(["-c", f"model_reasoning_effort={config.reasoning_effort}"])

    # Промпт подается через stdin, а не в аргументах командной строки.
    # Итоговый ответ читаем из отдельного временного файла.
    command.extend(["--output-last-message", str(response_path), "-"])
    return command


def invoke_codex(prompt: str, project_root: Path, config: CodexConfig) -> str:
    """Возвращает итоговый ответ Codex, используя имеющуюся авторизацию CLI."""
    executable = find_codex()
    with tempfile.TemporaryDirectory(prefix="simple-sdlc-") as directory:
        response_path = Path(directory) / "response.md"
        command = build_command(executable, response_path, config)
        try:
            # Codex не предоставляются права записи в рабочий репозиторий.
            # Параметры команды и содержимое промпта не смешиваются.
            result = subprocess.run(
                command,
                cwd=project_root,
                input=prompt,
                text=True,
                encoding="utf-8",
                stdout=subprocess.DEVNULL,
                timeout=config.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise AnalysisError(
                f"Codex не завершил анализ за {config.timeout_seconds} с."
            ) from exc

        if result.returncode != 0:
            raise AnalysisError(
                f"Codex завершился с кодом {result.returncode}. Анализ не изменен."
            )
        if not response_path.is_file():
            raise AnalysisError("Codex не вернул итоговый Markdown.")
        return response_path.read_text(encoding="utf-8")
