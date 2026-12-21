"""Checks that every generated application carries the author's intellectual property notice."""
from datetime import date
from pathlib import Path
import tempfile
import unittest

from megalodonte_cli import cli as MODULE

NOTICE_TITLE = "Aviso de Propriedade Intelectual e Restrições de Uso"
AUTHOR = "**Autor e desenvolvedor:** Eliezer Assunção de Paulo"
GITHUB = "[eliezer-dev-software-enginner](https://github.com/eliezer-dev-software-enginner)"


class IntellectualPropertyTests(unittest.TestCase):
    def test_notice_keeps_the_author_text_and_uses_the_creation_year(self):
        notice = MODULE.intellectual_property_notice(2031)
        self.assertTrue(notice.startswith(f"# {NOTICE_TITLE}\n"))
        self.assertIn("Realizar engenharia reversa, descompilação ou desmontagem do software;", notice)
        self.assertIn("## Autoria e Créditos", notice)
        self.assertIn(AUTHOR, notice)
        self.assertIn(GITHUB, notice)
        self.assertIn("© 2031 Eliezer Assunção de Paulo. Todos os direitos reservados.", notice)
        self.assertNotIn("© 2026", notice)

    def test_every_platform_gets_the_file_and_the_readme_section(self):
        year = date.today().year
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for platform in ("desktop", "android", "roku"):
                with self.subTest(platform=platform):
                    app = MODULE.create(f"ip-{platform}", f"IP {platform}", root, platform=platform)
                    notice = (app / "PROPRIEDADE_INTELECTUAL.md").read_text(encoding="utf-8")
                    readme = (app / "README.md").read_text(encoding="utf-8")
                    self.assertEqual(notice, MODULE.intellectual_property_notice(year).rstrip() + "\n")
                    # In the README the notice is a section: every heading one level lower.
                    self.assertEqual(readme.count(f"\n## {NOTICE_TITLE}\n"), 1)
                    self.assertIn("\n### Autoria e Créditos\n", readme)
                    self.assertNotIn(f"\n# {NOTICE_TITLE}", readme)
                    self.assertTrue(readme.rstrip().endswith(
                        f"© {year} Eliezer Assunção de Paulo. Todos os direitos reservados."))
                    self.assertIn(AUTHOR, readme)
                    # Applications are proprietary: no MIT license next to the notice.
                    self.assertFalse((app / "LICENSE").exists())
                    self.assertNotIn("MIT", readme)


if __name__ == "__main__":
    unittest.main()
