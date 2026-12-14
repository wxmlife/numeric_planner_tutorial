# 游戏数值策划完全教程

覆盖战斗、成长、装备、技能、经济、商业化及数值工具链的 17 章中文教程，包含练习题、折叠答案、公式图解与参数调控实验。

- [在线阅读](https://wxmlife.github.io/numeric_planner_tutorial/)
- [教程目录](index.md)
- [第一章：战斗数值系统](https://wxmlife.github.io/numeric_planner_tutorial/chapter1.html)
- [第一章互动练习](https://wxmlife.github.io/numeric_planner_tutorial/chapter1.html#_3) · [第 5 题护甲对决](https://wxmlife.github.io/numeric_planner_tutorial/chapter1.html#exercise-5)
- [进入第二章的 8 道互动练习](https://wxmlife.github.io/numeric_planner_tutorial/chapter2.html#29) · [第 1 题 · 调出 30 天满级曲线](https://wxmlife.github.io/numeric_planner_tutorial/chapter2.html#exercise-1)
- [第五章：游戏经济系统](https://wxmlife.github.io/numeric_planner_tutorial/chapter5.html)
- [第六章：抽卡与掉落系统](https://wxmlife.github.io/numeric_planner_tutorial/chapter6.html)

本项目基于 [zsc/numeric_planner_tutorial](https://github.com/zsc/numeric_planner_tutorial)，保留原项目历史，并加入第一至第六章的公式图解与交互学习内容。第六章包含独立抽取、PRD、软硬保底、指定 UP、掉落收益和收入假设六种调参练习，可同时观察理论结果与玩家体验。

第一章的 8 道习题都能在题目下方看图试算、调参和回放。以[第 1 题](https://wxmlife.github.io/numeric_planner_tutorial/chapter1.html#exercise-1)为例，先看伤害曲线，再选一档防御比较两种模型的柱高，换个模型试打，最后展开参考答案核对推导。

第二章 8 道练习各有两张联动图。读者可以逐日升级、领取突破材料、调整路线和转生收益，也能比较普通玩家与付费玩家的进度。维护者更改第二章成长模型后，在项目根目录执行 `python3 tools/generate_chapter2_growth_labs.py`，用本机 Node.js 同步初始图形、章节和缓存。

## 本地阅读

直接打开 [全书目录](html/index.html) 或 [第一章](html/chapter1.html)，就能在各题下方调参和回放。也可以在项目根目录运行

```bash
python3 -m http.server 8000 --directory html
```

然后打开 <http://localhost:8000/>。公式渲染使用 jsDelivr 上的 MathJax，需要网络连接；图表与调参实验使用项目内的资源。

## 项目结构

- `index.md`、`chapter*.md`：教程源稿。
- `html/`：可直接发布的网站，入口为 `html/index.html`。
- `assets/formula-charts/`：供 Markdown 引用的图表。
- `tools/`：图表与实验室生成工具。
- `tests/`：数值、资源同步及浏览器交互检查。

## 发布与更新

GitHub Pages 由 [发布工作流](.github/workflows/pages.yml) 部署。每次推送到 `main`，先运行 Python 检查，再发布 `html/`；也可在 GitHub 的 Actions 页面手动运行。

在仓库的 **Settings → Pages → Build and deployment** 中选择 **GitHub Actions**。只修改 Markdown 不会自动转换网页，更新教程时需要同时更新相应 HTML；修改图表生成器后需要重新生成资源并提交。

本地运行检查：

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
```

浏览器检查还需要安装 Playwright 与 Chromium，之后可运行 `tests/` 下的 `*_browser.cjs` 脚本。
