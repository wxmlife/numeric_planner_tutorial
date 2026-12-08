# 第六章概率图解实施计划

> **For agentic workers:** 使用 subagent-driven-development，按独立文件边界并行实施，集中集成与复核。

**Goal:** 为第六章建立准确、独立可读的公式与答案图解，以及同时展示策划调控和玩家体验的六种互动练习。

**Architecture:** 复用现有 SVG 图解生成器和 iframe 实验室协议；章节内容、图解生成器、互动实验室分别实施，最后统一注入和刷新缓存。

**Tech Stack:** Python 标准库、SVG、原生 HTML/CSS/JavaScript、unittest、Playwright。

**Spec:** `docs/superpowers/specs/2026-12-08-chapter6-probability-visuals-design.md`

## 共同约束

- 保持 19 个展示公式顺序、七道习题及默认折叠答案。
- 命名格式为“公式 N · 名称 ：表达式”；关键说明不永久压住曲线。
- 理论验收与随机体验分离；游戏数据、收入关系和风险结论不得伪造。
- 所有资源同时生成到 `assets/formula-charts/chapter6/` 与 HTML 镜像目录。
- 当前已授权的仓库与 Pages 流程继续使用；不改其他章内容。

## 重点复核

- 保底第 N 抽成功，不是失败 N 次后的 N+1 抽。
- 指定 UP 两次五星封顶意味着最多一次偏离；收入 100万×8%×125元=1000万元。
- 截断的玩家样本保留“未获得”，不能当成最后一次成功。
- 重新调参清理旧模拟状态，改变种子不改变理论验收。
- 折叠答案内的图、无脚本内容和窄屏 iframe 不裁切。

## 任务

- [x] 修订 `chapter6.md` 与 `html/chapter6.html`：数学勘误、去重章节、完整保留习题。
- [x] 创建 `tools/generate_chapter6_formula_charts.py` 与测试：先验证已知数值及公式覆盖，再生成正文图和七张答案图。
- [x] 创建 `tools/generate_chapter6_probability_lab.py`、模板与单元/浏览器测试：实现六种精确模型、教学样本与题目验收。
- [x] 创建 `tests/test_chapter6_integration.py`，扩展图表浏览器场景；同步章节、图表、实验室与转换缓存。
- [x] 运行 Python 全套、对应浏览器检查、图形布局检查；独立审阅并修复。
- 发布步骤：提交到已有仓库，等待 Pages 发布成功，再抽查线上资源与交互；发布结果以本次工作流和交付回复为准。

## 验证记录

- Python 全套：193 项通过。
- 第六章 22 张图的布局、悬浮、键盘与触摸浏览器检查通过。
- 六实验室通过 Python/JavaScript 24 组参数对照，以及 320/375/1280px、无脚本和章节嵌入检查。
- 独立数值复核已确认随机流、PRD 重置、UP 保底边界与高频样本；正文与双份资源同步，重复注入不改变文件。
