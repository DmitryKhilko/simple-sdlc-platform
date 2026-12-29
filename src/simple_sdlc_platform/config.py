"""Чтение параметров запуска Codex из конфигурации платформы."""

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib

from simple_sdlc_platform.errors import AnalysisError

# При разработке пакет устанавливается в редактируемом режиме из репозитория.
PLATFORM_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PLATFORM_ROOT / "configs/codex.toml"


@dataclass(frozen=True)
class CodexConfig:
    """Параметры, запрашиваемые при запуске одной сессии Codex."""

    model: str | None = None
    reasoning_effort: str | None = None
    timeout_seconds: int = 900

    def describe(self) -> str:
        """Возвращает краткое описание запрошенных, а не фактических параметров."""
        model = self.model or "по настройкам Codex CLI"
        effort = self.reasoning_effort or "по настройкам Codex CLI"
        return f"модель — {model}; уровень рассуждения — {effort}"


def optional_setting(value: object, name: str, pattern: str) -> str | None:
    """Проверяет безопасную форму значения CLI; пустая строка означает наследование."""
    if not isinstance(value, str):
        raise AnalysisError(f"Параметр {name} должен быть строкой.")
    if not value.strip():
        return None
    if re.fullmatch(pattern, value) is None:
        raise AnalysisError(f"Недопустимое значение параметра {name}: {value!r}.")
    return value


def load_codex_config(path: Path = CONFIG_PATH) -> CodexConfig:
    """Читает настройки из TOML и проверяет корректность технических параметров."""
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError, UnicodeError) as exc:
        raise AnalysisError(f"Не удалось прочитать настройки {path}: {exc}") from exc

    values = data.get("codex")
    if not isinstance(values, dict):
        raise AnalysisError(f"В файле {path} отсутствует таблица [codex].")

    model = optional_setting(
        values.get("model", ""), "model", r"[A-Za-z0-9][A-Za-z0-9_.:/-]*"
    )
    # Не привязываем настройки к постоянному перечню моделей и уровней:
    # поддерживаемую комбинацию проверяет сам Codex CLI.
    effort = optional_setting(
        values.get("model_reasoning_effort", ""),
        "model_reasoning_effort",
        r"[a-z][a-z0-9_-]*",
    )
    timeout = values.get("timeout_seconds", 900)
    if type(timeout) is not int or timeout <= 0:
        raise AnalysisError("timeout_seconds должен быть положительным целым числом.")

    return CodexConfig(model, effort, timeout)
