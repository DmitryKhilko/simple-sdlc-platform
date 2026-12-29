"""Проверки адаптера Codex CLI, в том числе особенностей Windows."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from simple_sdlc_platform import codex_cli
from simple_sdlc_platform.config import CodexConfig
from simple_sdlc_platform.errors import AnalysisError


class CodexCliTests(unittest.TestCase):
    """Проверки вызова команды без сети и реальной генерации."""

    def test_windows_prefers_native_codex_exe(self):
        """На Windows нативный codex.exe имеет приоритет перед npm-оболочкой."""
        native = r"C:\Program Files\Codex\codex.exe"
        with patch.object(codex_cli.shutil, "which", return_value=native) as which:
            self.assertEqual(codex_cli.find_codex(windows=True), native)
        which.assert_called_once_with("codex.exe")

    def test_windows_falls_back_to_npm_cmd(self):
        """При отсутствии codex.exe используется обнаруженный codex.cmd."""
        shim = r"C:\Users\Analyst\AppData\Roaming\npm\codex.cmd"
        with patch.object(codex_cli.shutil, "which", side_effect=[None, shim]) as which:
            self.assertEqual(codex_cli.find_codex(windows=True), shim)
        self.assertEqual(
            [call.args[0] for call in which.call_args_list], ["codex.exe", "codex.cmd"]
        )

    def test_missing_codex(self):
        """Сообщение об отсутствующем Codex появляется до запуска процесса."""
        with patch.object(codex_cli.shutil, "which", return_value=None):
            with self.assertRaises(AnalysisError):
                codex_cli.find_codex(windows=True)

    def test_cli_arguments_and_output_file(self):
        """Передает выбранную модель, effort, stdin и путь результата."""
        config = CodexConfig("test-model", "high", 10)
        body = "### Результат\n\nОтвет."
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def fake_run(command, **kwargs):
                """Имитирует запись итогового ответа Codex во временный файл."""
                self.assertIn("exec", command)
                self.assertEqual(command[command.index("--sandbox") + 1], "read-only")
                self.assertEqual(command[command.index("--model") + 1], "test-model")
                self.assertIn("model_reasoning_effort=high", command)
                self.assertEqual(command[-1], "-")
                self.assertEqual(kwargs["input"], "Проверочный промпт")
                self.assertEqual(kwargs["cwd"], root)
                self.assertEqual(kwargs["timeout"], 10)
                output = Path(command[command.index("--output-last-message") + 1])
                output.write_text(body, encoding="utf-8")
                return subprocess.CompletedProcess(command, 0)

            with patch.object(codex_cli, "find_codex", return_value="codex"):
                with patch.object(codex_cli.subprocess, "run", side_effect=fake_run):
                    actual = codex_cli.invoke_codex("Проверочный промпт", root, config)
        self.assertEqual(actual, body)

    def test_defaults_inherit_cli_configuration(self):
        """Пустые настройки не добавляют переопределений модели и effort."""
        command = codex_cli.build_command("codex", Path("response.md"), CodexConfig())
        self.assertNotIn("--model", command)
        self.assertNotIn("-c", command)

    def test_timeout_reports_error(self):
        """Тайм-аут Codex приводит к контролируемой ошибке."""
        config = CodexConfig(timeout_seconds=1)
        with patch.object(codex_cli, "find_codex", return_value="codex"):
            with patch.object(
                codex_cli.subprocess, "run", side_effect=subprocess.TimeoutExpired("codex", 1)
            ):
                with self.assertRaises(AnalysisError):
                    codex_cli.invoke_codex("Промпт", Path.cwd(), config)
