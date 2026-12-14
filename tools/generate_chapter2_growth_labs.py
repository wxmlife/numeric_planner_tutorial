#!/usr/bin/env python3
"""生成第二章的八个章内实验室，同步离线 HTML、Markdown 和转换缓存。"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

try:
    from tools.formula_chart_core import article_inner_bounds
    from tools.generate_chapter2_formula_charts import remove_answer_figures
except ModuleNotFoundError:
    from formula_chart_core import article_inner_bounds
    from generate_chapter2_formula_charts import remove_answer_figures

ROOT = Path(__file__).resolve().parents[1]
PAGE = 'https://wxmlife.github.io/numeric_planner_tutorial/chapter2.html'
SCRIPTS = ('pace', 'basics', 'advanced', 'growth')


def snapshots() -> dict:
    """服务端与浏览器共用数值逻辑，静态页面离线也有初始图形。"""
    modules = [f"require('./chapter2-{part}.js')" for part in SCRIPTS]
    js = ';'.join(modules[:-1]) + f';process.stdout.write(JSON.stringify({modules[-1]}))'
    cards = json.loads(subprocess.check_output(['node', '-e', js], cwd=ROOT / 'html/assets'))
    if list(cards) != list('12345678'):
        raise ValueError('expected eight Chapter 2 exercises')
    return cards


def insert_labs(source: str, cards: dict, *, html: bool) -> str:
    doc = remove_answer_figures(source)
    doc = re.sub(r'<!-- growth-lab:\d+ -->.*?<!-- /growth-lab -->\n*', '', doc, flags=re.S)
    doc = re.sub(r'<!-- growth-links -->.*?<!-- /growth-links -->\n*', '', doc, flags=re.S)
    if html:
        doc = doc.replace('    <base href="./">\n', '')
        doc = re.sub(r'    <!-- growth-assets -->.*?    <!-- /growth-assets -->\n', '', doc, flags=re.S)
        head = '    <!-- growth-assets -->\n    <link rel="stylesheet" href="assets/chapter2-growth.css?v=1">\n'
        head += ''.join(f'    <script src="assets/chapter2-{key}.js?v=1" defer></script>\n' for key in SCRIPTS)
        doc = doc.replace('</head>', head + '    <!-- /growth-assets -->\n</head>', 1)
        doc = re.sub(r'<button class="growth-example" [^>]*>.*?</button>\n?', '', doc)
        nav = ('<nav class="growth-nav" aria-label="第二章导航"><a href="index.html">全书目录</a>'
               '<span>第 2 章</span><a href="chapter2.html#29">本章 8 道互动练习 ↓</a></nav>')
        if 'class="growth-nav"' not in doc:
            doc = doc.replace('</h1>', '</h1>\n' + nav, 1)
        links = ''.join(f'<a href="chapter2.html#exercise-{n}">{n} {m["name"]}</a>' for n,m in cards.items())
        links = f'<nav class="growth-links" aria-label="选择练习题">{links}</nav>'
    else:
        links = ' · '.join(f'[{n} {m["name"]}]({PAGE}#exercise-{n})' for n,m in cards.items())
    heading = doc.index('2.9 练习题')
    first = doc.index('<h3' if html else '### 基础题', heading)
    doc = doc[:first].rstrip() + '\n\n<!-- growth-links -->\n' + links + '\n<!-- /growth-links -->\n\n' + doc[first:]
    for n,card in cards.items():
        question = doc.index(f'题目{n}：', heading)
        if html:
            # 保留原有书签，新地址固定按练习编号定位。
            start = doc.rindex('<h4 ', heading, question)
            if not doc.startswith(f'<h4 id="exercise-{n}"',start):
                old = re.search(r'<h4 id="([^"]+)">',doc[start:question]).group(1)
                doc = doc[:start] + f'<h4 id="exercise-{n}"><span id="{old}"></span>' + doc[question:]
            question = doc.index(f'题目{n}：', heading)
        hint = doc.index('<p><strong>提示</strong>' if html else '**提示**', question)
        answer = doc.index('<summary>参考答案</summary>',hint)
        end = doc.index('</details>',answer)
        if n != '8' and end > doc.index(f'题目{int(n)+1}：', question):
            raise ValueError(f'invalid exercise boundaries {n}')
        if html:
            example = f'<button class="growth-example" disabled data-example="{n}">在第 {n} 题试用示例参数</button>'
            doc = doc[:end].rstrip() + '\n' + example + '\n' + doc[end:]
        content = card['html'] if html else f'[在第二章调参、试算和回放 · {card["name"]}]({PAGE}#exercise-{n})'
        doc = (doc[:hint].rstrip() + f'\n\n<!-- growth-lab:{n} -->\n' + content +
               '\n<!-- /growth-lab -->\n\n' + doc[hint:])
    return doc


def main():
    cards = snapshots()
    md = ROOT / 'chapter2.md'
    html = ROOT / 'html/chapter2.html'
    cache = ROOT / 'cache/conversion_cache.json'
    markdown = insert_labs(md.read_text(), cards, html=False)
    page = insert_labs(html.read_text(), cards, html=True)
    a,b = article_inner_bounds(page)
    data = json.loads(cache.read_text())
    data['chapter2.md'] = {'hash':hashlib.md5(markdown.encode()).hexdigest(), 'content':page[a:b].strip()}
    md.write_text(markdown)
    html.write_text(page)
    cache.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')
    print('已生成第二章八道练习和十六张联动图。')


if __name__ == '__main__':
    main()
