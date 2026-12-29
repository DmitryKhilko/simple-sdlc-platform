"""Контроль договоренности о длине строк в исходных файлах платформы."""

from pathlib import Path
import unittest


class SourceStyleTests(unittest.TestCase):
    """Проверяет только исходный код и документацию платформы, не брифы продуктов."""

    def test_source_lines_do_not_exceed_120_characters(self):
        """Физические строки не превышают 120 символов, кроме Markdown-таблиц."""
        root = Path(__file__).resolve().parents[1]
        files = []
        for folder in ("src", "scripts", "tests", "methodology", "docs"):
            files.extend(
                path for path in (root / folder).rglob("*")
                if path.is_file() and path.suffix in {".py", ".md"}
            )
        files.extend(root / name for name in ("AGENTS.md", "README.md"))

        violations = []
        for path in files:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                # Markdown-таблицы нельзя разбивать переносами физических строк.
                if path.suffix == ".md" and line.lstrip().startswith("|"):
                    continue
                if len(line) > 120:
                    violations.append(f"{path.relative_to(root)}:{number}: {len(line)}")
        self.assertFalse(violations, "Строки длиннее 120 символов:\n" + "\n".join(violations))
