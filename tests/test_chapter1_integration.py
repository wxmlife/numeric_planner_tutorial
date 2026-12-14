from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
MODES = ('damage', 'equipment', 'cooldown', 'weights', 'armor', 'prd', 'rotation', 'diagnosis')


class ChapterParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_answer = 0
        self.answer_count = 0
        self.open_answers = 0
        self.answer_charts = 0
        self.chart_count = 0
        self.links = []
        self.details_stack = []
        self.ids = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag == 'details':
            # Only playback logs and reference answers should be collapsible.
            answer = 'history' not in attrs.get('class', '').split()
            self.details_stack.append(answer)
            if answer:
                self.in_answer += 1
                self.answer_count += 1
                self.open_answers += 'open' in attrs
        if tag == 'figure' and 'formula-chart' in attrs.get('class', '').split():
            self.chart_count += 1
            self.answer_charts += bool(self.in_answer)
        for key in ('src', 'href'):
            if key in attrs:
                self.links.append(attrs[key])

    def handle_endtag(self, tag):
        if tag == 'details' and self.details_stack.pop():
            self.in_answer -= 1


class Chapter1IntegrationTests(unittest.TestCase):
    def test_all_answers_remain_collapsed_without_exercise_charts(self):
        document = (ROOT / 'html/chapter1.html').read_text()
        parser = ChapterParser()
        parser.feed(document)
        self.assertEqual(8, parser.answer_count)
        self.assertEqual(0, parser.open_answers)
        self.assertEqual(0, parser.in_answer)
        self.assertEqual(0, parser.answer_charts)
        self.assertEqual(21, parser.chart_count)
        self.assertEqual(8, document.count('<summary>参考答案</summary>'))
        self.assertFalse(parser.details_stack)
        self.assertEqual(len(parser.ids), len(set(parser.ids)))

    def test_exercises_work_in_the_chapter_without_a_second_document(self):
        document = (ROOT / 'html/chapter1.html').read_text()
        self.assertNotIn('combat-tuning-lab.html', document)
        self.assertNotIn('单独打开实验室', document)
        for name in ('chapter1-combat', 'chapter1-exploration'):
            for attr, suffix in (('src', 'js'), ('href', 'css')):
                asset = f'{attr}="assets/{name}.{suffix}'
                self.assertEqual(1, document.count(asset), asset)
                self.assertEqual(1, len(re.findall(re.escape(asset) + r'\?v=\d+"', document)), asset)
        self.assertEqual(1, document.count('<article>'))
        for n in range(1, 18):
            self.assertIn(f'href="chapter{n}.html" class="tree-link"', document)
        for number, mode in enumerate(MODES, 1):
            start = document.index(f'id="exercise-{number}"')
            answer = document.index('<summary>参考答案</summary>', start)
            section = document[start:answer]
            self.assertIn(f'题目{number}：', section)
            lab = section.split(f'<!-- combat-lab:{mode} -->', 1)[1].split(f'<!-- /combat-lab:{mode} -->', 1)[0]
            self.assertIn(f'class="combat-tuning-lab" data-mode="{mode}"', lab)
            self.assertIn(f'id="{mode}-chart"', lab)
            comparison_id = 'armor-reduction-chart' if mode == 'armor' else f'{mode}-comparison'
            self.assertIn(f'id="{comparison_id}"', lab)
            self.assertIn(f'data-step="{mode}"', section)
            self.assertIn(f'data-play="{mode}"', section)
            self.assertNotIn('<iframe', section)
            self.assertEqual(section.count('<!-- combat-lab:'), 1)

    def test_each_exercise_has_its_own_lab_after_the_complete_question(self):
        for filename in ('chapter1.md', 'html/chapter1.html'):
            document = (ROOT / filename).read_text()
            for number, mode in enumerate(MODES, 1):
                marker = f'<!-- combat-lab:{mode} -->'
                self.assertEqual(1, document.count(marker), (filename, mode))
                question = document.index(f'题目{number}：')
                hint = document.index('提示：', question)
                end = document.index(f'<!-- /combat-lab:{mode} -->', question)
                self.assertLess(question, document.index(marker))
                self.assertLess(document.index(marker), end)
                self.assertLess(end, hint)
                if filename.endswith('.md'):
                    self.assertIn(f'chapter1.html#exercise-{number}', document[question:end])
                    self.assertNotIn('.svg', document[question:end])
                answer = document.index('<summary>参考答案</summary>', hint)
                self.assertNotRegex(document[answer:document.index('</details>', answer)],
                                    r'<(?:figure|svg|iframe|img)\b|答案图解|\.svg\b', (filename, mode))

    def test_formula_order_assets_links_and_conversion_cache_match(self):
        markdown = (ROOT / 'chapter1.md').read_text()
        document = (ROOT / 'html/chapter1.html').read_text()
        from tools.formula_chart_core import article_inner_bounds
        start, end = article_inner_bounds(document)
        formulas = re.findall(r'\$\$(.*?)\$\$', markdown, re.S)
        html_formulas = re.findall(r'\$\$(.*?)\$\$', html_lib.unescape(document[start:end]), re.S)
        self.assertEqual(35, len(formulas))
        self.assertEqual([f.strip() for f in formulas], [f.strip() for f in html_formulas])
        sources = list((ROOT / 'assets/formula-charts/chapter1').glob('*.svg'))
        self.assertEqual(29, len(sources))
        for source in sources:
            self.assertEqual(source.read_bytes(), (ROOT / 'html' / source.relative_to(ROOT)).read_bytes())
        cache = json.loads((ROOT / 'cache/conversion_cache.json').read_text())['chapter1.md']
        self.assertEqual(hashlib.md5(markdown.encode()).hexdigest(), cache['hash'])
        self.assertEqual(document[start:end].strip(), cache['content'])
        parser = ChapterParser()
        parser.feed(document)
        for link in parser.links:
            parsed = urlsplit(link)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            target = ROOT / 'html' / unquote(parsed.path)
            self.assertTrue(target.is_file() or (target / 'index.html').is_file(), link)


if __name__ == '__main__':
    unittest.main()
