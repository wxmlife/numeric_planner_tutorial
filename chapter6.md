# 第6章：抽卡与掉落系统

## 章节大纲

### 6.1 引言与学习目标

- 概率系统在游戏中的核心地位
- 玩家心理与概率感知
- 本章学习目标

### 6.2 伪随机与真随机的选择

- 6.2.1 真随机的特性与问题
- 6.2.2 伪随机分布（PRD）原理
- 6.2.3 各种伪随机算法对比
- 6.2.4 实际应用场景选择

### 6.3 保底机制设计

- 6.3.1 硬保底系统
- 6.3.2 软保底与概率递增
- 6.3.3 大小保底双轨制
- 6.3.4 保底继承机制

### 6.4 掉落表设计与稀有度控制

- 6.4.1 掉落池结构设计
- 6.4.2 权重系统与稀有度梯度
- 6.4.3 UP机制与限定池
- 6.4.4 掉落保护机制

### 6.5 期望值计算与玩家感知

- 6.5.1 数学期望vs心理期望
- 6.5.2 分布方差与玩家体验
- 6.5.3 可视化反馈设计
- 6.5.4 历史记录与统计展示

### 6.6 案例分析

- 6.6.1 原神祈愿系统深度解析
- 6.6.2 FGO召唤机制研究
- 6.6.3 明日方舟的双重保底
- 6.6.4 炉石传说的开包机制

### 6.7 本章小结

### 6.8 练习题

### 6.9 常见陷阱与错误

---

## 6.1 引言与学习目标

抽卡与掉落系统是现代游戏最核心的变现和留存机制之一。从最早的扭蛋机到如今的各类卡池系统，概率机制始终在刺激着玩家的收集欲望和消费冲动。然而，设计一个既能保证商业收益又能维持玩家体验的概率系统绝非易事——它需要深厚的数学功底、对玩家心理的精准把握，以及在公平性与盈利性之间的巧妙平衡。

本章将深入探讨抽卡与掉落系统的设计原理，从底层的随机数生成到顶层的保底机制，从冰冷的数学期望到玩家的情感体验。我们将剖析市面上成功游戏的概率系统，理解其背后的设计哲学，并学习如何避免常见的设计陷阱。

建议按“先预测 → 调参数达到题目目标 → 观察玩家样本 → 对照折叠答案”的顺序学习。策划视角检查总体分布、资源产出和规则上限；玩家视角体验实际等待、连续失败与保底触发。理论平均值不是对某一个玩家的承诺，单次模拟也不能代替总体概率。

### 学习目标

完成本章学习后，你将能够：

1. **理解并选择合适的随机算法**：掌握真随机与各类伪随机算法的特性，能根据具体场景选择最优方案
2. **设计完整的保底机制**：学会设计硬保底、软保底等多种保底系统，平衡玩家体验与收益
3. **构建科学的掉落表体系**：掌握权重池、UP机制等掉落表设计技巧，控制稀有度分布
4. **精确计算期望值与方差**：能准确计算各类概率系统的数学期望，预测玩家消费分布
5. **理解玩家心理与概率感知**：掌握玩家对概率的心理感知偏差，设计更好的反馈机制
6. **识别并避免设计陷阱**：了解概率欺骗、保底过高等常见问题，提前规避风险

---

## 6.2 伪随机与真随机的选择

在游戏的概率系统中，随机性的实现方式直接影响着玩家的游戏体验。虽然"随机"这个词看似简单，但在实际应用中，真随机和伪随机会带来截然不同的结果。理解它们的区别，并根据具体场景选择合适的方案，是设计优秀概率系统的基础。

### 6.2.1 真随机的特性与问题

本章沿用“真随机”的常见说法，实际讨论的是**固定概率、相互独立的抽取模型**。它既可由物理随机源实现，也可由合格的伪随机数生成器（PRNG）实现；PRNG 与下文会改变事件概率的 PRD 不是同一个概念。如果掉落率是10%，那么无论之前失败了多少次，下一次的成功率依然是10%。

**真随机的数学特性：**

对于概率为 $p$（$0<p\leq1$）的独立事件，获得第一次成功所需尝试次数 $X$ 服从几何分布，其中 $k$ 从1开始：

$$P(X = k) = (1-p)^{k-1} \cdot p$$

<!-- formula-chart:geometric-first-success -->
<figure class="formula-chart formula-chart--interactive" data-formulas="1">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/geometric-first-success.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-geometric-first-success" title="交互图表：每次2%，为什么有人很久不中；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-geometric-first-success"><span>公式图解</span>独立抽取，p=2%；左图看第一次，右图看累计。<a class="formula-chart__open" href="assets/formula-charts/chapter6/geometric-first-success.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

期望尝试次数：$E[X] = \frac{1}{p}$

方差：$Var(X) = \frac{1-p}{p^2}$

**真随机的问题：**

1. **存在长尾体验**：10%的概率对应平均10次成功，但100次都不中仍有约0.00266%的可能；平均值不是个人保证
2. **玩家感知偏差**：玩家往往认为"我已经失败50次了，下次肯定会中"，但真随机不会"补偿"
3. **个体体验有差异**：相同公示概率下，玩家等待时间仍可能差异很大；应展示分布与尾部风险

固定10%概率时，首次成功人数的理论分布从第1次起逐步减少，不是以10次为中心的钟形分布。1000名独立玩家中，平均约42人会在30次之后才首次成功；这是总体期望人数，不是每批都恰好42人。

### 6.2.2 伪随机分布（PRD）原理

伪随机分布（Pseudo-Random Distribution，PRD）通过记录连续失败次数来调整下一次的触发概率。本节使用“每次失败增加同一常数、成功后重置”的线性模型；它与底层随机数生成器如何产生随机数是两个层次的问题。

**PRD的核心思想：**

- 初始概率 $C$ 低于名义概率 $P$
- 每次失败后，实际概率增加 $C$
- 成功后，概率重置为 $C$

**PRD常数C的计算：**

对于目标长期触发率 $P$，令 $h_n$ 为已经失败 $n-1$ 次后、第 $n$ 次尝试的条件概率，$S_n$ 为前 $n$ 次全失败的概率：

$$h_n=\min(nC,1),\quad S_0=1,\quad S_n=\prod_{i=1}^{n}(1-h_i),\quad P=\frac{1}{\sum_{n=0}^{\infty}S_n}$$

<!-- formula-chart:prd-hazard-reset -->
<figure class="formula-chart formula-chart--interactive" data-formulas="2">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/prd-hazard-reset.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-prd-hazard-reset" title="交互图表：PRD把坏运气变成逐渐提高的机会；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-prd-hazard-reset"><span>公式图解</span>C=0.0322；长期触发率约15%，第32次强制成功。<a class="formula-chart__open" href="assets/formula-charts/chapter6/prd-hazard-reset.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

因为每次成功都会重置，长期触发率是“每轮成功一次 ÷ 每轮平均尝试次数”，即 $P=1/E[X]$。原稿把首次成功概率相加当成名义概率，这个和实际上为1；应通过上式数值求解 $C$。由于概率封顶，$n\geq\lceil1/C\rceil$ 后的生存概率为0。

常见概率对应的PRD常数：

| 名义概率P | PRD常数C | 最大尝试次数 |
|-----------|----------|--------------|
| 5%        | 0.0038   | 264          |
| 10%       | 0.0147   | 69           |
| 15%       | 0.0322   | 32           |
| 20%       | 0.0557   | 18           |
| 25%       | 0.0847   | 12           |
| 30%       | 0.1189   | 9            |

表中 $C$ 只保留四位小数，因此名义概率是近似值；最大尝试次数按表中实际填写的 $C$ 计算。

**PRD的优势：**

- 显著减少极端情况（如连续50次失败）
- 正确校准 $C$ 后，长期触发率接近目标名义概率
- 玩家体验更加稳定

### 6.2.3 各种伪随机算法对比

除了PRD，游戏中还有多种伪随机算法，各有特点和适用场景：

**1. 递增概率型（Escalating Odds）**

每次失败后概率线性增加固定值：

- 初始概率：$p_0$
- 第n次尝试概率：$p_n = \min(p_0 + (n-1) \cdot \Delta p, 1)$，$n$ 从1开始
- 特点：简单直观，容易预测
- 应用：教学中的递增掉落与软保底模型

**2. Bad Luck Protection（坏运气保护）**

当连续失败次数超过阈值后，大幅提升概率：
```
if (失败次数 < 阈值):
    概率 = 基础概率
else:
    概率 = min(1, 基础概率 * (1 + 加成系数 * (失败次数 - 阈值)))
```

**3. Entropy System（熵系统）**

预先生成一个包含成功和失败的序列，然后随机打乱：

- 如10%概率：生成[1,0,0,0,0,0,0,0,0,0]然后shuffle
- 保证每个预先分好的10次批次恰有1次成功；跨批次的任意连续10次不一定有成功
- 缺点：可预测性较强

**4. 双重随机（Two-Roll System）**

先判定是否触发"幸运模式"，再进行实际判定：
```
第一次掷骰：是否进入幸运模式（30%）
如果幸运模式：
    成功率 = 基础概率 * 3
否则：
    成功率 = 基础概率 * 0.5
```

该例在两分支概率未封顶时，总概率为 $(0.3\times3+0.7\times0.5)p=1.25p$，并不保持基础概率；分支概率还需限制在0到1之间。

**算法对比表：**

| 算法类型 | 复杂度 | 可预测性 | 体验稳定性 | 适用场景 |
|---------|--------|----------|------------|----------|
| 真随机 | 低 | 低 | 差 | PvP平衡性要求高 |
| PRD | 中 | 中 | 优秀 | 暴击、闪避等战斗 |
| 递增概率 | 低 | 高 | 良好 | 抽卡保底 |
| 坏运气保护 | 中 | 中 | 良好 | 稀有掉落 |
| 熵系统 | 高 | 极高 | 极好 | 固定收益活动 |

### 6.2.4 实际应用场景选择

选择合适的随机算法需要考虑多个因素：

**场景一：PvP竞技场景**

- 推荐：真随机或轻度PRD
- 原因：保证公平性，避免可预测性被利用
- 案例：电竞游戏的暴击判定

**场景二：PvE副本掉落**

- 推荐：坏运气保护或递增概率
- 原因：避免玩家过度刷本，保护玩家时间投入
- 案例：魔兽世界的坐骑掉落

**场景三：付费抽卡系统**

- 推荐：硬保底 + 软保底组合
- 原因：既要刺激消费，又要避免负面舆论
- 案例：原神的90抽保底机制

**场景四：日常任务奖励**

- 推荐：熵系统或固定周期
- 原因：保证稳定收益，增强可预期性
- 案例：每日签到的累计奖励

**设计决策树：**
```
是否涉及真实货币？
├─ 是 → 优先设计明确上限，并公示规则
│   └─ 是否限定物品？
│       ├─ 是 → 硬保底+继承
│       └─ 否 → 递增概率型
└─ 否 → 是否PvP内容？
    ├─ 是 → 真随机/轻PRD
    └─ 否 → 根据稀有度选择
        ├─ 高稀有 → 坏运气保护
        └─ 低稀有 → PRD/熵系统
```

---

## 6.3 保底机制设计

保底机制是现代游戏概率系统的核心组成部分，它为玩家的投入设置了上限，避免了极端的负面体验。一个精心设计的保底系统不仅能保护玩家利益，还能成为刺激消费的重要手段。本节将详细探讨各类保底机制的设计原理和实现方法。

### 6.3.1 硬保底系统

硬保底（Hard Pity）是最直接的保底形式：当抽取次数达到固定值时，必定获得目标奖励。

**基础硬保底模型：**

设定参数：

- $N$：保底触发次数
- $p$：基础概率
- $P_{eff}$：反复抽取且成功后重置时的长期平均出货率

第 $N$ 抽必成功、前 $N-1$ 抽概率均为 $p$ 时：
$$P_{eff} = \frac{p}{1-(1-p)^N}$$

<!-- formula-chart:hard-pity-effective-rate -->
<figure class="formula-chart formula-chart--interactive" data-formulas="3">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/hard-pity-effective-rate.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-hard-pity-effective-rate" title="交互图表：保底也会改变长期出货率；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-hard-pity-effective-rate"><span>公式图解</span>基础概率p=1%；比较不同的硬保底上限N。<a class="formula-chart__open" href="assets/formula-charts/chapter6/hard-pity-effective-rate.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

这里 $0<p\leq1$、$N$ 为正整数，$E[X]=(1-(1-p)^N)/p$。$P_{eff}=1/E[X]$ 不是每抽都使用的条件概率：第 $N$ 抽仍为100%；若 $p=0$，只能靠保底，长期率为 $1/N$。

**硬保底的设计要点：**

1. **保底次数设定**
    - 结合玩家预算、单抽成本、获取周期与目标分位数选择，不能仅按均值倍数定值
    - 基础概率1%时，无保底平均100抽；90抽硬保底会把平均等待降至约59.53抽
    - 上限越高，尾部玩家的时间和资源负担通常越大；收入变化需另有数据支持

2. **计数器机制**
   ```
   保底计数器设计：
   - 每次未获得目标物品，计数器+1
   - 获得目标物品，计数器归零
   - 已连续失败N−1次时，下一抽（本轮第N抽）必定获得
   ```

3. **多重保底层级**
   ```
   层级保底教学示例（不对应现行游戏规则）：
   第一层：80次保底出5星
   第二层：连续2个5星不是指定目标后，第3个5星必为指定目标
   最坏上限：80×3=240次必定获得指定目标
   ```

### 6.3.2 软保底与概率递增

软保底（Soft Pity）是一种更柔和的保底机制，在接近保底次数时逐渐提升概率，而非突然保证获得。

**概率递增模型：**

基础设计：

- 前$n_0$次：保持基础概率$p_0$
- 第$n_0+1$到$N$次：概率递增

递增函数设计：
$$p(n) = \begin{cases}
p_0, & n \leq n_0 \\
\min(p_0 + k(n - n_0),1), & n_0 < n < N \\
1, & n = N
\end{cases}$$

其中 $k$ 是每抽增加的概率（百分点须换成小数）。若要求从 $n_0$ 到 $N$ 恰好线性升至100%，可取：
$$k = \frac{1 - p_0}{N - n_0}$$

<!-- formula-chart:soft-pity-hazard -->
<figure class="formula-chart formula-chart--interactive" data-formulas="4,5">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/soft-pity-hazard.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-soft-pity-hazard" title="交互图表：软保底：下一抽机会怎样变大；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-soft-pity-hazard"><span>公式图解</span>p₀=1%，前50抽不变，90抽硬保底；k=2.475个百分点/抽。<a class="formula-chart__open" href="assets/formula-charts/chapter6/soft-pity-hazard.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**软保底参数设计示例：**

采用常见讨论中的教学简化曲线（不是官方公示的逐抽概率表）：

- 基础概率：0.6%
- $n_0=73$，第74抽首次增加
- 概率递增：每抽+6个百分点，即 $k=0.06$
- 硬保底：第90抽

这个示例的斜率单独指定为0.06，不等于上式“刚好线性到100%”的斜率 $0.994/17\approx0.05847$；两种方案不要混用。

关键抽数可以直接代入核对；这里显示的是“此前一直没中时，这一抽成功的概率”，不是累计获得率：

| 这一抽是第几抽 | 1–73 | 74 | 80 | 89 | 90 |
| --- | --- | --- | --- | --- | --- |
| 这一抽成功的概率 | 0.6% | 6.6% | 42.6% | 96.6% | 100%（硬保底） |

**软保底的优势：**

1. **心理体验更好**：逐步提升的期待感
2. **消费曲线平滑**：避免都卡在保底线
3. **分布可以计算**：上述教学模型约60.13%的玩家在第75至85抽首次成功，仍须同时展示更早成功的人群与尾部

### 6.3.3 大小保底双轨制

双轨保底系统通过设置两个独立的保底机制，解决UP物品和常驻物品的平衡问题。

**双轨制原理：**

小保底（50/50机制）：

- 获得最高稀有度时，50%概率为UP物品
- 若未获得UP，下次必定为UP（大保底）

状态转移图：
```
    ┌─────────┐  50%UP   ┌─────────┐
    │ 小保底  │────────→│  获得UP  │
    └─────────┘          └─────────┘
         │                     ↑
    50%常驻│                   │100%
         ↓                     │
    ┌─────────┐           ┌─────────┐
    │获得常驻 │─────────→│  大保底  │
    └─────────┘           └─────────┘
```

**期望计算：**

设：

- $\mu$：单个5星的期望抽数（与硬保底上限 $N$ 区分）
- $r$：UP率（小保底时为0.5）

获得UP物品期望：

- 首个5星为UP：平均 $\mu$ 抽（概率50%）
- 首个非UP、第二个必UP：平均 $2\mu$ 抽（概率50%）
- 综合期望：$E = 0.5\mu + 0.5(2\mu) = 1.5\mu$
- 若每个5星最多 $N$ 抽，指定UP的最坏上限为 $2N$ 抽；平均值与最坏上限是两件事

**双轨制的变体：**

1. **积分兑换系统**（抽象机制）
    - 每次未获得UP积累点数
    - 点数达到阈值可兑换

2. **路径选择**（抽象机制）
    - 玩家预选目标
    - 连续两次偏离后必定获得

3. **概率提升型**
    - 每次获得非UP物品
    - 下次UP率提升（如50%→75%→100%）

### 6.3.4 保底继承机制

保底继承决定了玩家在不同卡池间切换时，保底进度是否保留。这一机制对玩家的抽卡策略和消费决策有重大影响。

**继承类型分类：**

1. **完全继承**
    - 同类型卡池间保底完全继承
    - 优点：玩家友好，减少焦虑
    - 缺点：可能降低冲动消费

2. **部分继承**
    - 仅继承部分进度（如50%）
    - 或仅继承特定状态（如大小保底状态）

3. **不继承**
    - 每个卡池独立计算
    - 促进当期消费，但可能引起不满

**继承策略设计矩阵：**

| 卡池类型 | 继承策略 | 设计理由 |
|----------|----------|----------|
| 限定角色池 | 相互继承 | 鼓励玩家尝试不同角色 |
| 限定武器池 | 独立/部分继承 | 武器价值高，独立刺激消费 |
| 常驻池 | 永久保留 | 作为保底池，给玩家安全感 |
| 新手池 | 完全独立 | 一次性优惠，不影响其他 |

**继承机制的数值影响：**

假设玩家在卡池A已连续失败 $n$ 次。$n\times c$ 是此前的名义投入，不等于可兑现的“继承价值”，也不应只从切换方案扣除一次。比较从现在起相同的未来预算 $m$ 抽：

$$U_{switch} = P_B(m\mid n) \times V_B - m \times c - K$$
$$U_{continue} = P_A(m\mid n) \times V_A - m \times c$$

<!-- formula-chart:carryover-future-choice -->
<figure class="formula-chart formula-chart--interactive" data-formulas="6,7">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/carryover-future-choice.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-carryover-future-choice" title="交互图表：切换卡池，要比较未来的选择；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-carryover-future-choice"><span>公式图解</span>教学例：未来20抽，P_A=P_B=0.6，V_A=80，c=1，切池成本K=5。<a class="formula-chart__open" href="assets/formula-charts/chapter6/carryover-future-choice.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

$P_A$、$P_B$ 是继承进度 $n$ 后，在未来 $m$ 抽内得到相应目标的概率；$V_A$、$V_B$ 是玩家对两个目标的价值，$c$ 是单抽成本，$K$ 是额外切换成本，价值和成本须用同一单位。$P$ 要根据实际卡池规则计算，不能把剩余抽数直接当概率。这个简化效用模型假设计划花完 $m$ 抽且只计是否得到目标；若获得目标即停止，应改用期望实际抽数计算成本。

---

## 6.4 掉落表设计与稀有度控制

掉落表是概率系统的基础数据结构，它定义了所有可能的产出及其对应概率。一个优秀的掉落表设计不仅要考虑数值平衡，还要兼顾玩家心理、经济系统和长期运营。

### 6.4.1 掉落池结构设计

**基础掉落池模型：**

掉落池通常采用分层结构：

1. 稀有度层：先确定稀有度
2. 物品层：在该稀有度内选择具体物品

```
掉落结构示例：
┌─────────────┐
│  稀有度判定  │
└──────┬──────┘
       │
   ┌───┴───┐
   │       │
5星(0.6%) 4星(5.1%)  3星(94.3%)
   │       │           │
┌──┴──┐ ┌──┴──┐    ┌──┴──┐
│角色池││武器池│    │材料池│
└─────┘ └─────┘    └─────┘
```

**权重池设计：**

物品权重计算：
$$P_i = \frac{w_i}{\sum_{j=1}^{n} w_j}$$

<!-- formula-chart:weighted-drop-pool -->
<figure class="formula-chart formula-chart--interactive" data-formulas="8">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/weighted-drop-pool.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-weighted-drop-pool" title="交互图表：权重像抽签纸条，先合计再分份；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-weighted-drop-pool"><span>公式图解</span>A、B、C权重为1、3、6；补充示例：A权重按e^(−0.1t)衰减。<a class="formula-chart__open" href="assets/formula-charts/chapter6/weighted-drop-pool.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

其中$w_i$是物品$i$的权重

权重设置原则：

- 新物品：较高权重（促进获取）
- 强力物品：较低权重（保持稀有性）
- 过渡物品：中等权重（填充作用）

**动态权重调整：**

根据玩家拥有情况调整：
```
if (已拥有该角色):
    if (命座数 < 6):
        权重 = 基础权重 * 0.8
    else:
        权重 = 基础权重 * 0.1
else:
    权重 = 基础权重 * 1.5  # 优先获得新角色
```

### 6.4.2 权重系统与稀有度梯度

**稀有度梯度设计：**

幂律是可以试验的一种稀有度权重方案，不是所有游戏都必须遵循的规律。选定有限等级 $r=1,\ldots,R$ 后：

$$P(r) = k \cdot r^{-\alpha}$$

<!-- formula-chart:rarity-power-law -->
<figure class="formula-chart formula-chart--interactive" data-formulas="9">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/rarity-power-law.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-rarity-power-law" title="交互图表：稀有度分布必须先归一；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-rarity-power-law"><span>公式图解</span>稀有度r=1到4；比较α=1与α=2，每条线的四项概率合计100%。<a class="formula-chart__open" href="assets/formula-charts/chapter6/rarity-power-law.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

其中：

- $r$：稀有度等级
- $\alpha$：分布指数（通常1.5-2.5）
- $k=1/\sum_{r=1}^{R}r^{-\alpha}$：使各等级概率之和为1的归一化常数

典型的稀有度概率分配：
```
6星/SSR：0.5% - 3%
5星/SR ：3% - 15%
4星/R  ：15% - 40%
3星/N  ：剩余部分
```

**权重膨胀控制：**

随着物品池扩大，需要调整权重策略：

1. **等权重稀释**
    - 新物品加入，所有同稀有度物品权重均等
    - 问题：老物品越来越难获得

2. **分组轮换**
    - 将物品分组，定期轮换可获得组
    - 优点：控制池子大小，保持获得率

3. **渐进稀释**
    - 新物品初始高权重，逐步降低
    - 公式：$w_t = w_0 \cdot e^{-\lambda t}$；它只给出权重，最终概率仍需除以当期总权重

### 6.4.3 UP机制与限定池

UP（Rate Up）机制是提升特定物品获得概率的系统，是游戏运营的核心工具。

**UP率设计模型：**

基础UP占比：

- 5星UP占5星：通常50%-80%
- 4星UP占4星：通常50%
- 多UP分配：均分或加权

**限定池设计要点：**

1. **时间限定**
    - 创造稀缺性和紧迫感
    - 周期：2-3周较优

2. **复刻策略**
    - 首次：最高价值
    - 复刻间隔：4-6个月
    - 复刻递减：逐次降低吸引力

3. **联动限定**
    - 极高稀缺性
    - 可能永不复刻
    - 需谨慎定价

**双UP池概率计算：**

两个UP角色A和B，基础5星率$p$，UP占比$r$：

- P(A) = P(B) = $\frac{p \cdot r}{2}$
- P(常驻5星) = $p \cdot (1-r)$

### 6.4.4 掉落保护机制

掉落保护机制用于防止玩家长期无法获得某类物品，提升整体游戏体验。

**重复保护（Duplicate Protection）：**

防止连续获得重复物品：
```
最近N次记录 = [A, B, C]
if (随机结果 in 最近N次记录):
    重新随机（最多3次）
    if (仍然重复):
        强制选择未拥有物品
```

**稀有保护（Rarity Protection）：**

保证最低稀有度产出：

- 每10次至少1个4星
- 每30次至少1个材料包
- 实现：第N次强制提升稀有度

**智能掉落（Smart Loot）：**

根据玩家需求调整掉落：

1. 检测玩家职业/角色
2. 提升相关装备权重
3. 降低无用物品权重

权重调整公式：
$$w_{adj} = w_{base} \times (1 + \beta \times relevance)$$

<!-- formula-chart:smart-loot-normalization -->
<figure class="formula-chart formula-chart--interactive" data-formulas="10">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/smart-loot-normalization.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-smart-loot-normalization" title="交互图表：智能掉落调的是权重，不是直接加概率；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-smart-loot-normalization"><span>公式图解</span>目标物基础权重10，其他物总权重30；相关性=1，β从0到3。<a class="formula-chart__open" href="assets/formula-charts/chapter6/smart-loot-normalization.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

其中 relevance 是相关性评分（0到1），$\beta\geq0$；调整后仍需在同一掉落池内重新归一化，权重并不是概率。未拥有物品为空时，重复保护也需要明确定义回退规则。

---

## 6.5 期望值计算与玩家感知

理解数学期望与玩家心理感知之间的差异，是设计成功概率系统的关键。本节将探讨如何准确计算期望值，以及如何设计系统来改善玩家的主观体验。

### 6.5.1 数学期望vs心理期望

**数学期望计算：**

对于概率系统，获得特定物品的期望消耗：

基础期望（无保底）：
$$E[X] = \frac{1}{p}$$

有保底时的期望：
$$E[X_{pity}] = \sum_{k=1}^{N-1} k \cdot p(1-p)^{k-1} + N \cdot (1-p)^{N-1}$$

<!-- formula-chart:expected-wait-comparison -->
<figure class="formula-chart formula-chart--interactive" data-formulas="11,12">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/expected-wait-comparison.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-expected-wait-comparison" title="交互图表：平均等待与保底上限是两回事；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-expected-wait-comparison"><span>公式图解</span>左图无保底；右图固定p=1%，比较20到160抽硬保底。<a class="formula-chart__open" href="assets/formula-charts/chapter6/expected-wait-comparison.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**玩家心理期望偏差：**

1. **赌徒谬误**
    - 玩家认为："失败越多，下次成功概率越高"
    - 实际：独立事件概率不变

2. **锚定效应**
    - 玩家锚定在"官方公布的概率"
    - 忽视实际分布的长尾

3. **损失厌恶**
    - 失败的负面情绪 > 成功的正面情绪
    - 需要设计补偿机制

**期望值的完整计算框架：**

先写出每一抽的条件概率和保底状态，再求首次成功分布；各机制通常不能简单作为“修正项”相加。软保底可通过生存概率求和：$E[X]=\sum_{n=0}^{N-1}P(X>n)$；若需要指定UP，再对UP状态做转移计算。

按6.3.2的教学参数精确求和：

- 仅固定0.6%、无保底：期望约166.67抽
- 第74抽开始每抽加6个百分点、90抽硬保底：期望约62.30抽
- 再采用首次50%、失败后下一个5星必UP：UP期望约93.45抽

这些是明确假设下的计算值，不代表当前真实游戏的官方综合概率或收入预测。

### 6.5.2 分布方差与玩家体验

方差决定了玩家体验的稳定性。即使期望相同，高方差会导致极端体验。

**方差计算：**

几何分布的方差：
$$Var(X) = \frac{1-p}{p^2}$$

标准差：
$$\sigma = \sqrt{Var(X)} = \frac{\sqrt{1-p}}{p}$$

<!-- formula-chart:spread-and-quantiles -->
<figure class="formula-chart formula-chart--interactive" data-formulas="13,14">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/spread-and-quantiles.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-spread-and-quantiles" title="交互图表：用分位数看见平均值后面的人；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-spread-and-quantiles"><span>公式图解</span>独立抽取p=2%；均值50抽，方差2450抽²，标准差约49.50抽。<a class="formula-chart__open" href="assets/formula-charts/chapter6/spread-and-quantiles.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**分布区间分析：**

玩家获得物品所需次数的分布：

- 25%分位数：$Q_1 = \lceil \frac{\ln(0.75)}{\ln(1-p)} \rceil$
- 中位数：$Q_2 = \lceil \frac{\ln(0.5)}{\ln(1-p)} \rceil$  
- 75%分位数：$Q_3 = \lceil \frac{\ln(0.25)}{\ln(1-p)} \rceil$

**降低体验方差的设计：**

1. **多重保底层级**
   ```
   第40次：补偿材料
   第70次：补偿碎片
   第90次：必得本轮目标
   效果：不同层级保护不同奖励；若40次就保证同一目标，后续上限便不再起作用
   ```

2. **渐进式奖励**
    - 即使未获得目标，给予部分价值
    - 如：碎片系统、积分兑换

3. **分段概率提升**
   ```
   1-50抽：1%
   51-70抽：3%
   71-80抽：10%
   81-89抽：20%
   第90抽：100%（硬保底）
   ```

### 6.5.3 可视化反馈设计

优秀的反馈设计能显著改善玩家的心理感知，即使实际概率未变。

**演出分级：**

根据结果稀有度设计不同演出：
```
3星：普通光效（0.5秒）
4星：紫光+音效（1.5秒）
5星：金光+特写+震动（3秒）
```

**期待值营造：**

1. **预兆系统**
    - 抽卡前的征兆（流星颜色）
    - 营造"这次要出货"的感觉

2. **进度可视化**
    - 显示距离保底的进度条
    - 累计失败次数提示

3. **假暂停技巧**
   ```
   显示3星 → 暂停0.3秒 → 升级为4星
   显示4星 → 暂停0.5秒 → 升级为5星
   增强"逆转"的快感
   ```

**历史记录设计：**

展示信息的选择：

- 显示：最近获得的高稀有度
- 显示：连续失败次数、当前保底进度和下一抽适用规则
- 强调：累计获得数量

### 6.5.4 历史记录与统计展示

统计展示应帮助玩家理解投入与结果，而不是通过隐藏失败记录制造错误判断。

**统计维度设计：**

正面强化维度：

- 总计获得5星数量
- 平均多少抽出5星
- 最幸运的一次（最少抽数）

同时保留：

- 完整抽取记录与最长等待次数
- 累计抽数、消耗资源与可核对的消费记录
- 若提供群体比较，明确样本、时间窗口和计算方式；不要用无依据的百分位排名

**幸运值系统：**

将概率结果转化为"幸运值"：
$$幸运值 = \max(0, 100 - \frac{实际抽数}{期望抽数} \times 50)$$

<!-- formula-chart:luck-score-proxy -->
<figure class="formula-chart formula-chart--interactive" data-formulas="15">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/luck-score-proxy.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-luck-score-proxy" title="交互图表：幸运分只是换一种方式写抽数；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-luck-score-proxy"><span>公式图解</span>固定期望E=50抽；实际抽数x从1到150。<a class="formula-chart__open" href="assets/formula-charts/chapter6/luck-score-proxy.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

展示方式：
```
示例：实际30抽，理论期望100抽
本次展示分：100−(30/100)×50=85
这个分数不表示“超过85%或73%的玩家”
```

**里程碑激励：**

设置累计抽卡里程碑：

- 100抽：纪念头像框
- 365抽：周年纪念称号
- 1000抽：专属特效

里程碑奖励应说明条件和上限，不应掩盖累计成本，也不代表继续抽取更容易成功。

---

## 6.6 案例分析

本节沿用原稿涉及的游戏来比较机制思路，统一按**历史或教学简化案例**阅读，不作为现行卡池规则说明。软保底逐抽曲线、UP比例、继承条件和兑换资格可能因版本、地区和卡池而不同；实际使用时应核对对应游戏的当前公示。本章交互实验只计算明确写出的教学参数。

### 6.6.1 原神祈愿系统深度解析

以“稀有度保底＋目标角色保底＋进度继承”的组合思路为例，将两个问题分开：先问多久得到一个5星，再问这个5星是不是指定目标。

**用于本章复算的教学模型：**

- 基础概率0.6%，前73抽不变。
- 第74抽起每抽增加6个百分点，第90抽硬保底。
- 第一个5星有50%概率是目标；如果不是，下一5星必为目标。
- 每次得到5星后重置稀有度计数，得到目标后重置目标保证状态。

这个模型中，一个5星平均约62.30抽，指定目标平均约93.45抽，最坏上限180抽。“平均1.5个5星”不能写成“1.5个硬保底”。多目标武器池还需额外定义定轨规则，不能直接套用角色池的目标上限。

**资源计划示例：**若纯教学假设每月可积累60抽，平均93.45抽约相当于1.56个月资源，180抽上限相当于3个月。前者不是“两个月必得”的承诺；付费档位、赠送资源及真实活动产出不在这个模型内。

### 6.6.2 FGO召唤机制研究

原稿使用“早期无硬保底”来说明独立抽取的长尾。本节保留这个**无保底教学对照**，不把“无传统保底”当作该游戏当前规则。

- 假设目标概率1%、没有保底，首次成功均值为100抽。
- 300抽仍未获得的概率约为 $0.99^{300}=4.90\%$。
- 加入硬保底、指定对象兑换或限定奖励后，必须重新计算，不能沿用无保底分布。
- 兑换机制要说明兑换对象、兑换成本和资格；不能把高门槛兑换直接视为所有玩家都可用的保底。

重复角色提升技能或宝具等级会改变玩家追求的目标数量。因此“获得第一个”的分布与“集齐多份”的成本应分别展示。

### 6.6.3 明日方舟的双重保底

以“基础掉率＋连续失败后递增＋兑换商店”作为比较思路。教学参数取基础2%，前50抽不变，第51抽起每抽增加2个百分点，并在达到100%时必出。

- 第51抽的概率为4%，第99抽为100%。
- 稀有度保底只保证出现6星，不自动保证指定干员。
- UP占比必须区分“所有UP合计”与“某一个目标的占比”。
- 兑换商店提供另一条获取路径，但兑换速度取决于凭证来源和已拥有角色，不能仅凭固定抽数断言必定获得足够凭证。

### 6.6.4 炉石传说的开包机制

以“新手阶段保底＋长期保底＋重复保护”比较开包体验。以下概率表是**人为设定的教学分段曲线**，不是官方逐包概率表：

| 距上次目标奖励的包数 | 本包成功概率 |
|---|---|
| 1–10 | 5.37% |
| 11–20 | 6.45% |
| 21–30 | 8.60% |
| 31–39 | 12.90% |
| 40 | 100% |

新手阶段若另设“前10包必出”，应单独建立计数器；重复保护则决定抽到哪张卡，不能直接当作提高稀有度概率。比较方案时要分别看首次奖励、长期等待与收藏重复率。

---

## 6.7 本章小结

抽卡与掉落系统是现代游戏的核心机制之一，其设计质量直接影响游戏的商业成功和玩家满意度。通过本章的学习，我们深入理解了概率系统的数学原理和心理学基础。

### 核心要点回顾

1. **随机算法选择**
    - 真随机适用于竞技公平性要求高的场景
    - PRD和伪随机能提供更稳定的玩家体验
    - 根据具体场景选择合适的算法至关重要

2. **保底机制设计**
    - 硬保底提供消费上限，保护玩家利益
    - 软保底创造渐进期待，优化心理体验
    - 保底继承影响玩家的长期规划和消费决策

3. **掉落表与稀有度**
    - 分层结构便于控制和调整
    - 权重系统需要考虑长期运营的膨胀问题
    - UP机制是刺激消费的核心手段

4. **期望值与玩家感知**
    - 数学期望与心理期望存在显著偏差
    - 方差控制对玩家体验影响巨大
    - 可视化反馈能有效改善主观感受

### 关键公式总结

**几何分布期望与方差：**
$$E[X] = \frac{1}{p}, \quad Var(X) = \frac{1-p}{p^2}$$

<!-- formula-chart:summary-geometric -->
<figure class="formula-chart formula-chart--interactive" data-formulas="16">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/summary-geometric.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-summary-geometric" title="交互图表：概率越低，等待也更分散；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-summary-geometric"><span>公式图解</span>独立抽取；基础概率从1%提高到10%。<a class="formula-chart__open" href="assets/formula-charts/chapter6/summary-geometric.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**PRD概率递增：**
$$p(n) = \min(C \cdot n,1), \quad \text{成功后重置计数}$$

<!-- formula-chart:summary-prd -->
<figure class="formula-chart formula-chart--interactive" data-formulas="17">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/summary-prd.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-summary-prd" title="交互图表：PRD成功后，计数一定要清零；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-summary-prd"><span>公式图解</span>C=0.1的教学序列：第3次成功，下一轮第4次成功。<a class="formula-chart__open" href="assets/formula-charts/chapter6/summary-prd.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**有保底的期望值：**
$$E[X_{pity}] = \sum_{k=1}^{N-1} k \cdot p(1-p)^{k-1} + N \cdot (1-p)^{N-1}$$

<!-- formula-chart:summary-hard-pity -->
<figure class="formula-chart formula-chart--interactive" data-formulas="18">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/summary-hard-pity.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-summary-hard-pity" title="交互图表：算保底期望，要加上最后一抽的人；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-summary-hard-pity"><span>公式图解</span>p=1%，第90抽硬保底；全部首次成功概率合计100%。<a class="formula-chart__open" href="assets/formula-charts/chapter6/summary-hard-pity.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**双轨保底期望：**
$$E[UP] = p_{up} \cdot E[5星] + (1-p_{up}) \cdot 2 \cdot E[5星]$$

<!-- formula-chart:target-up-guarantee -->
<figure class="formula-chart formula-chart--interactive" data-formulas="19">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/target-up-guarantee.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-target-up-guarantee" title="交互图表：出五星，不等于拿到指定角色；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-target-up-guarantee"><span>公式图解</span>单个五星平均60抽；首次指定目标率r=37.5%，错一次后下个五星必为目标。<a class="formula-chart__open" href="assets/formula-charts/chapter6/target-up-guarantee.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

### 设计原则总结

1. **概率与规则透明**：说明基础概率、条件概率、保底上限与继承规则，提供可核对记录
2. **资源预算与体验保护**：检查个人预算、等待分布和最坏上限，不只优化平均数
3. **短期体验与长期目标**：即时满足与长线追求并重
4. **个体差异与整体公平**：接受方差，但控制极端情况

---

## 6.8 练习题

### 基础题

**练习6.1：概率计算**
某游戏的SSR角色基础概率为2%，请计算：

- **a)** 不考虑保底，获得第一个SSR的期望抽数
- **b)** 100抽内至少获得1个SSR的概率
- **c)** 200抽内一个都没有的概率

<!-- probability-lab:random -->
<figure class="curve-tuning-lab probability-tuning-lab" data-mode="random">
  <div class="curve-tuning-lab__viewport">
  <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter6/probability-tuning-lab.html#random" title="第六章互动练习 · 6.1 独立抽取" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先调参数达到题目要求，再体验同一规则下的玩家过程。<a href="assets/formula-charts/chapter6/probability-tuning-lab.html#random" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /probability-lab:random -->

*Hint: 使用几何分布和二项分布的公式*

<details>
<summary>参考答案</summary>

- **a)** 期望抽数 = 1/0.02 = 50抽

- **b)** P(100抽内至少1个) = 1 - (0.98)^100 = 1 - 0.133 = 86.7%

- **c)** P(200抽全失败) = (0.98)^200 = 0.0176 = 1.76%


<!-- formula-chart:exercise-6-1 -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/exercise-6-1.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-6-1" title="交互图表：练习6.1：平均与长尾一起看；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-6-1"><span>答案图解</span>独立抽取p=2%，无保底；核对50抽均值、100抽成功率和200抽未成功率。<a class="formula-chart__open" href="assets/formula-charts/chapter6/exercise-6-1.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

---

**练习6.2：PRD常数计算**
如果想要实现名义概率为15%的PRD系统，已知PRD常数C约为0.0322，请计算：

- **a)** 最多需要多少次尝试必定触发
- **b)** 第5次尝试时的实际触发概率

<!-- probability-lab:prd -->
<figure class="curve-tuning-lab probability-tuning-lab" data-mode="prd">
  <div class="curve-tuning-lab__viewport">
  <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter6/probability-tuning-lab.html#prd" title="第六章互动练习 · 6.2 PRD" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先调参数达到题目要求，再体验同一规则下的玩家过程。<a href="assets/formula-charts/chapter6/probability-tuning-lab.html#prd" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /probability-lab:prd -->

*Hint: PRD中，第n次概率 = n × C，当概率≥1时必定触发*

<details>
<summary>参考答案</summary>

- **a)** 当n × C ≥ 1时必定触发
   n ≥ 1/0.0322 = 31.06
   所以最多需要32次

- **b)** 第5次的概率 = 5 × 0.0322 = 0.161 = 16.1%


<!-- formula-chart:exercise-6-2 -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/exercise-6-2.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-6-2" title="交互图表：练习6.2：第31次还差一点；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-6-2"><span>答案图解</span>按题目四舍五入常数C=0.0322计算；n从1开始。<a class="formula-chart__open" href="assets/formula-charts/chapter6/exercise-6-2.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

---

**练习6.3：保底期望值**
某卡池5星概率1%，90抽硬保底，请计算考虑保底后的实际期望抽数。

<!-- probability-lab:pity -->
<figure class="curve-tuning-lab probability-tuning-lab" data-mode="pity">
  <div class="curve-tuning-lab__viewport">
  <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter6/probability-tuning-lab.html#pity" title="第六章互动练习 · 6.3 软硬保底" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先调参数达到题目要求，再体验同一规则下的玩家过程。<a href="assets/formula-charts/chapter6/probability-tuning-lab.html#pity" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /probability-lab:pity -->

*Hint: 需要考虑90抽前自然出货和触发保底两种情况*

<details>
<summary>参考答案</summary>

E = Σ(k=1 to 89) k × 0.01 × (0.99)^(k−1) + 90 × (0.99)^89

也可对每抽前仍未成功的概率求和：E = Σ(n=0 to 89) 0.99^n = (1−0.99^90)/0.01 ≈ 59.5268抽。

实际期望约59.53抽，比无保底的100抽降低约40.47%。第90抽直接保底的人约占 $0.99^{89}\approx40.88\%$；他们的等待仍是90抽，不能把59.53当作每个玩家的上限。


<!-- formula-chart:exercise-6-3 -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/exercise-6-3.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-6-3" title="交互图表：练习6.3：90抽保底的平均是59.53；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-6-3"><span>答案图解</span>基础p=1%，第90抽必出；对比无保底均值100抽。<a class="formula-chart__open" href="assets/formula-charts/chapter6/exercise-6-3.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

---

### 挑战题

**练习6.4：双UP池设计**
设计一个双UP角色池，要求：

- 5星基础概率0.6%
- 两个UP角色总占比75%
- 90抽保底出5星
- 设计一个机制确保180抽内必定获得指定UP角色

<!-- probability-lab:target -->
<figure class="curve-tuning-lab probability-tuning-lab" data-mode="target">
  <div class="curve-tuning-lab__viewport">
  <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter6/probability-tuning-lab.html#target" title="第六章互动练习 · 6.4 指定 UP" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先调参数达到题目要求，再体验同一规则下的玩家过程。<a href="assets/formula-charts/chapter6/probability-tuning-lab.html#target" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /probability-lab:target -->

*Hint: 考虑路径记录或积分系统*

<details>
<summary>参考答案</summary>

方案一：路径记录系统

1. 玩家选择目标角色（A或B）
2. 获得5星时：
    - 37.5%概率获得A
    - 37.5%概率获得B
    - 25%概率获得常驻
3. 第一个5星如果不是指定目标，第二个5星必定为该目标；获得目标后重置路径状态
4. 最坏情况：90+90=180抽。若设计成连续2次偏离后第3个才保证，最坏上限就是270抽，不满足本题要求
5. 37.5%是首次5星内的条件概率；触发目标保证后，该次条件概率为100%，不能宣称所有5星始终维持37.5/37.5/25比例

方案二：积分兑换系统

1. 每抽获得1积分
2. 180积分可兑换任意UP角色
3. 获得目标角色后积分清零


<!-- formula-chart:exercise-6-4 -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/exercise-6-4.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-6-4" title="交互图表：练习6.4：180抽保证指定目标；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-6-4"><span>答案图解</span>基础五星0.6%，UP合计75%；无保证时单抽A=0.6%×75%÷2=0.225%。<a class="formula-chart__open" href="assets/formula-charts/chapter6/exercise-6-4.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

---

**练习6.5：收益优化问题**
某游戏计划推出限定角色，市场调研显示：

- 保底90抽：预期收入100万
- 保底120抽：预期收入130万
- 保底150抽：预期收入140万
- 保底180抽：预期收入120万

同时发现软保底能提升20%的总收入。请设计最优方案。

*Hint: 考虑玩家心理承受能力和口碑风险*

<details>
<summary>参考答案</summary>

只按题目给定的收入表、并假设每个方案都同样提升20%，四个方案分别为120万、156万、168万、144万。因此**收入这一项的最大值是150抽方案的168万**。

如果另外提出“硬保底不得超过120抽”的玩家体验约束，则在满足约束的方案中选择120抽，表中收入为156万。这是一项有明确约束的取舍，不能称120抽是原表收入最高。

题目没有提供软保底起点或斜率如何影响收入、成本与留存的数据，因此无法唯一求出软保底参数。可将“前80抽基础概率、第81抽起递增、120抽硬保底”作为待验证方案；斜率需明确基础概率后计算，并封顶100%。若每抽加5个百分点，很可能早于120抽就达到100%，实际最坏上限会随之提前。

验收应同时检查：收入假设是否有证据、目标等待分布是否满足玩家预算、概率规则与成本是否透明。题设的20%是给定假设，不是软保底普遍能带来的增收结论。


<!-- formula-chart:exercise-6-5 -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/exercise-6-5.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-6-5" title="交互图表：练习6.5：最优方案取决于约束；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-6-5"><span>答案图解</span>题设收入为100、130、140、120万；软保底统一乘1.2，仅按题设计算。<a class="formula-chart__open" href="assets/formula-charts/chapter6/exercise-6-5.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

---

**练习6.6：防工作室设计**
设计一个掉落系统，既要保证正常玩家体验，又要防止工作室批量刷取。给出具体的数值方案和检测机制。

<!-- probability-lab:drop -->
<figure class="curve-tuning-lab probability-tuning-lab" data-mode="drop">
  <div class="curve-tuning-lab__viewport">
  <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter6/probability-tuning-lab.html#drop" title="第六章互动练习 · 6.6 掉落收益" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先调参数达到题目要求，再体验同一规则下的玩家过程。<a href="assets/formula-charts/chapter6/probability-tuning-lab.html#drop" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /probability-lab:drop -->

*Hint: 考虑时间窗口、账号关联、异常行为检测*

<details>
<summary>参考答案</summary>

掉落系统设计（示例参数，须公开规则并验证正常玩家影响）：

1. 公开金币奖励递减
    - 基础奖励为每次100金币，每日前10次发放100金币
    - 第11–30次发放50金币，第31次起发放10金币
    - 稀有物品掉率保持公示值不变；本题通过公开的确定性金币奖励控制重复刷取产出
    - 显示每日重置时间、当前奖励阶段和下一次收益；如另行调整稀有掉率，也必须明确公示，不能与金币乘数混用

2. 时间窗口与关联信号
    - 示例副本CD：5分钟，先检查正常玩家可用时间
    - 同IP或同设备账号量仅作为复核信号；家庭、校园和网吧可能共享网络
    - 仅凭IP、设备或活跃时长不能判定工作室

3. 异常检测
    - 24小时在线超过20小时
    - 掉落转移频率异常
    - 社交行为缺失

4. 处置与复核
    - 对关联转移、自动化行为与持续异常进行交叉验证
    - 记录命中证据、人工复核与申诉通道，评估误伤率
    - 不对疑似账号秘密修改公示掉率；教学模拟只评估产出和正常玩家代价，不承诺能识别或阻断工作室


<!-- formula-chart:exercise-6-6 -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/exercise-6-6.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-6-6" title="交互图表：练习6.6：公开收益规则与误伤边界；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-6-6"><span>答案图解</span>教学累计奖励：前10次×1，11至30次×0.5，之后×0.1；每次基础1单位。<a class="formula-chart__open" href="assets/formula-charts/chapter6/exercise-6-6.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

---

**练习6.7：综合系统设计**
为一款二次元收集类手游设计完整的抽卡系统，包括：

- 稀有度设置（至少3个等级）
- 概率分配
- 保底机制
- UP池规则
- 商业化定价

要求月收入期望达到1000万，同时保持良好口碑。

<!-- probability-lab:business -->
<figure class="curve-tuning-lab probability-tuning-lab" data-mode="business">
  <div class="curve-tuning-lab__viewport">
  <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter6/probability-tuning-lab.html#business" title="第六章互动练习 · 6.7 收入假设" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先调参数达到题目要求，再体验同一规则下的玩家过程。<a href="assets/formula-charts/chapter6/probability-tuning-lab.html#business" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /probability-lab:business -->

*Hint: 参考成功游戏案例，但要有创新点*

<details>
<summary>参考答案</summary>

系统设计：

稀有度与概率：

- 6星：1.5%（UP占70%）
- 5星：8.5%（UP占50%）
- 4星：40%
- 3星：50%

保底机制（单UP教学池）：

- 6星：80抽硬保底，前60抽保持基础概率、第61抽起递增；斜率尚需按目标等待分布校准
- 大小保底：首次70%为UP、30%非UP；首次非UP后，下一个6星必为UP（与上面的UP占比口径一致）
- 保底完全继承

创新机制：

1. 共鸣系统候选：每拥有1个角色，指定“新角色”类别增加0.1个百分点，上限1个百分点；必须说明这部分从哪一类别扣除，保证总概率为100%，并重新计算综合概率
2. 好友助力候选：好友抽到6星，自己下一抽的6星条件概率乘以1.10（一次），封顶100%；这里不是加10个百分点。它与软保底的结算顺序、公示和滥用边界仍需验证
3. 月度天井：每月累计200抽可任选当期UP

以上创新机制是候选项，未计入下方收入情景，也不是已经校准完成的组合方案。先分别验证，再叠加复算。

定价策略：

- 首充6元：10抽（一次性）
- 月卡30元：每天1抽（30天）
- 大月卡68元：每天2抽+资源
- 648元：80抽（恰好一个保底）

收入预估：

- 月活跃100万
- 付费率8%
- 月ARPPU（每位付费玩家平均月收入贡献）125元
- 月收入 = 100万 × 8% × 125 = 1000万元
- 若ARPPU取原稿的1250元，结果应为1亿元，不能写成1000万元

以上是收入情景算式，不是由抽卡概率自动推出的预测。付费率、ARPPU、留存与口碑必须由独立数据验证；设计验收还应列出免费资源、单抽标价、玩家预算、平均及最坏获取成本。


<!-- formula-chart:exercise-6-7 -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter6/exercise-6-7.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-6-7" title="交互图表：练习6.7：收入目标要和体验分开验证；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-6-7"><span>答案图解</span>教学对照：6星前79抽固定1.5%，第80抽必出；首目标率70%，错一次后保证目标。<a class="formula-chart__open" href="assets/formula-charts/chapter6/exercise-6-7.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

---

## 6.9 常见陷阱与错误（Gotchas）

在设计和实施概率系统时，即使是经验丰富的策划也容易犯一些错误。本节总结了最常见的陷阱和调试技巧。

### 概率设计陷阱

**1. 概率欺骗**

- **错误**：显示2%，实际1.5%
- **后果**：一旦被发现，信任崩塌，可能面临法律风险
- **正确做法**：严格遵守公示概率，通过其他机制调节收益

**2. 保底设置过高**

- **错误**：为了增加收入，设置200抽保底
- **后果**：玩家绝望，大量流失，口碑崩坏
- **检查方法**：将保底次数换算为时间与资源成本，再与目标玩家预算对照；不存在适用于所有游戏的统一抽数阈值

**3. 忽视方差影响**

- **错误**：只关注期望，不考虑分布
- **案例**：独立2%概率的期望为50抽，但约13.26%的玩家100抽后仍未成功
- **解决**：使用伪随机或多层保底降低方差

**4. 稀释过度**

- **错误**：不断加入新角色，老角色概率趋近于0
- **后果**：新玩家无法获得老角色，收集困难
- **方案**：轮换池、复刻机制、常驻池分离

### 实现错误

**5. 随机数生成器问题**

- **错误**：使用时间戳作为种子，可预测
- **错误**：客户端生成随机数，可被修改
- **正确**：服务器端使用加密级随机数生成器

**6. 浮点精度错误**
```
错误示例：
if (random() < 0.1 + 0.1 + 0.1) // 可能不等于0.3

更稳妥的实现示例：
将概率转换为约定的整数权重，再用无偏整数随机数比较
同时检查权重总和、边界和抽样分布；字面量0.3本身也不是二进制精确小数
```

**7. 概率累加错误**

- **错误**：多个独立概率直接相加
- **示例**：两个30%概率的效果，误以为是60%
- **正确**：1 - (1-0.3)×(1-0.3) = 51%

### 运营陷阱

**8. 临时修改概率**

- **错误**：活动期间悄悄调整概率
- **后果**：数据异常，玩家发现后信任危机
- **建议**：使用明确的"概率UP"活动

**9. 测试环境泄露**

- **错误**：测试服概率设置过高，被玩家发现
- **影响**：玩家预期管理失败
- **防范**：测试服明确标识，数据及时清理

**10. 补偿计算错误**

- **场景**：概率bug导致玩家损失
- **错误补偿**：按期望值补偿（忽视已投入成本）
- **核算方式**：根据受影响记录、规则差异与已投入资源制定补偿，并公开计算口径；单一均值不能还原每个人的损失

### 数据分析误区

**11. 幸存者偏差**

- **现象**：只看到欧皇晒图，以为概率很高
- **实际**：沉默的大多数都是非酋
- **分析方法**：查看全服数据分布，而非个例

**12. 小样本误判**

- **错误**：100次测试，出了3个SSR，判定概率正确（2%）
- **问题**：样本太小，置信度不足
- **建议**：按概率、可接受误差和置信水平确定样本量，再选择适当的比例或分布检验；10000次不是普适保证

### 调试技巧

**1. 概率验证工具**
```
模拟测试框架：
- 设定目标概率
- 运行100万次模拟
- 统计实际分布
- 计算与理论偏差
- 生成分布图表
```

**2. 玩家数据监控**

- 实时监控异常获得率
- 设置报警阈值（偏离期望>20%）
- 追踪个体玩家极端情况

**3. A/B测试方法**

- 小流量测试新概率
- 对比组保持原概率
- 观察收入和留存变化
- 至少运行2周

### 法律合规

**注意事项：**

1. 部分国家要求公示概率
2. 虚假宣传可能违法
3. 未成年人保护相关限制
4. 定期审计概率系统

**最佳实践：**

- 建立概率审计机制
- 保留所有概率修改记录
- 定期第三方验证
- 主动公示超出法规要求

记住：概率系统的信任一旦失去，极难挽回。宁可收益少一些，也要保证公平透明。
