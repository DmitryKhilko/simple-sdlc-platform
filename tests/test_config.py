"""Проверки загрузки настроек модели и уровня рассуждения из TOML."""

from pathlib import Path
import tempfile
import unittest

from simple_sdlc_platform.config import load_codex_config
from simple_sdlc_platform.errors import AnalysisError


class ConfigTests(unittest.TestCase):
    """Проверки локальной конфигурации без запуска Codex."""

    def load_text(self, text):
        """Создает временный TOML и загружает его через рабочую функцию."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "codex.toml"
            path.write_text(text, encoding="utf-8")
            return load_codex_config(path)

    def test_load_selected_model_and_effort(self):
        """Значения модели, effort и тайм-аута читаются без подмены."""
        config = self.load_text(
            '[codex]\nmodel = "test-model"\nmodel_reasoning_effort = "high"\ntimeout_seconds = 300\n'
        )
        self.assertEqual(config.model, "test-model")
        self.assertEqual(config.reasoning_effort, "high")
        self.assertEqual(config.timeout_seconds, 300)

    def test_empty_settings_inherit_cli(self):
        """Пустые значения означают использование текущих настроек CLI."""
        config = self.load_text('[codex]\nmodel = ""\nmodel_reasoning_effort = ""\n')
        self.assertIsNone(config.model)
        self.assertIsNone(config.reasoning_effort)
        self.assertEqual(config.timeout_seconds, 900)

    def test_invalid_values_are_rejected(self):
        """Неверные типы и небезопасные строки выявляются до запуска процесса."""
        for setting in (
            "timeout_seconds = true",
            "timeout_seconds = 0",
            "model = 42",
            'model = "model & command"',
            'model_reasoning_effort = "high; command"',
        ):
            with self.subTest(setting=setting):
                with self.assertRaises(AnalysisError):
                    self.load_text("[codex]\n" + setting)
