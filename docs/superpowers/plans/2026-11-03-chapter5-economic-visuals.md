# 第五章经济图解与双视角实验室实施计划

## 1. 建立可验证的公式契约

- 新增 `tests/test_chapter5_formula_charts.py`，先验证模块缺失而失败。
- 固定 36 个展示公式的签名、18 张图的唯一映射、公式命名格式和已知风险披露。
- 为每个计算函数补手算值、分母/有效域、分段边界测试。

## 2. 生成 18 张独立可读 SVG

- 新增 `tools/generate_chapter5_formula_charts.py`，复用共享 `SvgCanvas` 和面板原语。
- 至少 8 张图提供 hover/focus/tap 关键点，静态文字不遮挡曲线。
- 同步生成到 `assets/` 与 `html/assets/`，将图插入 Markdown 与 HTML。

## 3. 以 TDD 构建双视角实验室

- 新增 `tests/test_chapter5_economy_lab.py`，覆盖五种模式、可行参数、边界、无脚本内容和文档注入幂等性。
- 新增 `tools/generate_chapter5_economy_lab.py` 与自包含模板。
- 五个模式都同时输出策划指标和玩家体验；两个护栏共同决定练习结果。

## 4. 浏览器验证

- 扩展/新增 Playwright 契约，检查 960、375、320px 下无重叠、无裁切、无横向溢出。
- 验证 SVG 悬浮、键盘、触摸；验证实验室滑块、复选框、按钮、`aria-live`、动态高度和五种 hash 模式。
- 截图人工检查至少一个正文图、一个答案图和五个实验模式。

## 5. 同步与回归

- 刷新 `chapter5.md`、`html/chapter5.html` 与 `cache/conversion_cache.json`。
- 运行第五章目标测试、全量 Python 测试、公式图浏览器测试、既有调参实验室浏览器测试、新实验室测试、`py_compile` 和 `git diff --check`。
- 由独立审阅者检查数值正确性、交互可访问性和图文是否能脱离正文阅读。
