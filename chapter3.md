# 第3章：装备与道具系统

## 章节大纲

### 3.1 引言
- 装备系统在游戏中的核心地位
- 本章学习目标

### 3.2 装备稀有度与属性分布
- 3.2.1 稀有度体系设计
- 3.2.2 属性池与权重分配
- 3.2.3 主属性与副属性的数值区间
- 3.2.4 装备评分算法

### 3.3 随机属性生成算法
- 3.3.1 概率分布模型选择
- 3.3.2 高斯分布在属性生成中的应用
- 3.3.3 权重池机制详解
- 3.3.4 伪随机与种子控制

### 3.4 强化系统设计
- 3.4.1 强化成功率曲线
- 3.4.2 保底机制的数学模型
- 3.4.3 材料消耗与经济平衡
- 3.4.4 失败惩罚机制

### 3.5 套装效果数值设计
- 3.5.1 套装激活条件
- 3.5.2 套装加成的数值平衡
- 3.5.3 套装搭配的组合爆炸问题
- 3.5.4 套装与散件的权衡

### 3.6 案例分析
- 3.6.1 暗黑破坏神的词缀系统
- 3.6.2 DNF的强化与增幅系统
- 3.6.3 原神的圣遗物系统

### 3.7 本章小结

### 3.8 常见陷阱与错误

### 3.9 练习题

---

## 3.1 引言

装备系统是大多数RPG和动作游戏的核心系统之一，它不仅影响角色的战斗能力，更是游戏长期追求目标和经济循环的重要支撑。一个设计精良的装备系统能够为玩家提供丰富的成长体验和持续的追求动力，而糟糕的装备设计则会导致游戏快速失去吸引力。

本章将深入探讨装备系统的数值设计原理，包括如何设计合理的稀有度体系、如何通过随机算法生成既公平又有趣的属性、如何设计让玩家又爱又恨的强化系统，以及如何通过套装效果增加装备搭配的策略深度。通过学习本章内容，你将掌握：

1. **装备稀有度的数学模型**：理解不同稀有度之间的数值关系，学会设计合理的属性成长曲线
2. **随机生成算法的选择与实现**：掌握各种概率分布在装备生成中的应用，理解伪随机的重要性
3. **强化系统的经济学原理**：学会平衡风险与收益，设计既有挑战性又不过分惩罚的强化机制
4. **套装系统的组合数学**：理解套装设计中的组合爆炸问题，学会控制系统复杂度

## 3.2 装备稀有度与属性分布

### 3.2.1 稀有度体系设计

装备稀有度是区分装备价值的第一道门槛。常见的稀有度划分包括：白装（普通）、绿装（优秀）、蓝装（稀有）、紫装（史诗）、橙装（传说）、红装（神话）等。每个稀有度之间的数值差距需要精心设计。

**线性增长模型：**
$$P_{rare} = P_{base} \times (1 + k \times rare_{level})$$

其中 $P_{base}$ 是基础属性值，$k$ 是稀有度系数（通常为0.2-0.3），$rare_{level}$ 是稀有度等级（0-5）。

**指数增长模型：**
$$P_{rare} = P_{base} \times \alpha^{rare_{level}}$$

<!-- formula-chart:rarity-growth -->
<figure class="formula-chart" data-formulas="1,2">
  <a class="formula-chart__link" href="assets/formula-charts/chapter3/rarity-growth.svg" target="_blank" rel="noopener" aria-describedby="formula-chart-caption-rarity-growth" aria-label="打开大图：稀有度：固定加一点，还是每档乘一次">
    <img src="assets/formula-charts/chapter3/rarity-growth.svg" alt="线性与指数稀有度成长曲线对比" width="960" height="680" loading="lazy" decoding="async">
  </a>
  <figcaption id="formula-chart-caption-rarity-growth"><span>公式图解</span>Pbase=1%，k=0.5，alpha=1.6；示例只比较成长形状，不代表掉落概率建议。</figcaption>
</figure>

其中 $\alpha$ 是增长因子（通常为1.3-1.5）。指数模型会让高稀有度装备显著强于低稀有度，但需要注意平衡性。

### 3.2.2 属性池与权重分配

装备属性通常分为主属性和副属性。主属性较少但数值较高，副属性种类繁多但数值较低。

```
属性池示例：
主属性池 = {攻击力(40%), 防御力(30%), 生命值(30%)}
副属性池 = {
    暴击率(10%), 暴击伤害(10%), 攻击速度(15%),
    命中率(15%), 闪避率(15%), 抗性(20%), 
    特殊效果(15%)
}
```

权重设计原则：
1. **稀缺性原则**：强力属性权重应该更低
2. **互补性原则**：相关属性权重应该均衡（如暴击率与暴击伤害）
3. **等级相关性**：高等级装备可以解锁更多属性种类

### 3.2.3 主属性与副属性的数值区间

属性数值通常采用区间随机：

$$Value = V_{min} + (V_{max} - V_{min}) \times roll$$

其中 $roll$ 可以是均匀分布 $U(0,1)$ 或其他分布。为了避免极端情况，常用截断正态分布：

$$roll = \max(0, \min(1, \frac{N(\mu, \sigma) - (-3\sigma)}{6\sigma}))$$

<!-- formula-chart:roll-mapping -->
<figure class="formula-chart formula-chart--interactive" data-formulas="3,4">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/roll-mapping.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-roll-mapping" title="交互图表：一个roll怎样变成词条数值；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-roll-mapping"><span>公式图解</span>数值区间取20–80；正态示例mu=1、sigma=0.2，用来暴露原式遗漏mu平移。<a class="formula-chart__open" href="assets/formula-charts/chapter3/roll-mapping.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

### 3.2.4 装备评分算法

装备评分是帮助玩家快速判断装备价值的重要工具：

$$Score = \sum_{i} W_i \times \frac{V_i}{V_{i,max}} \times 100$$

<!-- formula-chart:equipment-score -->
<figure class="formula-chart" data-formulas="5">
  <a class="formula-chart__link" href="assets/formula-charts/chapter3/equipment-score.svg" target="_blank" rel="noopener" aria-describedby="formula-chart-caption-equipment-score" aria-label="打开大图：装备评分先归一，再看每项贡献">
    <img src="assets/formula-charts/chapter3/equipment-score.svg" alt="三项属性归一并加权后的装备评分贡献" width="960" height="680" loading="lazy" decoding="async">
  </a>
  <figcaption id="formula-chart-caption-equipment-score"><span>公式图解</span>示例权重0.5、0.3、0.2，总和为1；实际值分别达到上限的80%、60%、90%。</figcaption>
</figure>

其中 $W_i$ 是属性权重，$V_i$ 是实际属性值，$V_{i,max}$ 是该属性理论最大值。

权重设计需要考虑：
- 不同职业对属性的需求差异
- 当前版本的Meta倾向
- 属性之间的协同效应

## 3.3 随机属性生成算法

装备属性的随机生成是创造游戏深度和重玩价值的关键。好的随机系统既要保证公平性，又要维持一定的不确定性和惊喜感。

### 3.3.1 概率分布模型选择

不同的概率分布适用于不同的场景：

**均匀分布 U(a,b)：**
- 适用场景：基础属性数值生成
- 特点：每个值出现概率相等，简单公平
- 公式：$P(x) = \frac{1}{b-a}$，其中 $x \in [a,b]$

**正态分布 N(μ,σ²)：**
- 适用场景：品质浮动、强化成功率
- 特点：大部分值集中在均值附近，极值罕见
- 公式：$f(x) = \frac{1}{\sigma\sqrt{2\pi}}e^{-\frac{(x-\mu)^2}{2\sigma^2}}$

**Beta分布 Beta(α,β)：**
- 适用场景：百分比属性生成（暴击率、闪避率等）
- 特点：灵活控制分布形状，适合[0,1]区间
- 参数选择：
  - α=β=2：中间高两边低的对称分布
  - α>β：偏向高值
  - α<β：偏向低值

**幂律分布（Power Law）：**
- 适用场景：极稀有装备掉落
- 特点：少数极高值，大量低值
- 公式：$P(x) = cx^{-\alpha}$，其中α通常在2-3之间

### 3.3.2 高斯分布在属性生成中的应用

高斯分布（正态分布）是最常用的分布之一。在装备生成中的典型应用：

**品质系数生成：**
$$Q = \max(0.5, \min(1.5, \mu + \sigma \times Z))$$

<!-- formula-chart:quality-clamp -->
<figure class="formula-chart" data-formulas="6">
  <a class="formula-chart__link" href="assets/formula-charts/chapter3/quality-clamp.svg" target="_blank" rel="noopener" aria-describedby="formula-chart-caption-quality-clamp" aria-label="打开大图：正态品质被钳在0.5到1.5之间">
    <img src="assets/formula-charts/chapter3/quality-clamp.svg" alt="正态品质变量经过上下限钳制后的映射" width="960" height="680" loading="lazy" decoding="async">
  </a>
  <figcaption id="formula-chart-caption-quality-clamp"><span>公式图解</span>mu=1、sigma=0.25；横轴Z从−3到3，纵轴是最终品质Q。</figcaption>
</figure>

其中Z是标准正态分布随机数，μ=1.0，σ=0.15。这确保品质系数在[0.5, 1.5]之间，大部分集中在1.0附近。

**多属性生成的相关性：**
使用多元正态分布可以创建属性间的相关性：

$$\begin{pmatrix} ATK \\ DEF \end{pmatrix} \sim N\left(\begin{pmatrix} \mu_{ATK} \\ \mu_{DEF} \end{pmatrix}, \begin{pmatrix} \sigma_{ATK}^2 & \rho\sigma_{ATK}\sigma_{DEF} \\ \rho\sigma_{ATK}\sigma_{DEF} & \sigma_{DEF}^2 \end{pmatrix}\right)$$

<!-- formula-chart:attribute-correlation -->
<figure class="formula-chart" data-formulas="7">
  <a class="formula-chart__link" href="assets/formula-charts/chapter3/attribute-correlation.svg" target="_blank" rel="noopener" aria-describedby="formula-chart-caption-attribute-correlation" aria-label="打开大图：rho决定攻击和防御是同涨还是互补">
    <img src="assets/formula-charts/chapter3/attribute-correlation.svg" alt="负相关、无相关和正相关的攻击防御关系示意" width="960" height="680" loading="lazy" decoding="async">
  </a>
  <figcaption id="formula-chart-caption-attribute-correlation"><span>公式图解</span>三块面板只改变rho；中心与波动保持一致，线表示条件均值方向。</figcaption>
</figure>

其中ρ是相关系数，负值表示攻防互斥，正值表示同时增强。

### 3.3.3 权重池机制详解

权重池是控制稀有属性出现概率的重要工具：

**基础权重池算法：**
1. 定义属性权重表：$W = \{w_1, w_2, ..., w_n\}$
2. 计算累积权重：$C_i = \sum_{j=1}^{i} w_j$
3. 生成随机数：$r = U(0, C_n)$
4. 二分查找确定属性：找到最小的i使得 $C_i \geq r$

**动态权重调整：**
- **保底递增**：每次未出现稀有属性，其权重增加δ
- **冷却机制**：某属性出现后，短期内权重降低
- **组合限制**：某些属性组合出现后，调整相关权重

**分层权重池：**
```
第一层：确定属性类别（攻击类30%、防御类30%、功能类40%）
第二层：确定具体属性
    攻击类：{物攻40%、法攻40%、真伤20%}
    防御类：{物防45%、法防45%、生命10%}
    功能类：{速度30%、暴击25%、回复25%、特殊20%}
```

### 3.3.4 伪随机与种子控制

真随机可能导致极端情况（如连续100次不出稀有），伪随机可以改善玩家体验：

**PRD（Pseudo Random Distribution）算法：**
初始概率P₀较低，每次失败后概率增加：
$$P_n = P_0 + n \times C$$

其中C是递增常数，当成功后重置为P₀。期望概率E[P]的C值计算：
$$C \approx \frac{E[P]^2}{1 + E[P]}$$

<!-- formula-chart:prd-probability -->
<figure class="formula-chart formula-chart--interactive" data-formulas="8,9">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/prd-probability.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-prd-probability" title="交互图表：PRD把连续未中变成逐次加码；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-prd-probability"><span>公式图解</span>P0=5%，目标E[P]=5%，由公式9得到C约0.238个百分点；同时显示原式超过100%的区间。<a class="formula-chart__open" href="assets/formula-charts/chapter3/prd-probability.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**种子控制的应用：**
1. **可重现性**：使用固定种子生成的装备属性相同，便于调试
2. **防作弊**：服务器端使用种子生成，客户端无法篡改
3. **个性化**：基于玩家ID生成个人种子，创造独特体验

## 3.4 强化系统设计

强化系统是装备系统的重要组成部分，它为玩家提供了装备成长的途径，同时也是重要的资源消耗点。优秀的强化系统需要在风险与收益之间找到平衡，既要让玩家感受到成长的喜悦，又要维持长期的追求目标。

### 3.4.1 强化成功率曲线

强化成功率通常随强化等级递减，常见的设计模型包括：

**线性递减模型：**
$$P(n) = P_0 - k \times n$$

其中 $P_0$ 是初始成功率（通常90%-100%），$k$ 是递减系数，$n$ 是当前强化等级。这种模型简单直观，但后期成功率下降过快，容易让玩家失去信心。

**指数递减模型：**
$$P(n) = P_{min} + (P_{max} - P_{min}) \times e^{-\lambda n}$$

其中 $P_{min}$ 是最低成功率下限（如5%），$P_{max}$ 是最高成功率（100%），$\lambda$ 控制衰减速度。指数模型前期下降快，后期趋于平稳，适合想要控制强化上限的设计。

**分段函数模型（最常用）：**
$$P(n) = \begin{cases}
100\%, & n \leq 3 \\
100\% - 10\% \times (n-3), & 4 \leq n \leq 7 \\
60\% - 5\% \times (n-7), & 8 \leq n \leq 12 \\
40\% - 2\% \times (n-12), & 13 \leq n \leq 15 \\
\max(10\%, 34\% - 3\% \times (n-15)), & n > 15
\end{cases}$$

<!-- formula-chart:enhancement-curves -->
<figure class="formula-chart formula-chart--interactive" data-formulas="10,11,12">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/enhancement-curves.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-enhancement-curves" title="交互图表：三种强化曲线：重点看+12到+13；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-enhancement-curves"><span>公式图解</span>线性P0=100%、k=5%；指数Pmin=10%、lambda=0.18；分段严格按正文原式。<a class="formula-chart__open" href="assets/formula-charts/chapter3/enhancement-curves.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

分段模型的优势在于可以精确控制每个阶段的体验：
- **新手友好期（+1到+3）**：100%成功率，让玩家熟悉系统
- **风险递增期（+4到+7）**：开始出现失败可能，培养风险意识
- **主流强化期（+8到+12）**：大部分玩家的目标区间
- **高端追求期（+13到+15）**：给核心玩家的挑战
- **极限突破期（+16以上）**：顶级玩家的炫耀资本

<!-- formula-simulator:curve-tuning-lab -->
<figure class="curve-tuning-lab" data-mode="enhancement">
  <div class="curve-tuning-lab__viewport">
    <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/shared/curve-tuning-lab.html#enhancement" title="交互模拟：强化与保底参数调优实验室" loading="lazy"></iframe>
  </div>
  <figcaption><span>交互实验</span>拖动衰减、概率下限、软保底与硬保底，实时查看期望、分位数和成本。<a href="assets/formula-charts/shared/curve-tuning-lab.html#enhancement" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>

### 3.4.2 保底机制的数学模型

保底机制是缓解玩家挫败感的重要设计，它在维持随机性的同时提供了可预期的上限：

**垫子系统（失败累积）：**
每次失败增加下次成功率：
$$P_{actual}(n, f) = \min(100\%, P_{base}(n) + \Delta P \times f)$$

其中 $f$ 是连续失败次数，$\Delta P$ 是每次失败的概率增量（通常2%-5%）。

**期望值计算：**
设基础成功率为p，失败增加概率为δ，则期望尝试次数E：
$$E = \sum_{k=1}^{\infty} k \times P(\text{第k次成功})$$

对于有保底的系统，当失败n次后必定成功：
$$E = \sum_{k=1}^{n} k \times p \times (1-p)^{k-1} + n \times (1-p)^n$$

简化后：
$$E \approx \frac{1}{p} - \frac{\delta}{2p^2}$$

<!-- formula-chart:pity-expectation -->
<figure class="formula-chart formula-chart--interactive" data-formulas="13,14,15,16">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/pity-expectation.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-pity-expectation" title="交互图表：保底要同时看概率、分布和期望；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-pity-expectation"><span>公式图解</span>基础成功率10%，每败+3个百分点，最多20次；精确结果由逐次首次成功分布计算。<a class="formula-chart__open" href="assets/formula-charts/chapter3/pity-expectation.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**材料保护机制：**
- **保护符系统**：失败时装备不降级，消耗保护符
  - 获取难度与强化等级匹配
  - 使用决策增加游戏深度
- **祝福值系统**：失败累积祝福值，达到阈值必定成功
  - 祝福值计算：$B_{add} = \lceil 100 \times (1-P(n)) \rceil$
  - 触发阈值：通常设为300-500祝福值
- **安全强化**：消耗更多材料但保证成功
  - 材料消耗倍率：$M_{safe} = \frac{1}{P(n)} \times 1.2$（额外20%惩罚）

### 3.4.3 材料消耗与经济平衡

强化材料的消耗需要精心设计以维持经济平衡：

**基础消耗模型：**
$$Cost(n) = C_{base} \times (1 + \alpha)^n$$

其中 $C_{base}$ 是基础消耗，$\alpha$ 是增长率（通常0.3-0.5）。

**多货币体系设计：**
- **金币消耗**：$Gold(n) = 1000 \times n^{1.5}$
  - 作为基础货币，消耗量大但获取容易
- **强化石消耗**：$Stone(n) = \max(1, \lfloor n/3 \rfloor)$
  - 核心材料，通过日常活动稳定产出
- **保护符消耗**（可选）：
  $$Protect(n) = \begin{cases} 
  0, & n \leq 10 \\
  1, & 11 \leq n \leq 15 \\
  2, & n > 15 
  \end{cases}$$

- 稀有材料，主要通过充值或活动获取

<!-- formula-chart:upgrade-cost -->
<figure class="formula-chart" data-formulas="17,18">
  <a class="formula-chart__link" href="assets/formula-charts/chapter3/upgrade-cost.svg" target="_blank" rel="noopener" aria-describedby="formula-chart-caption-upgrade-cost" aria-label="打开大图：单次成本上升，保护符还会跳档">
    <img src="assets/formula-charts/chapter3/upgrade-cost.svg" alt="强化等级的指数成本与保护符阶梯" width="960" height="680" loading="lazy" decoding="async">
  </a>
  <figcaption id="formula-chart-caption-upgrade-cost"><span>公式图解</span>Cbase=100、alpha=30%；保护符严格按正文0/1/2张规则。</figcaption>
</figure>

**经济循环考虑：**
1. **产出速度**：玩家每日获得材料的期望值
   - 日常任务：提供基础材料的70%
   - 活动副本：提供20%的材料
   - 商城/活动：提供10%的补充
   
2. **消耗预期**：达到目标强化等级的期望消耗
   $$E[TotalCost] = \sum_{i=1}^{target} E[Attempts_i] \times Cost(i)$$
   
3. **时间成本**：
   $$T = \frac{E[TotalCost]}{DailyIncome} \times (1 + \text{失败重试系数})$$

合理的时间成本设计：
   - +10需要7-10天
   - +12需要20-30天
   - +15需要60-90天

<!-- formula-chart:total-cost-time -->
<figure class="formula-chart formula-chart--interactive" data-formulas="19,20">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/total-cost-time.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-total-cost-time" title="交互图表：从逐级尝试次数算到养成天数；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-total-cost-time"><span>公式图解</span>教学示例把所有资源先折成同一价值单位；日产出=1000价值点，不再额外乘失败重试。<a class="formula-chart__open" href="assets/formula-charts/chapter3/total-cost-time.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

### 3.4.4 失败惩罚机制

失败惩罚增加了强化的风险和策略性，让高强化成为真正的成就：

**降级机制：**
$$Level_{new} = \begin{cases}
Level_{old}, & \text{if } Level_{old} \leq SafeLevel \\
Level_{old} - 1, & \text{if } P_{downgrade} \text{ triggered} \\
Level_{old}, & \text{otherwise}
\end{cases}$$

<!-- formula-chart:failure-penalty -->
<figure class="formula-chart formula-chart--interactive" data-formulas="21">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/failure-penalty.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-failure-penalty" title="交互图表：失败后去哪：安全、不变或降一级；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-failure-penalty"><span>公式图解</span>SafeLevel=10；11级以上按正文30%/40%/50%降级示例展示期望新等级。<a class="formula-chart__open" href="assets/formula-charts/chapter3/failure-penalty.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

降级概率设计：
- 11-12级：30%降级概率
- 13-14级：40%降级概率
- 15级以上：50%降级概率

**装备破坏机制（高风险高收益）：**
- 15级以上强化失败有破坏风险
- 破坏概率：$P_{destroy}(n) = \min(30\%, 2\% \times (n-14))$
- 破坏补偿：
  - 返还30%-50%的强化材料
  - 给予"残骸"道具，可用于兑换其他物品
  - 记录在成就系统中，"破坏N件装备"也是一种另类成就

**心理学考虑：**
- **损失厌恶**：玩家对损失的敏感度是收益的2-2.5倍
  - 设计建议：失败时给予小额补偿（如强化经验值）
  
- **沉没成本谬误**：已投入的资源会促使玩家继续尝试
  - 利用：显示"已投入材料总值"
  - 平衡：设置每日强化次数上限，防止上头
  
- **后悔理论**：提供"反悔"机制
  - 强化还原券：可将装备还原到强化前并返还80%材料
  - 强化保险：事先购买，失败时获得补偿

## 3.5 套装效果数值设计

套装系统是装备系统的高级玩法，通过收集特定装备组合获得额外加成。良好的套装设计能极大增加游戏的策略深度和收集乐趣，但也容易出现平衡性问题和选择困境。

### 3.5.1 套装激活条件

套装激活条件的设计直接影响玩家的装备选择策略：

**阶梯式激活：**
最常见的套装激活方式，不同件数激活不同效果：
- 2件套：基础加成（如攻击力+15%）
- 4件套：进阶加成（如暴击率+20%）
- 6件套：终极效果（如特殊技能或光环）

**激活函数设计：**
$$Bonus(n) = \begin{cases}
0, & n < n_{min} \\
B_1, & n = 2 \\
B_1 + B_2, & n = 4 \\
B_1 + B_2 + B_3, & n = 6
\end{cases}$$

<!-- formula-chart:set-activation -->
<figure class="formula-chart formula-chart--interactive" data-formulas="22">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/set-activation.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-set-activation" title="交互图表：套装公式只写了2、4、6件，其他件数没有答案；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-set-activation"><span>公式图解</span>示例B1=15、B2=20、B3=30；3件、5件和6件以上按原式标为未定义。<a class="formula-chart__open" href="assets/formula-charts/chapter3/set-activation.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

其中 $n$ 是装备件数，$B_i$ 是各阶段加成。

**灵活激活机制：**
- **任意组合**：8件套装中任意4件激活效果
  - 优点：给玩家更多选择自由度
  - 缺点：平衡性难以控制
  
- **核心件要求**：必须包含特定核心装备
  - 如：必须装备"龙鳞胸甲"才能激活龙套装效果
  - 用于控制套装获取难度

- **职业限定**：特定职业才能激活套装效果
  - 增加职业特色
  - 简化平衡调整

### 3.5.2 套装加成的数值平衡

套装效果需要在"值得追求"和"不能过强"之间找到平衡点：

**套装收益率计算：**
$$R_{set} = \frac{P_{set} - P_{individual}}{P_{individual}} \times 100\%$$

<!-- formula-chart:set-roi -->
<figure class="formula-chart formula-chart--interactive" data-formulas="23">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/set-roi.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-set-roi" title="交互图表：套装收益率把两套Build放到同一把尺子；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-set-roi"><span>公式图解</span>散件强度固定100；套装强度80–170。正文随后给出的品质判定在1.20–1.25倍区间会重叠。<a class="formula-chart__open" href="assets/formula-charts/chapter3/set-roi.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

其中 $P_{set}$ 是套装总属性，$P_{individual}$ 是散件最优组合属性。

**建议收益率：**
- 2件套：10%-15%额外收益
- 4件套：25%-35%额外收益
- 6件套：45%-60%额外收益

**套装强度模型：**
$$Power_{total} = \sum_{i} P_{base,i} + \sum_{j} Bonus_j \times f(synergy)$$

其中 $f(synergy)$ 是协同系数，考虑套装内部属性的协同效应：
$$f(synergy) = 1 + 0.1 \times \text{匹配属性数}$$

<!-- formula-chart:set-power-synergy -->
<figure class="formula-chart" data-formulas="24,25">
  <a class="formula-chart__link" href="assets/formula-charts/chapter3/set-power-synergy.svg" target="_blank" rel="noopener" aria-describedby="formula-chart-caption-set-power-synergy" aria-label="打开大图：匹配属性越多，同一套装奖励越值钱">
    <img src="assets/formula-charts/chapter3/set-power-synergy.svg" alt="套装总强度和协同系数的共同作用" width="960" height="680" loading="lazy" decoding="async">
  </a>
  <figcaption id="formula-chart-caption-set-power-synergy"><span>公式图解</span>基础属性总和=100，套装奖励=40；匹配属性数0–5。</figcaption>
</figure>

**平衡性控制原则：**
1. **机会成本考虑**：套装收益要超过放弃散件的损失
2. **获取难度匹配**：越难获取的套装，收益应该越高
3. **版本更迭考虑**：新套装不应完全碾压旧套装

### 3.5.3 套装搭配的组合爆炸问题

当游戏中存在多个套装时，可能的组合数会急剧增长：

**组合数计算：**
假设有 $m$ 个套装，每个套装有 $n$ 件装备，装备栏位有 $k$ 个：
$$C_{total} = \sum_{i_1+i_2+...+i_m \leq k} \prod_{j=1}^{m} C(n_j, i_j)$$

**控制策略：**

1. **互斥设计**：某些套装效果互相排斥
   ```
   if (套装A激活 && 套装B激活) {
       只保留效果更强的一个
   }
   ```

2. **栏位限制**：不同套装占用不同栏位
   - 防具套装：头、胸、腿、鞋（4件）
   - 饰品套装：项链、戒指×2（3件）
   - 武器套装：主手、副手（2件）

3. **主副套装系统**：
   - 主套装：提供核心效果（限1个）
   - 副套装：提供辅助加成（可多个）
   
   效果计算：
   $$Effect_{total} = Effect_{main} + \sum Effect_{sub_i} \times 0.5$$

<!-- formula-chart:combination-explosion -->
<figure class="formula-chart formula-chart--interactive" data-formulas="26,27">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/combination-explosion.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-combination-explosion" title="交互图表：组合数会爆炸，副套装效果却只算一半；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-combination-explosion"><span>公式图解</span>每套4件、6个栏位；对比2–5套。组合式的&lt;=6包含未装满栏位的情况。<a class="formula-chart__open" href="assets/formula-charts/chapter3/combination-explosion.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

### 3.5.4 套装与散件的权衡

创造有意义的选择是游戏设计的核心，套装vs散件就是典型案例：

**散件优势设计：**
- **属性定制**：可以针对性堆叠特定属性
- **品质优势**：高品质散件可能优于低品质套装
- **过渡方案**：在凑齐套装前的最优选择

**套装优势设计：**
- **属性协同**：套装内属性相互增幅
- **独特效果**：只有套装才能提供的特殊技能
- **视觉统一**：外观上的协调性和辨识度

**数值对比模型：**
设散件平均品质为 $Q_{individual}$，套装平均品质为 $Q_{set}$：

当 $Q_{individual} > Q_{set} \times 1.2$ 时，散件可能更优
当 $Q_{set} > Q_{individual} \times 0.8$ 时，套装明显更优

**混搭策略：**
最优配装往往是套装+散件的组合：
- 4件套 + 2件高品质散件
- 2+2+2 多个小套装组合
- 套装+专属武器的搭配

平衡公式：
$$Score_{mixed} = \alpha \times Score_{set} + (1-\alpha) \times Score_{individual}$$

<!-- formula-chart:mixed-build -->
<figure class="formula-chart" data-formulas="28">
  <a class="formula-chart__link" href="assets/formula-charts/chapter3/mixed-build.svg" target="_blank" rel="noopener" aria-describedby="formula-chart-caption-mixed-build" aria-label="打开大图：alpha是一只从散件滑向套装的旋钮">
    <img src="assets/formula-charts/chapter3/mixed-build.svg" alt="套装权重变化时混搭评分的线性变化" width="960" height="680" loading="lazy" decoding="async">
  </a>
  <figcaption id="formula-chart-caption-mixed-build"><span>公式图解</span>套装分120、散件分100；alpha从0到1。</figcaption>
</figure>

其中 $\alpha$ 是套装权重（通常0.6-0.7）。

## 3.6 案例分析

### 3.6.1 暗黑破坏神的词缀系统

暗黑破坏神系列的词缀系统是ARPG装备设计的教科书级范例。从D2的符文之语到D3的传奇特效，再到D4的词缀强度系统，每一代都在装备深度上进行创新。

**词缀池设计理念：**

暗黑破坏神采用前缀+后缀的组合系统：
- **前缀（Prefix）**：主要提供攻击性属性
  - 伤害加成：+15-20%物理伤害
  - 元素伤害：+10-15%火焰/冰霜/闪电伤害
  - 攻击速度：+5-7%攻击速度
  
- **后缀（Suffix）**：主要提供防御性和功能性属性
  - 抗性：+20-30全抗性
  - 生命：+10-15%最大生命值
  - 资源：+8-12最大能量/法力

**词缀等级系统（ilvl）：**
$$AffixLevel = \max(DropLevel - 5, ItemLevel \times 0.75)$$

物品等级决定了可能出现的词缀池：
- ilvl 1-20：基础词缀（T6-T5）
- ilvl 21-40：进阶词缀（T4-T3）
- ilvl 41-60：高级词缀（T2-T1）
- ilvl 61+：究极词缀（T0）

**词缀权重算法：**

暗黑3的词缀生成采用加权随机，但有智能调整：
```
智能掉落权重调整：
if (玩家职业 == "野蛮人") {
    力量词缀权重 *= 10
    智力词缀权重 *= 0.1
}
```

实际权重计算：
$$W_{actual} = W_{base} \times f_{class} \times f_{smart} \times f_{difficulty}$$

<!-- formula-chart:affix-level-weight -->
<figure class="formula-chart formula-chart--interactive" data-formulas="29,30">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/affix-level-weight.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-affix-level-weight" title="交互图表：先决定能进池，再决定抽中权重；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-affix-level-weight"><span>公式图解</span>左图固定ItemLevel=60；右图Wbase=10，分别展示职业乘区0.1、1、10。<a class="formula-chart__open" href="assets/formula-charts/chapter3/affix-level-weight.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

其中：
- $f_{class}$：职业相关性系数（0.1-10）
- $f_{smart}$：智能掉落系数（根据玩家当前装备调整）
- $f_{difficulty}$：难度系数（折磨难度下稀有词缀权重提升）

**传奇特效设计：**

传奇装备的核心在于改变游戏规则的特效：

1. **数值放大型**：
   - "该技能伤害提高450-600%"
   - 设计原则：让冷门技能变得可用
   
2. **机制改变型**：
   - "将该技能从近战改为远程投射"
   - 设计原则：创造全新的玩法体验
   
3. **条件触发型**：
   - "当生命值低于30%时，所有技能冷却时间减少50%"
   - 风险收益平衡：高风险带来高收益

**词缀协同效应：**

优秀的词缀组合能产生1+1>2的效果：
- **暴击流**：暴击率 + 暴击伤害 + 暴击回复
- **元素流**：元素伤害 + 元素穿透 + 元素爆炸几率
- **坦克流**：格挡率 + 格挡回复 + 荆棘伤害

协同系数计算：
$$Synergy = 1 + \sum_{i,j} S_{ij} \times \min(1, \frac{V_i}{V_{i,ref}} \times \frac{V_j}{V_{j,ref}})$$

<!-- formula-chart:affix-synergy -->
<figure class="formula-chart formula-chart--interactive" data-formulas="31">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/affix-synergy.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-affix-synergy" title="交互图表：协同矩阵要避免把同一对算两遍；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-affix-synergy"><span>公式图解</span>矩阵按对称值展示；实际求和应只取i&lt;j或将非对角项除以2。<a class="formula-chart__open" href="assets/formula-charts/chapter3/affix-synergy.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

其中 $S_{ij}$ 是词缀i和j的协同系数矩阵。

### 3.6.2 DNF的强化与增幅系统

DNF（地下城与勇士）的强化系统是韩式网游的典型代表，其特点是高风险高收益，充满赌博性但又有各种保护机制。

**基础强化系统：**

DNF的强化分为普通强化和增幅两种路线：

**普通强化（1-31）：**
- +1~+3：100%成功率
- +4~+7：成功率递减，失败不掉级
- +8~+10：失败掉1级
- +11~+15：失败归零
- +16以上：失败装备破碎

成功率公式：
$$P(n) = \begin{cases}
100\%, & n \leq 3 \\
95\% - 5\% \times (n-3), & 4 \leq n \leq 10 \\
50\% \times 0.8^{n-10}, & 11 \leq n \leq 15 \\
10\% \times 0.7^{n-15}, & n > 15
\end{cases}$$

**增幅系统（异次元属性）：**

增幅不仅提升基础属性，还额外增加异次元属性（力量/智力/体力/精神）：

$$Stat_{dimensional} = Base \times (1 + 0.15 \times n) + Bonus(n)$$

其中：
$$Bonus(n) = \begin{cases}
0, & n \leq 3 \\
20 \times (n-3), & 4 \leq n \leq 7 \\
100 + 35 \times (n-7), & 8 \leq n \leq 11 \\
250 + 50 \times (n-11), & n > 11
\end{cases}$$

**强化保护机制：**

1. **强化保护券**：
   - 失败时装备不掉级/破碎
   - 获取途径：活动、商城（约￥10-20/张）
   - 使用策略：通常+10以上使用

2. **装备继承系统**：
   - 可将强化等级转移到新装备
   - 继承成功率：$P_{inherit} = 100\% - 5\% \times |Level_{new} - Level_{old}|$
   - 材料消耗：金币 + 继承器（稀有道具）

**经济模型分析：**

强化的期望成本计算（以+12为例）：
- 基础成功率：8%
- 期望尝试次数：12.5次
- 每次材料成本：
  - 金币：100万
  - 材料：下级元素结晶×100
  - 保护券（可选）：1张

总期望成本：
$$Cost_{expected} = 12.5 \times (100万金币 + 100结晶) + 保护券成本$$

<!-- formula-chart:dnf-enhancement -->
<figure class="formula-chart formula-chart--interactive" data-formulas="32,33,34,35">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/dnf-enhancement.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-dnf-enhancement" title="交互图表：DNF示例同时混合概率、属性和多种成本；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-dnf-enhancement"><span>公式图解</span>严格按正文教学式；成本保留金币、结晶、保护券三种单位，不强行相加。<a class="formula-chart__open" href="assets/formula-charts/chapter3/dnf-enhancement.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

实际价值转换（以2024年国服物价）：
- 100万金币 ≈ ￥1
- 100结晶 ≈ ￥2
- 保护券 ≈ ￥15

+12期望成本 ≈ ￥37.5 + 保护券额外成本

### 3.6.3 原神的圣遗物系统

原神的圣遗物系统是近年来最成功的装备系统设计之一，它巧妙地平衡了随机性、养成深度和商业化需求。

**圣遗物基础结构：**

每个圣遗物包含：
- 1个主属性（Main Stat）
- 3-4个副属性（Sub Stats）
- 所属套装
- 星级（1-5星）

**主属性概率分布：**

不同部位的主属性池不同：
```
时之沙：生命%(26.68%) / 攻击%(26.66%) / 防御%(26.66%) / 元素充能(10%) / 元素精通(10%)
空之杯：生命%(19.25%) / 攻击%(19.25%) / 防御%(19%) / 元素伤害(5%) / 物伤(5%) / 元素精通(2.5%)
理之冠：生命%(22%) / 攻击%(22%) / 防御%(22%) / 暴击率(10%) / 暴击伤害(10%) / 治疗(10%) / 元素精通(4%)
```

**副属性生成机制：**

1. **初始副属性数量**：
   - 5星圣遗物：80%概率4条，20%概率3条

2. **副属性数值档位**：
   每个副属性有4个可能的数值档位，概率均等：
   - 暴击率：2.7% / 3.1% / 3.5% / 3.9%
   - 暴击伤害：5.4% / 6.2% / 7.0% / 7.8%
   - 攻击力%：4.1% / 4.7% / 5.3% / 5.8%

**有效词条理论：**

玩家社区发展出"有效词条"概念来评价圣遗物：
$$Score = \sum_{i} \frac{V_i}{V_{max,i}} \times W_i \times 100$$

<!-- formula-chart:artifact-score -->
<figure class="formula-chart formula-chart--interactive" data-formulas="36">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/artifact-score.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-artifact-score" title="交互图表：圣遗物评分和毕业概率是两条不同的链；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-artifact-score"><span>公式图解</span>示例四项权重和为1；毕业漏斗按10%×2%×30%=0.06%，约1667次。<a class="formula-chart__open" href="assets/formula-charts/chapter3/artifact-score.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**期望值计算：**

获得一个"毕业"圣遗物（30+词条分）的概率极低：
- 正确主属性：约10%（暴击头）
- 初始4有效副属性：约2%
- 强化结果理想：约30%
- 总概率：约0.06%

期望刷取次数：约1600次，需要约170天的自然树脂。

## 3.7 本章小结

装备与道具系统是游戏数值设计中最复杂也最重要的模块之一。通过本章的学习，我们掌握了以下核心概念和方法：

### 核心概念回顾

1. **稀有度体系设计**：
   - 线性vs指数增长模型的选择
   - 稀有度之间的数值差距控制（建议20%-50%递增）
   - 属性池权重分配的原则

2. **随机生成算法**：
   - 不同概率分布的适用场景（均匀、正态、Beta、幂律）
   - 伪随机（PRD）改善玩家体验
   - 权重池机制的实现与优化

3. **强化系统平衡**：
   - 成功率曲线设计（分段函数最灵活）
   - 保底机制的数学模型
   - 失败惩罚与心理学考虑

4. **套装效果设计**：
   - 阶梯式激活带来的策略深度
   - 套装vs散件的权衡设计
   - 组合爆炸问题的控制方法

### 关键公式汇总

**装备评分算法：**
$$Score = \sum_{i} W_i \times \frac{V_i}{V_{i,max}} \times 100$$

**PRD概率递增：**
$$P_n = P_0 + n \times C, \quad C \approx \frac{E[P]^2}{1 + E[P]}$$

**强化期望成本：**
$$E[Cost] = \sum_{i=1}^{target} E[Attempts_i] \times Cost(i)$$

**套装收益率：**
$$R_{set} = \frac{P_{set} - P_{individual}}{P_{individual}} \times 100\%$$

<!-- formula-chart:chapter-summary -->
<figure class="formula-chart" data-formulas="37,38,39,40">
  <a class="formula-chart__link" href="assets/formula-charts/chapter3/chapter-summary.svg" target="_blank" rel="noopener" aria-describedby="formula-chart-caption-chapter-summary" aria-label="打开大图：四条总公式是一张装备系统地图">
    <img src="assets/formula-charts/chapter3/chapter-summary.svg" alt="评分、随机、成本和套装收益四个环节的关系图" width="960" height="680" loading="lazy" decoding="async">
  </a>
  <figcaption id="formula-chart-caption-chapter-summary"><span>公式图解</span>四条公式重复本章核心框架，不重复虚构新参数曲线。</figcaption>
</figure>

### 设计原则总结

1. **层次性**：通过稀有度、强化等级、套装效果创造多层次追求
2. **随机性与确定性平衡**：既要有惊喜，也要有保底
3. **风险收益匹配**：高风险操作应该带来相应的高收益
4. **长期目标设置**：通过极低概率的完美装备维持长期追求

### 与其他系统的联动

装备系统不是孤立的，它与游戏的其他系统紧密相连：
- **经济系统**：装备是主要的货币消耗点
- **战斗系统**：装备属性直接影响战斗数值
- **社交系统**：装备展示是社交炫耀的重要内容
- **付费系统**：装备相关的付费点设计

## 3.8 常见陷阱与错误

在装备系统设计中，以下是最容易犯的错误和对应的解决方案：

### 1. 装备膨胀（Power Creep）

**问题表现**：
- 新版本装备完全碾压旧版本
- 数值指数级增长失控
- 老玩家积累的装备快速贬值

**解决方案**：
- 采用"横向发展"而非纯粹纵向提升
- 新装备提供新机制而非单纯数值提升
- 设置数值上限（如暴击率100%上限）
- 定期进行数值压缩（如魔兽世界的属性压缩）

### 2. 毕业过快

**问题表现**：
- 玩家1-2个月就获得完美装备
- 失去继续游戏的动力
- 日活和留存快速下降

**解决方案**：
- 设置多个追求维度（主属性、副属性、套装、外观）
- 引入赛季机制，定期重置
- 逐步开放装备系统（如等级上限逐步提升）
- 设计"永远差一点"的机制（如原神的圣遗物）

### 3. 无效属性过多

**问题表现**：
- 大量属性对特定职业/构建无用
- 玩家获得装备后失望感强
- 有效装备获取效率极低

**解决方案**：
- 智能掉落系统（根据职业调整权重）
- 属性重铸/洗练系统
- 减少纯粹的"废属性"
- 每个属性都有基础价值

### 4. 强化系统过于惩罚

**问题表现**：
- 高强化失败导致装备损毁
- 玩家因损失过大而流失
- 负面情绪积累导致口碑下降

**解决方案**：
- 提供多种保护机制
- 失败给予部分补偿
- 设置安全强化选项（消耗更多但必定成功）
- 心理安慰设计（失败累积幸运值）

### 5. 套装强制性过强

**问题表现**：
- 不穿套装就无法正常游戏
- 装备选择单一化
- 获取套装前游戏体验极差

**解决方案**：
- 套装提供25-35%额外收益（而非200%）
- 2件套、4件套递进设计
- 散件也有独特优势
- 过渡期装备设计合理

### 6. 随机性失控

**问题表现**：
- 极端欧皇和非酋差距过大
- 部分玩家永远无法获得想要的装备
- 随机导致的不公平感强烈

**解决方案**：
- 伪随机取代真随机
- 多层保底机制
- 可交易/可赠送设计
- 碎片合成系统

### 7. 评分系统误导

**问题表现**：
- 装备评分高但实际效果差
- 玩家过度依赖评分
- 不同职业/构建评分标准不同

**解决方案**：
- 分职业/构建的评分系统
- 显示详细属性而非只显示总分
- 教育玩家理解评分原理
- 提供模拟测试功能

### 8. 经济失衡

**问题表现**：
- 强化材料产出过多或过少
- 工作室/脚本破坏经济
- 货币贬值或通货紧缩

**解决方案**：
- 动态调整产出率
- 绑定机制限制交易
- 多种货币分散风险
- 定期经济数据分析和调整

## 3.9 练习题

### 基础题（理解概念）

**练习3.1：稀有度数值设计**
设计一个5级稀有度系统（白、绿、蓝、紫、橙），基础攻击力为100。如果采用线性模型，每级提升25%；如果采用指数模型，增长因子为1.4。计算两种模型下各稀有度的攻击力，并分析优劣。

<details>
<summary>参考答案</summary>

线性模型：$P = 100 \times (1 + 0.25 \times n)$
- 白(n=0)：100
- 绿(n=1)：125
- 蓝(n=2)：150
- 紫(n=3)：175
- 橙(n=4)：200

指数模型：$P = 100 \times 1.4^n$
- 白(n=0)：100
- 绿(n=1)：140
- 蓝(n=2)：196
- 紫(n=3)：274
- 橙(n=4)：384

分析：线性模型差距均匀，适合PVP游戏；指数模型后期差距大，适合PVE游戏，能给玩家更强的成长感。
</details>

**练习3.2：权重池计算**
一个装备有4种可能的副属性：攻击(权重40)、防御(权重30)、暴击(权重20)、速度(权重10)。计算获得暴击属性的概率，以及连续3次都不出暴击的概率。

<details>
<summary>参考答案</summary>

总权重 = 40 + 30 + 20 + 10 = 100

获得暴击的概率 = 20/100 = 20%

不出暴击的概率 = 80%

连续3次不出暴击 = 0.8³ = 0.512 = 51.2%

这说明即使暴击率有20%，也有超过一半的概率连续3次不出，需要考虑保底机制。
</details>

**练习3.3：强化期望计算**
某装备强化成功率为30%，每次尝试消耗100金币。如果失败后下次成功率增加10%（最高100%），计算强化成功的期望尝试次数和期望花费。

<details>
<summary>参考答案</summary>

概率序列：30%, 40%, 50%, 60%, 70%, 80%, 90%, 100%

成功概率计算：
- 第1次成功：0.3
- 第2次成功：0.7 × 0.4 = 0.28
- 第3次成功：0.7 × 0.6 × 0.5 = 0.21
- 第4次成功：0.7 × 0.6 × 0.5 × 0.6 = 0.126
- 第5次成功：0.7 × 0.6 × 0.5 × 0.4 × 0.7 = 0.0588
- 第6次成功：0.7 × 0.6 × 0.5 × 0.4 × 0.3 × 0.8 = 0.02016
- 第7次成功：0.7 × 0.6 × 0.5 × 0.4 × 0.3 × 0.2 × 0.9 = 0.00378
- 第8次成功：0.7 × 0.6 × 0.5 × 0.4 × 0.3 × 0.2 × 0.1 × 1.0 = 0.00042

期望次数 = 1×0.3 + 2×0.28 + 3×0.21 + 4×0.126 + 5×0.0588 + 6×0.02016 + 7×0.00378 + 8×0.00042
≈ 0.3 + 0.56 + 0.63 + 0.504 + 0.294 + 0.121 + 0.026 + 0.003
≈ 2.44次

期望花费 = 2.44 × 100 = 244金币
</details>

### 挑战题（深入思考）

**练习3.4：套装搭配优化**
游戏中有3个套装，每个套装4件装备。套装A的2件效果+10%攻击，4件效果再+25%攻击；套装B的2件效果+15%暴击，4件效果再+30%暴击；套装C的2件效果+20%防御，4件效果再+40%防御。玩家有6个装备栏位，如何搭配最优？考虑攻击和暴击的协同效应：最终伤害=攻击×(1+暴击率)。

<details>
<summary>参考答案</summary>

可能的搭配方案：
1. 4A + 2B：+35%攻击，+15%暴击，伤害倍率 = 1.35 × 1.15 = 1.5525
2. 4B + 2A：+10%攻击，+45%暴击，伤害倍率 = 1.10 × 1.45 = 1.595
3. 2A + 2B + 2C：+10%攻击，+15%暴击，+20%防御，伤害倍率 = 1.10 × 1.15 = 1.265
4. 纯4件套：4A(1.35倍) 或 4B(1.45倍)

最优方案是4B+2A，提供1.595倍伤害。这说明混搭可能优于纯套装，设计时要考虑这种情况。
</details>

**练习3.5：防欧非机制设计**
设计一个抽卡系统，基础SSR概率2%，但要确保玩家最多100次必定获得SSR。设计一个概率递增曲线，使得期望抽取次数约为50次。

<details>
<summary>提示</summary>
考虑使用分段函数或者连续递增函数，需要满足：
1. 初始概率接近2%
2. 第100次概率=100%
3. 期望值约为50
</details>

<details>
<summary>参考答案</summary>

设计方案：前20次保持2%，之后线性递增

$$P(n) = \begin{cases}
2\%, & n \leq 20 \\
2\% + \frac{98\%}{80} \times (n-20), & 20 < n \leq 100
\end{cases}$$

简化：$P(n) = 2\% + 1.225\% \times \max(0, n-20)$

验证期望值：
- 前20次出SSR概率：$1-(0.98)^{20} = 33.2\%$
- 期望值计算较复杂，通过模拟约为48次

这个设计保证了：
1. 早期体验与宣传的2%一致
2. 100次硬保底
3. 期望值适中，大部分玩家40-60次获得
</details>
<!-- formula-chart:exercise-ssr-pity -->
<figure class="formula-chart formula-chart--interactive" data-formulas="41">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter3/exercise-ssr-pity.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-ssr-pity" title="交互图表：这条SSR曲线的期望是23.05次，不是48次；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-ssr-pity"><span>公式图解</span>前20次2%，21–100次每次增加1.225个百分点；使用精确首次成功分布。<a class="formula-chart__open" href="assets/formula-charts/chapter3/exercise-ssr-pity.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>


**练习3.6：装备系统经济平衡**
某游戏玩家每日可获得1000金币和10个强化石。装备强化消耗：+1到+5每级100金币+1强化石；+6到+10每级500金币+3强化石。设计一个合理的强化成功率，使得玩家平均需要30天将一件装备强化到+10。

<details>
<summary>参考答案</summary>

先计算资源总量：
- 30天总金币：30,000
- 30天总强化石：300

再计算必需消耗：
- +1到+5：500金币 + 5强化石
- +6到+10：2500金币 + 15强化石
- 最少需要：3000金币 + 20强化石

可用于失败重试的资源：
- 金币：27,000
- 强化石：280

设+1到+5成功率100%，+6到+10成功率为p，期望尝试次数为1/p。

每次+6到+10的尝试消耗500金币+3强化石。
5个等级的总期望消耗：5×(1/p)×(500金币+3强化石)

需要满足：
- 金币限制：2500/p ≤ 27000，得p ≥ 9.26%
- 强化石限制：15/p ≤ 280，得p ≥ 5.36%

建议设置：
- +6到+8：成功率50%
- +9：成功率30%
- +10：成功率20%

平均期望：2+2+2+3.33+5 = 14.33次尝试
总消耗：3000 + (14.33-5)×500 = 7665金币，20 + (14.33-5)×3 = 48强化石

这样设计给玩家留有余量，体验更好。
</details>

**练习3.7：词缀协同效应**
设计一个词缀系统，包含5种基础词缀。要求某些词缀组合能产生协同效应（如火焰伤害+燃烧几率），但要避免出现过强的组合。给出词缀列表和协同系数矩阵。

<details>
<summary>参考答案</summary>

基础词缀设计：
1. 物理伤害+10%
2. 火焰伤害+10%
3. 攻击速度+10%
4. 暴击率+5%
5. 燃烧几率+15%

协同系数矩阵（1表示无协同，>1表示正协同）：
```
      物理  火焰  速度  暴击  燃烧
物理  1.0   1.0   1.2   1.3   1.0
火焰  1.0   1.0   1.1   1.1   1.5
速度  1.2   1.1   1.0   1.2   1.1
暴击  1.3   1.1   1.2   1.0   1.0
燃烧  1.0   1.5   1.1   1.0   1.0
```

协同效应计算：
- 物理+速度+暴击：10%×1.2×1.3 + 10%×1.2 + 5% = 15.6% + 12% + 5% = 32.6%总收益
- 火焰+燃烧：10%×1.5 + 15%×1.5 = 15% + 22.5% = 37.5%总收益

平衡考虑：
- 最强协同（火焰+燃烧）不超过40%总收益
- 多属性协同递减：三个或更多协同属性时，系数相乘再开方
- 设置上限：总协同系数不超过2.0
</details>

**练习3.8：装备回收系统设计**
设计一个装备回收系统，玩家可以分解不需要的装备获得材料。要求：(1)高品质装备分解获得更多材料;(2)强化过的装备能回收部分强化材料;(3)防止玩家误操作;(4)保持经济平衡。

<details>
<summary>参考答案</summary>

分解收益设计：

基础材料回收：
- 白装：1个精华
- 绿装：3个精华
- 蓝装：9个精华 + 1个精髓
- 紫装：27个精华 + 3个精髓
- 橙装：81个精华 + 9个精髓 + 1个结晶

强化材料回收（返还率）：
- +1到+5：返还30%材料
- +6到+10：返还40%材料
- +11到+15：返还50%材料
- 向下取整

防误操作机制：
1. 分解确认：橙装和+10以上装备需要二次确认
2. 锁定功能：可锁定重要装备防止误分解
3. 回购功能：24小时内可用双倍材料回购
4. 批量分解：设置过滤条件批量分解低品质装备

经济平衡：
- 合成公式：100精华 → 1精髓，100精髓 → 1结晶
- 材料用途：精华用于低级强化，精髓用于中级强化，结晶用于高级强化和制作
- 通过回收率控制经济：如果材料贬值，降低回收率；如果材料稀缺，提高回收率

示例：+12紫装分解
- 基础：27精华 + 3精髓
- 强化材料（假设消耗了1000金币+50强化石）：返还500金币+25强化石
- 特殊奖励：有5%概率获得"幸运精华"（可在下次强化时+10%成功率）
</details>