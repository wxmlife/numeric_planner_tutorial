"""Regressions for the exercises embedded in the full book."""
import hashlib
import json
import re
import subprocess
import unittest

from tools import generate_chapter2_growth_labs as growth
from tools.formula_chart_core import article_inner_bounds

ROOT = growth.ROOT


class Chapter2GrowthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (ROOT / 'html/chapter2.html').read_text()
        cls.md = (ROOT / 'chapter2.md').read_text()

    def test_chapter_navigation_and_bookmarks(self):
        index = (ROOT / 'html/index.html').read_text()
        self.assertIn('href="chapter2.html#exercise-1"', index)
        ids = re.findall(r'\sid="([^"]+)"', self.page)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn('29', ids)
        for n in range(1, 9):
            old = '2_1' if n == 2 else str(n)
            self.assertIn(f'<h4 id="exercise-{n}"><span id="{old}"></span>题目{n}：', self.page)
            self.assertIn(f'href="chapter2.html#exercise-{n}"', self.page)

    def test_lab_before_hint_and_closed_answer(self):
        for source, is_html in ((self.md, False), (self.page, True)):
            with self.subTest(html=is_html):
                self.assertEqual(source.count('<!-- growth-lab:'), 8)
                cursor = source.index('2.9 练习题')
                for n in range(1, 9):
                    start = source.index(f'题目{n}：', cursor)
                    lab = source.index(f'<!-- growth-lab:{n} -->', start)
                    end = source.index('<!-- /growth-lab -->', lab)
                    hint = source.index('<p><strong>提示</strong>' if is_html else '**提示**', end)
                    details = source.index('<details>', hint)
                    answer = source.index('<summary>参考答案</summary>', details)
                    cursor = source.index('</details>', answer)
                    self.assertNotIn('<summary>', source[start:details])
                    if not is_html:
                        self.assertIn(f'{growth.PAGE}#exercise-{n}', source[lab:end])
                        continue
                    activity = source[lab:end]
                    self.assertEqual(activity.count('class="g-panel g-chart"'), 2)
                    self.assertIn(f'data-growth="{n}"', activity)
                    for element in ('g-controls', 'g-quiz', 'g-player', 'g-verdict'):
                        self.assertIn(element, activity)
                    self.assertNotIn('<iframe', activity)
                    self.assertNotIn('growth-example', source[start:details])
                    self.assertIn(f'data-example="{n}"', source[answer:cursor])
                    self.assertNotIn('<figure', source[answer:cursor])

    def test_static_labs_and_cache_are_current(self):
        cards = growth.snapshots()
        for source, is_html in ((self.md, False), (self.page, True)):
            generated = growth.insert_labs(source, cards, html=is_html)
            self.assertTrue(generated == source, 'Run python3 tools/generate_chapter2_growth_labs.py')
        cache = json.loads((ROOT / 'cache/conversion_cache.json').read_text())
        entry = cache['chapter2.md']
        a, b = article_inner_bounds(self.page)
        self.assertEqual(entry['hash'], hashlib.md5(self.md.encode()).hexdigest())
        self.assertTrue(entry['content'] == self.page[a:b].strip())
        self.assertIn('chapter2.html#exercise-1', cache['index.md']['content'])

    def test_exercise_math_and_player_replays(self):
        for suite in ('pace', 'basics', 'advanced'):
            with self.subTest(suite=suite):
                subprocess.run(['node', f'tests/test_chapter2_{suite}.cjs'], cwd=ROOT, check=True)
