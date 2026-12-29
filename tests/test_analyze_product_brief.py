"""Проверки выполнения сессий анализа без обращения к модели."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from simple_sdlc_platform.config import CodexConfig
from simple_sdlc_platform.errors import AnalysisError
from simple_sdlc_platform.product_brief import analysis
from simple_sdlc_platform.product_brief.documents import ANALYSIS_PATH, BRIEF_PATH

BODY = "### Понимание продукта\n\nКалькулятор.\n\n### Заключение о достаточности\n\nНужны уточнения."


class AnalyzeBriefTests(unittest.TestCase):
    """Временный репозиторий позволяет проверить границы ответственности скрипта."""

    def setUp(self):
        """Создает изолированный бриф, правила и настройки для каждого теста."""
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name) / "Калькулятор 1"
        self.root.mkdir()
        (self.root / ".git").mkdir()
        self.brief = self.root / BRIEF_PATH
        self.brief.parent.mkdir(parents=True)
        self.brief.write_text("# Калькулятор\n\nНужно выполнять вычисления.\n", encoding="utf-8")
        self.initial = self.brief.read_bytes()
        self.rules = Path(self.directory.name) / "rules.md"
        self.rules.write_text("# Правила анализа\n", encoding="utf-8")
        self.output = self.root / ANALYSIS_PATH
        self.config = CodexConfig("test-model", "high", 10)

    def run_mock(self, response=BODY):
        """Подменяет результат Codex и возвращает сформированный контекст."""
        with patch.object(analysis, "invoke_codex", return_value=response) as model:
            number, path = analysis.run_analysis(self.root, self.rules, self.config)
        return number, path, model.call_args.args[0]

    def test_first_session(self):
        """Первая сессия создается, а бриф и параметры используются корректно."""
        number, path, prompt = self.run_mock()
        self.assertEqual(number, 1)
        self.assertEqual(path, self.output)
        text = path.read_text(encoding="utf-8")
        self.assertIn("## Сессия 1", text)
        self.assertIn("модель — test-model; уровень рассуждения — high", text)
        self.assertIn("Правила анализа", prompt)
        self.assertIn("Нужно выполнять вычисления.", prompt)
        self.assertIn("Это первая сессия", prompt)
        self.assertEqual(self.brief.read_bytes(), self.initial)

    def test_second_session_preserves_previous_bytes_and_passes_current_brief(self):
        """Сессия 2 учитывает новую редакцию и не меняет предыдущую запись."""
        self.run_mock()
        previous = self.output.read_bytes()
        self.brief.write_text("# Калькулятор\n\nИстория не требуется.\n", encoding="utf-8")
        updated = self.brief.read_bytes()
        number, _, prompt = self.run_mock(
            "### Результаты рассмотрения предыдущей сессии\n\nИстория не требуется."
        )
        self.assertEqual(number, 2)
        self.assertTrue(self.output.read_bytes().startswith(previous))
        self.assertIn("## Сессия 2", self.output.read_text(encoding="utf-8"))
        self.assertIn("## Сессия 1", prompt)
        self.assertIn("История не требуется.", prompt)
        self.assertEqual(self.brief.read_bytes(), updated)

    def test_failure_does_not_change_history(self):
        """Ошибка модели не уничтожает накопленный документ."""
        self.run_mock()
        previous = self.output.read_bytes()
        with patch.object(analysis, "invoke_codex", side_effect=AnalysisError("Ошибка")):
            with self.assertRaises(AnalysisError):
                analysis.run_analysis(self.root, self.rules, self.config)
        self.assertEqual(self.output.read_bytes(), previous)
        self.assertEqual(self.brief.read_bytes(), self.initial)

    def test_empty_or_wrapped_response_does_not_create_report(self):
        """Пустой ответ или лишний заголовок не загрязняет историю."""
        for answer in ("   ", "```markdown\n### Ответ\n```", "## Сессия 1\nОтвет"):
            with self.subTest(answer=answer):
                with self.assertRaises(AnalysisError):
                    self.run_mock(answer)
                self.assertFalse(self.output.exists())

    def test_missing_brief_does_not_call_model(self):
        """Отсутствие брифа обнаруживается до обращения к модели."""
        self.brief.unlink()
        with patch.object(analysis, "invoke_codex") as model:
            with self.assertRaises(AnalysisError):
                analysis.run_analysis(self.root, self.rules, self.config)
        model.assert_not_called()

    def test_changed_brief_during_analysis_does_not_save(self):
        """Если бриф изменен во время анализа, устаревший результат не сохраняется."""
        def changed(*_):
            """Имитирует уточнение брифа во время работы ИИ."""
            self.brief.write_text("# Изменено человеком", encoding="utf-8")
            return BODY

        with patch.object(analysis, "invoke_codex", side_effect=changed):
            with self.assertRaises(AnalysisError):
                analysis.run_analysis(self.root, self.rules, self.config)
        self.assertFalse(self.output.exists())

    def test_existing_unknown_history_not_overwritten(self):
        """Посторонний документ не принимается за историю сессий."""
        self.output.parent.mkdir(parents=True)
        self.output.write_text("# Ранее созданный документ\n", encoding="utf-8")
        previous = self.output.read_bytes()
        with patch.object(analysis, "invoke_codex") as model:
            with self.assertRaises(AnalysisError):
                analysis.run_analysis(self.root, self.rules, self.config)
        model.assert_not_called()
        self.assertEqual(self.output.read_bytes(), previous)

    def test_crlf_history_retains_original_bytes(self):
        """История с переводами строк CRLF сохраняется без преобразований."""
        self.output.parent.mkdir(parents=True)
        previous = "# Анализ\r\n\r\n## Сессия 1\r\n\r\nСтарый текст.\r\n".encode("utf-8")
        self.output.write_bytes(previous)
        number, _, prompt = self.run_mock()
        self.assertEqual(number, 2)
        self.assertTrue(self.output.read_bytes().startswith(previous))
        self.assertIn("## Сессия 1", prompt)
