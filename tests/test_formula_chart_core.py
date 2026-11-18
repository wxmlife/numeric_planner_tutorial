from __future__ import annotations

import tempfile
import unittest
from pathlib import Path


class FormulaChartCoreCompatibilityTests(unittest.TestCase):
    def test_shared_core_reproduces_chapter1_assets_byte_for_byte(self) -> None:
        from tools import formula_chart_core as core
        from tools import generate_formula_charts as chapter1

        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            legacy_dir = root / "legacy"
            core_dir = root / "core"

            chapter1.generate_all(legacy_dir)
            core.generate_all(chapter1.CHAPTER_CONFIG, core_dir)

            legacy_files = sorted(path.name for path in legacy_dir.iterdir())
            core_files = sorted(path.name for path in core_dir.iterdir())
            self.assertEqual(legacy_files, core_files)
            for name in legacy_files:
                self.assertEqual(
                    (legacy_dir / name).read_bytes(),
                    (core_dir / name).read_bytes(),
                    name,
                )

    def test_chapter1_keeps_its_public_core_types(self) -> None:
        from tools import formula_chart_core as core
        from tools import generate_formula_charts as chapter1

        self.assertIs(chapter1.FormulaGuide, core.FormulaGuide)
        self.assertIs(chapter1.ChartSpec, core.ChartSpec)
        self.assertIs(chapter1.SvgCanvas, core.SvgCanvas)


if __name__ == "__main__":
    unittest.main()
