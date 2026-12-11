# 第1章：战斗数值系统

战斗系统是游戏的核心玩法载体，而战斗数值则是这个系统的灵魂。从最简单的"石头剪刀布"到复杂的MMORPG战斗，背后都有一套精密的数学模型在支撑。本章将深入探讨战斗数值系统的设计原理，从基础伤害公式到概率机制，从属性体系到技能平衡，帮助你建立完整的战斗数值设计方法论。

建议按“读懂公式和坐标 → 预测结果 → 调参数或安排动作 → 体验一场战斗 → 对照折叠答案”的顺序学习。图中的教学参数会写清楚，实验室同时检查数值目标和玩家等待、伤害或资源条件；单场幸运结果不代表长期设计合格。新增调参范围属于教学挑战，不是通用的游戏平衡标准。

## 学习目标

完成本章学习后，你将能够：

1. 设计并评估不同类型的伤害公式，理解加法与乘法模型的优劣
2. 构建平衡的属性体系和克制关系，创造深度战斗策略
3. 合理运用概率机制增加战斗的随机性和趣味性
4. 设计技能系统和资源循环，控制战斗节奏
5. 识别并避免常见的数值设计陷阱

## 1.1 基础伤害公式设计

### 1.1.1 加法模型 vs 乘法模型

伤害计算是战斗系统的基石。最基础的伤害公式可以表示为：

$$\text{Damage} = f(\text{ATK}, \text{DEF})$$

其中，$f$是我们需要设计的函数。两种最常见的模型是：

**加法模型（减法模型）：**
$$\text{Damage} = \text{ATK} - \text{DEF}$$

这是最直观的模型，防御力直接减少受到的伤害。这种模型的特点是：
- 防御力的价值是线性的，每点防御力减少1点伤害
- 当防御力接近或超过攻击力时，战斗会变得冗长甚至无法结束
- 适合数值区间较小的游戏，如早期的回合制RPG

为了避免负伤害，通常会加入最小伤害保护：
$$\text{Damage} = \max(\text{ATK} - \text{DEF}, \text{MinDamage})$$

其中$\text{MinDamage}$通常设为1或者$\text{ATK} \times 0.1$。

**乘法模型（除法模型）：**
$$\text{Damage} = \text{ATK} \times \frac{100}{100 + \text{DEF}}$$

<!-- formula-chart:damage-models -->
<figure class="formula-chart formula-chart--interactive" data-formulas="1,2,3,4">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/damage-models.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-damage-models" title="交互图表：三种防御模型如何改变伤害；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-damage-models"><span>公式图解</span>ATK=100，最低伤害=10；红实线、黄虚线、蓝点线分别对应公式2、3、4。<a class="formula-chart__open" href="assets/formula-charts/chapter1/damage-models.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

这种模型中，防御力提供百分比减伤。特点包括：
- 减伤率的绝对增量递减；但在只受此类伤害的模型中，有效生命为HP×(1+DEF/100)，仍随防御线性增加，不能据此断言高防御无用
- 不会出现零伤害的情况（除非ATK=0）
- 更容易控制伤害的上下限
- 适合数值跨度大的游戏

### 1.1.2 混合模型与高级公式

实际游戏中，往往使用更复杂的混合模型：

**以《英雄联盟》类护甲机制为背景的教学模型：**
$$\text{DamageMultiplier} = \begin{cases}
\frac{100}{100 + \text{Armor}} & \text{if Armor} \geq 0 \\
2 - \frac{100}{100 - \text{Armor}} & \text{if Armor} < 0
\end{cases}$$

<!-- formula-chart:negative-armor -->
<figure class="formula-chart formula-chart--interactive" data-formulas="5">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/negative-armor.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-negative-armor" title="交互图表：正负护甲是一条连续曲线；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-negative-armor"><span>公式图解</span>A=护甲，M=伤害倍率；A=0 时 M=1，最终伤害=基础伤害×M。<a class="formula-chart__open" href="assets/formula-charts/chapter1/negative-armor.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

这个教学模型处理了负护甲的情况：护甲越负，伤害倍率越接近2，但不会无限增长。护甲削减与穿透是否允许把护甲降到负数，须另写规则；这里不将其当作任何游戏当前版本的完整实现。

**以等级差为背景的护甲教学模型：**
$$\text{DamageReduction} = \frac{\text{Armor}}{\text{Armor} + K \times \text{AttackerLevel}}$$

<!-- formula-chart:level-scaled-armor -->
<figure class="formula-chart formula-chart--interactive" data-formulas="6">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/level-scaled-armor.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-level-scaled-armor" title="交互图表：等级抬高了有效护甲门槛；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-level-scaled-armor"><span>公式图解</span>K=450护甲/级；对比攻击者20、40、60级，纵轴是挡掉伤害的比例。<a class="formula-chart__open" href="assets/formula-charts/chapter1/level-scaled-armor.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

其中$K$的单位是护甲/级；本图取450作为教学参数，不是某个版本的官方常数。正护甲、正等级条件下，攻击者等级越高，同样护甲的减伤比例越低。

### 1.1.3 伤害浮动与随机性

为了避免战斗过于机械，通常会给伤害加入一定的浮动范围：

$$\text{FinalDamage} = \text{BaseDamage} \times \text{Random}(0.9, 1.1)$$

<!-- formula-chart:damage-randomness -->
<figure class="formula-chart formula-chart--interactive" data-formulas="7">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/damage-randomness.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-damage-randomness" title="交互图表：±10% 浮动意味着什么；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-damage-randomness"><span>公式图解</span>基础伤害=1000；把900–1100分成10个等宽区间；均匀分布是本图假设。<a class="formula-chart__open" href="assets/formula-charts/chapter1/damage-randomness.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

这里把Random明确设为0.9至1.1之间的均匀分布，作为±10%浮动示例。它的平均倍率为1；浮动是否适合某种战斗，应结合击杀次数和短战斗结果验证。

### 1.1.4 收益递减的数学实现

收益递减是数值设计中的重要概念，可以避免单一属性的过度堆叠。常用的收益递减函数包括：

**对数函数：**
$$\text{Effect} = a \times \ln(1 + b \times \text{Stat})$$

**双曲线函数：**
$$\text{Effect} = \frac{a \times \text{Stat}}{b + \text{Stat}}$$

**平方根函数：**
$$\text{Effect} = a \times \sqrt{\text{Stat}}$$

<!-- formula-chart:diminishing-returns -->
<figure class="formula-chart formula-chart--interactive" data-formulas="8,9,10">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/diminishing-returns.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-diminishing-returns" title="交互图表：三种收益递减函数；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-diminishing-returns"><span>公式图解</span>三条曲线都除以各自在 x=1000 时的值，因此终点被人为对齐为1，只比较形状。<a class="formula-chart__open" href="assets/formula-charts/chapter1/diminishing-returns.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

这些函数都具有导数递减的特性，即每增加相同的属性点数，获得的收益会越来越少。

## 1.2 属性体系与克制关系

### 1.2.1 基础属性设计

一个完整的属性体系通常包含以下几类：

**核心属性（Primary Attributes）：**
- 生命值（HP）：角色的生存能力
- 攻击力（ATK）：造成伤害的基础
- 防御力（DEF）：减少受到的伤害
- 速度（SPD）：行动顺序或攻击频率

**次级属性（Secondary Attributes）：**
这些属性通常由核心属性派生或独立存在：
- 暴击率（Crit Rate）：触发暴击的概率
- 暴击伤害（Crit DMG）：暴击时的伤害倍率
- 命中率（Accuracy）：攻击命中的概率
- 闪避率（Evasion）：躲避攻击的概率
- 抗性（Resistance）：减少异常状态的概率或持续时间

属性之间的关系可以用矩阵表示：

```
属性影响矩阵：
        伤害  生存  节奏  策略
ATK      ◆     ·     ·     ◇
DEF      ·     ◆     ·     ◇
SPD      ◇     ◇     ◆     ◇
CRIT     ◆     ·     ◇     ◆

◆ 强相关  ◇ 中等相关  · 弱相关
```

### 1.2.2 属性克制系统

克制系统是创造战斗深度的重要工具。最经典的是"石头剪刀布"模型：

```
简单克制环：
   火 → 风 → 土 → 水 → 火
   (1.5x伤害)

一个待诊断的克制网（行是攻击方，列是防守方）：
        火   水   风   土   光   暗
火      1.0  0.5  1.5  1.0  1.0  1.0
水      1.5  1.0  0.5  1.0  1.0  1.0  
风      0.5  1.5  1.0  1.0  1.0  1.0
土      1.0  1.0  1.0  1.0  1.0  1.0
光      1.0  1.0  1.0  1.0  1.0  1.5
暗      1.0  1.0  1.0  1.0  1.5  1.0
```

上面两个例子不是同一套规则。第二张表刻意保留了问题：土没有克制或被克制对象，光和暗的行平均倍率均为1.083，而火、水、风、土均为1。在各属性出场率相同时，它不能直接作为平衡配置；需调整关系或明确补偿成本。

克制系统的设计原则：
1. **平衡性**：每个属性都应有克制和被克制的对象
2. **可记忆性**：克制关系应符合直觉或有内在逻辑
3. **战略深度**：玩家需要根据敌人属性调整队伍配置
4. **避免绝对优势**：不应存在全面优于其他属性的"最强属性"

### 1.2.3 属性成长曲线

角色属性随等级的成长通常遵循以下模式：

**线性成长：**
$$\text{Stat}_{\text{level}} = \text{Base} + \text{Growth} \times \text{Level}$$

**多项式成长：**
$$\text{Stat}_{\text{level}} = \text{Base} + a \times \text{Level} + b \times \text{Level}^2$$

**指数成长：**
$$\text{Stat}_{\text{level}} = \text{Base} \times (1 + \text{GrowthRate})^{\text{Level}}$$

<!-- formula-chart:growth-curves -->
<figure class="formula-chart formula-chart--interactive" data-formulas="11,12,13">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/growth-curves.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-growth-curves" title="交互图表：成长模型决定后期膨胀速度；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-growth-curves"><span>公式图解</span>L=等级；起始常数100，线性每级+20，多项式a=10、b=0.5，指数每级+5%。<a class="formula-chart__open" href="assets/formula-charts/chapter1/growth-curves.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

不同的成长模式会导致不同的游戏体验：

```
属性成长对比（严格按图中公式参数，Level 直接从1代入）：
      Linear  Polynomial  Exponential
L1    120     110.5       105
L25   600     662.5       338.6
L50   1100    1850        1146.7
L75   1600    3662.5      3883.3
L100  2100    6100        13150.1

L100÷L1 ≈ 17.5x  55.2x       125.2x
```

### 1.2.4 属性权重与战力评分

战力（Combat Power）是对角色综合实力的量化评估。一个简单的战力公式：

$$\text{CP} = w_1 \times \text{ATK} + w_2 \times \text{DEF} + w_3 \times \text{HP} + w_4 \times \text{SPD}$$

<!-- formula-chart:weighted-combat-power -->
<figure class="formula-chart formula-chart--interactive" data-formulas="14">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/weighted-combat-power.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-weighted-combat-power" title="交互图表：线性战力是一张贡献账单；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-weighted-combat-power"><span>公式图解</span>ATK=1000、DEF=500、HP=5000、SPD=100；权重依次为1、0.8、0.1、4。<a class="formula-chart__open" href="assets/formula-charts/chapter1/weighted-combat-power.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

其中权重$w_i$的确定需要考虑：
1. 属性在实际战斗中的重要性
2. 属性的获取难度
3. 属性之间的协同效应

战力也可以考虑属性的非线性组合，但公式复杂并不等于更精确。下面是需要进一步标定的示例：

$$\text{CP} = \sqrt{\text{ATK} \times \text{HP}} + \text{DEF} \times 0.8 + \text{CritScore}$$

其中：
$$\text{CritScore} = \text{CritRate} \times \text{CritMultiplier}$$

<!-- formula-chart:nonlinear-combat-power -->
<figure class="formula-chart formula-chart--interactive" data-formulas="15,16">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/nonlinear-combat-power.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-nonlinear-combat-power" title="交互图表：非线性战力体现属性协同；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-nonlinear-combat-power"><span>公式图解</span>ATK=1000、HP=5000、DEF=500、暴击率=30%、暴击总倍率=2倍。<a class="formula-chart__open" href="assets/formula-charts/chapter1/nonlinear-combat-power.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

在图中参数下，攻击与生命项约2236.07，防御项400，暴击项只有0.6，三者尺度明显不一致。若希望战力反映实战，应先归一化并校准各项权重，再用对局结果检验；不能直接把这个总分当作胜负预测。

## 1.3 概率机制设计

### 1.3.1 暴击系统

暴击是最常见的概率机制，基本公式为：

$$\text{ExpectedDamage} = \text{BaseDamage} \times [1 + \text{CritRate} \times (\text{CritMultiplier} - 1)]$$

本章的暴击伤害均指总倍率：200%就是普通伤害的2倍，并非额外再加200%。例如，50%暴击率和200%暴击伤害的期望伤害为：
$$\text{ExpectedDamage} = \text{BaseDamage} \times [1 + 0.5 \times (2 - 1)] = 1.5 \times \text{BaseDamage}$$

<!-- formula-chart:critical-expectation -->
<figure class="formula-chart formula-chart--interactive" data-formulas="17,18">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/critical-expectation.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-critical-expectation" title="交互图表：暴击率线性抬高期望伤害；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-critical-expectation"><span>公式图解</span>基础伤害归一化为1；M明确表示暴击时的总倍率：1.5倍、2倍、2.5倍。<a class="formula-chart__open" href="assets/formula-charts/chapter1/critical-expectation.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

暴击系统的设计要点：
1. **上限设置**：暴击率应限制在0%至100%；暴击总倍率的上限要按目标体验和其他乘区验证
2. **收益平衡**：暴击率和暴击伤害的收益应该平衡
3. **反暴击机制**：如韧性、暴击抵抗等

### 1.3.2 真随机 vs 伪随机

**固定概率的独立抽取（本章俗称“真随机”）：**
每次判定相互独立。它可以由合格的伪随机数生成器（PRNG）实现；PRNG不等于下文会改变事件概率的PRD：
```
30%暴击率的实际分布：
连续10次不暴击概率 = 0.7^10 = 2.8%
连续5次暴击概率 = 0.3^5 = 0.24%
```

**伪随机分布（PRD）：**
通过失败后逐步提高条件概率、成功后重置，缩短连续失败。初始概率C必须根据目标长期率重新标定：

```
PRD（Pseudo Random Distribution）算法：
初始概率 C ≈ 0.1189491927（纯PRD对应长期30%）
本轮第n次概率 h(n) = min(n×C, 1)
触发后，下一次从n=1、概率C重新开始

连续未触发时的条件概率：
次数:  1       2       3       4       5       8       9
概率: 11.895% 23.790% 35.685% 47.580% 59.475% 95.159% 100%
```

计算时令S₀=1、Sₙ=∏ᵢ₌₁ⁿ[1−h(i)]，则平均等待E[X]=Σₙ≥₀Sₙ，长期触发率为1/E[X]。上述C给出E[X]≈3.3333，因此长期率30%；它最多允许8次失败，第9次必出。题目6另加“第8次必出”，所以要重新标定，不能直接复用同一个C。

PRD的优点：
- 给连续失败设置可计算的边界，但仍可能连续触发
- 玩家体验更稳定
- 在常数正确标定后，长期触发率符合设计目标

### 1.3.3 闪避与命中系统

闪避系统通常有两种实现方式：

**差值判定：**
$$\text{HitChance} = \min(1,\max(0,\text{Accuracy} - \text{Evasion}))$$

**两个独立阶段的乘法判定：**
$$\text{HitChance} = \text{Accuracy} \times (1 - \text{Evasion})$$

<!-- formula-chart:hit-evasion -->
<figure class="formula-chart formula-chart--interactive" data-formulas="19,20">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/hit-evasion.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-hit-evasion" title="交互图表：两种命中判定的差距会随闪避扩大；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-hit-evasion"><span>公式图解</span>准确率A=90%，闪避率E从0%增加到90%；公式19夹紧到0–100%。<a class="formula-chart__open" href="assets/formula-charts/chapter1/hit-evasion.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

两种方式的区别：
```
例：90%命中 vs 20%闪避
差值判定：命中率 = 90% - 20% = 70%
乘法判定：命中率 = 90% × (1 - 20%) = 72%
```

两种公式不是同一概率过程的两种写法。差值模型直接得到一次命中判定的概率；乘法模型则要求先通过准确率判定，再独立通过“不闪避”判定。准确率与闪避率均按0至1输入。

### 1.3.4 概率上的常见误区

**赌徒谬误：**
玩家常认为"已经5次没暴击了，下次一定会暴击"。实际上在真随机系统中，每次判定都是独立的。

**小数定律：**
玩家会从少量样本中得出错误结论。比如"我测试了10次，暴击了6次，所以暴击率是60%"（实际可能是30%）。

为了改善玩家体验，可以采用：
1. 保底机制：连续N次未触发后，第N+1次必定触发
2. 概率修正：动态调整概率，使短期内更接近期望值
3. 视觉反馈：用进度条或其他方式暗示下次触发的可能性

## 1.4 技能系统与资源平衡

### 1.4.1 技能冷却时间设计

技能冷却（Cooldown, CD）是控制战斗节奏的核心机制。下面用“每秒允许多少技能强度”反推冷却：

$$\text{CD} = \frac{\text{SkillPower}}{\text{BudgetPerSecond}} \times \text{BalanceFactor}$$

<!-- formula-chart:cooldown-budget -->
<figure class="formula-chart formula-chart--interactive" data-formulas="21">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/cooldown-budget.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-cooldown-budget" title="交互图表：技能强度与每秒预算决定冷却；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-cooldown-budget"><span>公式图解</span>技能强度=1–12，预算=0.1–1强度/秒，平衡系数=1；每格写冷却秒数。<a class="formula-chart__open" href="assets/formula-charts/chapter1/cooldown-budget.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

SkillPower是单次技能的教学强度，BudgetPerSecond是每秒强度预算，BalanceFactor是无量纲调整系数。若强度为6、预算为2强度/秒、调整系数为1，CD就是3秒，实际释放频率是1/3次/秒。预算不是技能的目标施放频率；若已知目标频率f且没有其他限制，CD应为1/f。

技能分类与典型CD：
- **普攻**：0-1秒，核心输出手段
- **小技能**：3-6秒，战术性技能
- **大技能**：8-15秒，关键技能
- **终极技能**：30-120秒，扭转战局的技能

CD缩减的计算方式：

**加法叠加（容易失衡）：**
$$\text{FinalCD} = \text{BaseCD} \times \max(0, 1 - \sum_i \text{CDR}_i)$$

**乘法叠加（限制组合收益）：**
$$\text{FinalCD} = \text{BaseCD} \times (1 - \text{CDR}_1) \times (1 - \text{CDR}_2) \times ...$$

**混合模式（更精细的控制）：**
$$\text{FinalCD} = \text{BaseCD} \times \max(0.4, 1 - \text{TotalCDR})$$

<!-- formula-chart:cooldown-reduction -->
<figure class="formula-chart formula-chart--interactive" data-formulas="22,23,24">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/cooldown-reduction.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-cooldown-reduction" title="交互图表：冷却缩减的叠加方式决定极限；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-cooldown-reduction"><span>公式图解</span>基础冷却=10秒；T是总CDR，公式23假设两项来源相等、各为T÷2。<a class="formula-chart__open" href="assets/formula-charts/chapter1/cooldown-reduction.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

公式24确保CD不会低于原始值的40%；这个40%是教学下限。公式22可能达到零，应另外定义动作占用或正的冷却下限，不能由零CD推出无限次施放。

### 1.4.2 资源系统设计

资源系统决定了技能的使用策略。常见类型：

**法力值（Mana）系统：**
- 特点：传统、直观、易平衡
- 回复方式：自然回复、道具回复、技能回复
- 适用：回合制、MMORPG

$$\text{ManaRegen} = \text{Base} + \text{Level} \times 2 + \text{Spirit} \times 0.5$$

本例ManaRegen与Base均以点/秒计；等级系数是2点/(秒·级)，精神系数是0.5点/(秒·精神点)。这些是教学参数。

<!-- formula-chart:mana-regeneration -->
<figure class="formula-chart formula-chart--interactive" data-formulas="25">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/mana-regeneration.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-mana-regeneration" title="交互图表：等级与精神共同贡献法力回复；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-mana-regeneration"><span>公式图解</span>基础回蓝=10点/秒；对比精神=0、50、100，图中回蓝单位假设为点/秒。<a class="formula-chart__open" href="assets/formula-charts/chapter1/mana-regeneration.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**能量（Energy）系统：**
- 特点：快速回复、上限较低、鼓励连续作战
- 回复方式：每秒固定回复
- 适用：动作游戏、快节奏战斗

$$\text{EnergyRegen} = 10 + \text{AttackSpeed} \times 2 \text{ per second}$$

这里AttackSpeed表示每秒攻击次数；基础回复10点/秒，每次攻击额外回复2点。因此每秒攻击2次时，平均回能为14点/秒，不应将2秒/次代入同一变量。

<!-- formula-chart:energy-regeneration -->
<figure class="formula-chart formula-chart--interactive" data-formulas="26">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/energy-regeneration.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-energy-regeneration" title="交互图表：攻速把能量回复绑定到战斗节奏；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-energy-regeneration"><span>公式图解</span>这里的AttackSpeed明确解释为每秒攻击次数0–5；基础回复为10点/秒。<a class="formula-chart__open" href="assets/formula-charts/chapter1/energy-regeneration.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**怒气（Rage）系统：**
- 特点：战斗中积累、非战斗衰减
- 积累方式：造成伤害、受到伤害
- 适用：强调进攻的职业

$$\text{RageGain} = \frac{\text{Damage} \times 10}{\text{MaxHP}} + \text{BonusRage}$$

Damage是本次事件计入的伤害，MaxHP是获得怒气角色的最大生命；两者单位相同。系数10表示伤害占最大生命100%时获得10点怒气，BonusRage也是本次事件的怒气点数。造成伤害和受到伤害是否都计入，须单独规定并避免同一事件重复结算。

<!-- formula-chart:rage-generation -->
<figure class="formula-chart formula-chart--interactive" data-formulas="27">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/rage-generation.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-rage-generation" title="交互图表：怒气取决于单次伤害占最大生命的比例；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-rage-generation"><span>公式图解</span>横轴是本次伤害÷获得怒气角色的最大生命；对比额外怒气0、2.5、5。<a class="formula-chart__open" href="assets/formula-charts/chapter1/rage-generation.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**连击点（Combo Points）系统：**
- 特点：先积累后消耗、强调连招
- 积累方式：特定技能产生
- 适用：刺客、格斗游戏

```
连击系统流程：
建立(Builder) → 积累点数 → 终结(Finisher) → 消耗点数
     ↑                                    ↓
     ←←←←←←←←←←←←←←←←←←←←←←←←←←←←←←←←←←←
```

### 1.4.3 技能伤害系数

技能伤害通常基于角色属性和技能系数：

$$\text{SkillDamage} = \text{ATK} \times \text{SkillRatio} + \text{FlatBonus}$$

<!-- formula-chart:skill-scaling -->
<figure class="formula-chart formula-chart--interactive" data-formulas="28">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/skill-scaling.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-skill-scaling" title="交互图表：技能倍率改变攻击力的边际价值；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-skill-scaling"><span>公式图解</span>固定伤害=200；技能倍率1倍、2.5倍、4倍；1k表示1000点。<a class="formula-chart__open" href="assets/formula-charts/chapter1/skill-scaling.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

系数设计原则：
1. **风险收益平衡**：高风险技能应有更高系数
2. **资源消耗对等**：消耗越多，系数越高
3. **冷却时间补偿**：CD越长，系数越高

典型的系数配置：
```
技能类型    CD(秒)  消耗  每次系数  持续系数/秒
普攻        —       0     100%     100%（每秒1次）
速攻技能    3       20    200%     66.7%
强力技能    8       50    400%     50%
终极技能    60      100   1000%    16.7%
```

表中持续值仅在资源充足、冷却结束即用、技能不互相挤占动作时间时成立；它不是有限战斗内的实际DPS，也不能无条件把各行相加。

### 1.4.4 连击与Combo系统

Combo系统增加战斗的技巧性和观赏性：

**时间窗口型：**
在规定时间内连续使用技能获得加成：
$$\text{ComboDamage} = \text{BaseDamage} \times (1 + 0.1 \times \text{ComboCount})$$

<!-- formula-chart:combo-damage -->
<figure class="formula-chart formula-chart--interactive" data-formulas="29">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/combo-damage.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-combo-damage" title="交互图表：连击数提供可预测的线性奖励；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-combo-damage"><span>公式图解</span>基础伤害归一化为1；横轴0表示还没有完成连击，每完成1击再加10%。<a class="formula-chart__open" href="assets/formula-charts/chapter1/combo-damage.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

**条件触发型：**
特定技能序列触发额外效果：
```
A技能 → B技能 = 普通效果
A技能 → A技能 → B技能 = 触发眩晕
A技能 → C技能 → B技能 = 额外50%伤害
```

**积分累积型：**
根据Combo数获得积分，积分可兑换强化效果：
$$\text{ComboScore} = \sum_{i=1}^{n} i \times \text{HitDamage}_i$$

<!-- formula-chart:combo-score -->
<figure class="formula-chart formula-chart--interactive" data-formulas="30">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/combo-score.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-combo-score" title="交互图表：后段命中对连击积分贡献更大；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-combo-score"><span>公式图解</span>每击伤害都设为100；只画第1–10击的整数圆点，绿点是本击，蓝点是累计。<a class="formula-chart__open" href="assets/formula-charts/chapter1/combo-score.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

## 1.5 案例分析

### 1.5.1 街霸系列的帧数据系统

格斗游戏可以把战斗时间精确到帧。这里用60帧/秒的教学示例说明概念，不对应某个角色或版本的实测帧表：

**帧数据三要素：**
- **启动帧（Startup）**：技能从输入到产生攻击判定的时间
- **持续帧（Active）**：攻击判定存在的时间
- **恢复帧（Recovery）**：攻击判定结束到角色恢复正常状态的时间

**帧优势（Frame Advantage）：**
$$\text{Advantage} = \text{OpponentBlockstun} - \text{Recovery}$$

<!-- formula-chart:frame-advantage -->
<figure class="formula-chart formula-chart--interactive" data-formulas="31">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/frame-advantage.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-frame-advantage" title="交互图表：帧优势划分进攻权；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-frame-advantage"><span>公式图解</span>帧优势=对手格挡硬直−自己恢复帧；1帧约1/60秒，格内数字带正负号。<a class="formula-chart__open" href="assets/formula-charts/chapter1/frame-advantage.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

这里假设攻击在最后一个有效帧接触；否则Recovery必须包含接触后剩余的有效帧和恢复帧，并统一处理停顿。优势为正时攻击方先恢复行动，为负时防守方先恢复；是否能形成确定反击还取决于反击招式启动、距离和对方防御等条件。

```
假想中拳帧数据（最后有效帧接触）：
启动: 5帧
持续: 3帧  
恢复: 7帧
总计: 15帧

防御硬直: 12帧
命中硬直: 15帧

防御优势: +5帧（12-7）
命中优势: +8帧（15-7）
```

这个系统的精妙之处：
1. **确定性**：所有数据都是确定的，高手可以精确计算
2. **深度**：简单的数字背后有复杂的攻防博弈
3. **平衡性**：通过微调帧数据就能显著改变角色强度

### 1.5.2 魔兽世界的DPS计算模型

以MMORPG的输出循环为背景，使用一个简化的DPS（Damage Per Second，每秒伤害）模型。以下伤害、系数与时间仅为教学假设：

**基础DPS公式：**
$$\text{DPS} = \frac{\text{WeaponDamage} + \text{AP} \times \text{APRatio}}{\text{AttackInterval}}$$

<!-- formula-chart:attack-speed-dps -->
<figure class="formula-chart formula-chart--interactive" data-formulas="32">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/attack-speed-dps.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-attack-speed-dps" title="交互图表：攻击间隔决定每秒能打几次；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-attack-speed-dps"><span>公式图解</span>武器伤害=100、AP=50、系数=2，所以每击伤害固定为200；分母解释为秒/次。<a class="formula-chart__open" href="assets/formula-charts/chapter1/attack-speed-dps.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

其中：
- WeaponDamage：武器基础伤害
- AP（Attack Power）：攻击强度
- APRatio：每次攻击的攻击强度转换系数；本图取2，不表示某个版本的通用常数
- AttackInterval：攻击间隔，单位为秒/次。若改用每秒攻击次数r，DPS应为每击伤害×r；不要与公式26的AttackSpeed混用

**技能循环DPS：**
考虑技能循环的实际DPS计算更复杂：

$$\text{RotationDPS} = \frac{\sum_{i} \text{Damage}_i \times \text{Count}_i}{\text{RotationTime}}$$

一个教学循环示例（假设所有动作均合法，不考虑移动、资源短缺或额外公共冷却）：
```
时间轴（10秒循环）：
0s: 瞄准射击 (3s施法, 500%武器伤害)
3s: 奇美拉射击 (瞬发, 300%武器伤害)  
4s: 稳固射击 (1.5s施法, 150%武器伤害)
5.5s: 稳固射击 (1.5s施法, 150%武器伤害)
7s: 奇美拉射击 (瞬发, 300%武器伤害)
8s: 稳固射击 (1.5s施法, 150%武器伤害)
9.5s: 自动射击 (100%武器伤害)

总输出: 1650%武器伤害
DPS = 1650% / 10s = 165%武器伤害/秒
```

**属性权重（Stat Weights）：**
不同属性对DPS的贡献：

$$\text{DPS}_{\text{new}} = \text{DPS}_{\text{base}} + \sum_{i} \text{StatValue}_i \times \text{Weight}_i$$

<!-- formula-chart:rotation-and-stat-dps -->
<figure class="formula-chart formula-chart--interactive" data-formulas="33,34">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/rotation-and-stat-dps.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-rotation-and-stat-dps" title="交互图表：循环 DPS 与属性增量的贡献分解；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-rotation-and-stat-dps"><span>公式图解</span>左：10秒循环的三项伤害；右：+100攻击、+5暴击点、+5急速点各自带来的DPS增量。<a class="formula-chart__open" href="assets/formula-charts/chapter1/rotation-and-stat-dps.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

用于演示局部增量的权重表（不是通用配装结论）：
```
属性        权重(DPS/点)   优先级
攻击强度    0.5           高
暴击率      15.2          最高  
急速        8.7           中
精通        6.3           低
```

这里的暴击率、急速按百分点增量计，攻击强度按属性点计；不同属性的“1点”不能混用。这些局部权重会随角色属性、技能与敌人条件变化，需要重新测算。

## 本章小结

战斗数值系统是游戏的核心，本章我们学习了：

1. **伤害公式设计**：加法模型简单直观，最低伤害保护和乘法减伤各有适用范围；判断防御收益时，要区分减伤率、实际伤害与有效生命。

2. **属性体系**：合理的属性设计需要考虑相互关系、成长曲线和克制系统。属性权重决定了角色的养成方向。

3. **概率机制**：暴击、闪避等概率机制增加随机性；PRD和保底改变等待分布，必须同时检验条件概率、长期率和连续失败上限。

4. **技能与资源**：冷却时间、资源消耗和技能系数共同决定战斗节奏。不同的资源系统适合不同类型的游戏。

5. **实战建模**：帧数据和DPS模型帮助明确行动顺序与输出效率；实际结论依赖版本、动作时间、资源和敌人条件，教学示例不代替实测。

关键公式汇总：
- 乘法减伤：$\text{Damage} = \text{ATK} \times \frac{100}{100 + \text{DEF}}$
- 期望伤害：$\text{E[Damage]} = \text{Base} \times [1 + \text{CritRate} \times (\text{CritDMG} - 1)]$
- CD缩减：$\text{FinalCD} = \text{BaseCD} \times (1 - \text{CDR})$
- DPS计算：$\text{DPS} = \frac{\text{TotalDamage}}{\text{Time}}$

## 练习题

### 基础题（帮助熟悉材料）

**题目1：伤害公式对比**
给定攻击力1000，分别计算在带10%最低伤害保护的减法模型和乘法模型下，防御力为0、500、1000、2000时的伤害值。两种模型在高防御时分别会发生什么？如果要判断战斗是否过慢，还需要哪些条件？

<!-- combat-lab:damage -->
<figure class="curve-tuning-lab combat-tuning-lab" data-mode="damage">
  <div class="curve-tuning-lab__viewport">
    <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter1/combat-tuning-lab.html#damage" title="第一章互动练习 · 1 伤害与击杀" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先达到题目目标，再逐步体验同一规则下的战斗。<a href="assets/formula-charts/chapter1/combat-tuning-lab.html#damage" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /combat-lab:damage -->

*提示：考虑加法模型需要设置最小伤害。*

<details>
<summary>参考答案</summary>

加法模型（最小伤害10%）：
- DEF=0: 1000
- DEF=500: 500
- DEF=1000: 100（最小伤害）
- DEF=2000: 100（最小伤害）

乘法模型：
- DEF=0: 1000
- DEF=500: 1000×100/600≈166.67
- DEF=1000: 1000×100/1100≈90.91
- DEF=2000: 1000×100/2100≈47.62

减法模型到达最低伤害后固定为100；乘法模型随防御增加继续下降，在有限防御下保持正值，但可能低于100。是否“有效”还要结合敌人HP、攻击间隔和目标击杀时间判断。计算时保留未取整伤害，显示值才保留两位小数；若游戏逐击取整，应另写取整规则。

<!-- formula-chart:exercise-1-damage-models -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/exercise-1-damage-models.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-1-damage-models" title="交互图表：练习1：防御很高时，打倒敌人要几次；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-1-damage-models"><span>答案图解</span>ATK=1000；减法最低伤害=100；敌人HP=1000；击杀次数=ceil(HP÷单击伤害)。<a class="formula-chart__open" href="assets/formula-charts/chapter1/exercise-1-damage-models.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

**题目2：暴击期望值**
角色基础攻击力为1000，有两种装备选择：
- 装备A：+200攻击力
- 装备B：+20个百分点暴击率（当前暴击率30%，暴击总倍率2）

哪种装备提供更高的期望伤害？

<!-- combat-lab:equipment -->
<figure class="curve-tuning-lab combat-tuning-lab" data-mode="equipment">
  <div class="curve-tuning-lab__viewport">
    <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter1/combat-tuning-lab.html#equipment" title="第一章互动练习 · 2 装备与暴击" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先达到题目目标，再逐步体验同一规则下的战斗。<a href="assets/formula-charts/chapter1/combat-tuning-lab.html#equipment" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /combat-lab:equipment -->

*提示：使用期望伤害公式计算。*

<details>
<summary>参考答案</summary>

装备A期望伤害：
基础 = 1200 × [1 + 0.3 × (2 - 1)] = 1200 × 1.3 = 1560

装备B期望伤害：
基础 = 1000 × [1 + 0.5 × (2 - 1)] = 1000 × 1.5 = 1500

装备A提供更高期望伤害（1560 > 1500）。这是相同命中和攻击间隔条件下的长期比较，10次攻击中B仍可能因更幸运而打出更高伤害。若A固定加200攻击，B需要增加26个百分点暴击率才能在均值上持平。

<!-- formula-chart:exercise-2-critical-choice -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/exercise-2-critical-choice.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-2-critical-choice" title="交互图表：练习2：平均伤害高，不保证每场都赢；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-2-critical-choice"><span>答案图解</span>基础ATK=1000、暴击30%、总倍率2；A加200攻击，B加20个百分点暴击。<a class="formula-chart__open" href="assets/formula-charts/chapter1/exercise-2-critical-choice.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

**题目3：技能CD与DPS**
角色基础每击伤害100，普攻间隔1秒。某技能基础CD为10秒，伤害系数500%，角色有30% CD缩减。假设技能不挤占普攻、资源充足、没有其他伤害加成，计算：
1. 实际CD是多少？
2. 长时间持续使用时，该技能对总DPS的贡献是多少？

<!-- combat-lab:cooldown -->
<figure class="curve-tuning-lab combat-tuning-lab" data-mode="cooldown">
  <div class="curve-tuning-lab__viewport">
    <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter1/combat-tuning-lab.html#cooldown" title="第一章互动练习 · 3 冷却与DPS" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先达到题目目标，再逐步体验同一规则下的战斗。<a href="assets/formula-charts/chapter1/combat-tuning-lab.html#cooldown" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /combat-lab:cooldown -->

*提示：技能DPS = 技能伤害 / 实际CD*

<details>
<summary>参考答案</summary>

1. 实际CD = 10 × (1 - 0.3) = 7秒

2. 技能贡献DPS = (100 × 5) / 7 = 71.4
   总DPS = 100 + 71.4 = 171.4

这里先由每击基数算出技能伤害500，再除以7秒；不能直接把任意普攻DPS当作每击伤害。短战斗还会受首发影响：在[0,30)秒窗口内，若普攻从0秒开始每秒1次、技能从0秒开始每7秒1次，就有30次普攻和5次技能，总伤害5500，窗口DPS≈183.33。它与长期171.43并不矛盾。

<!-- formula-chart:exercise-3-cooldown-dps -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/exercise-3-cooldown-dps.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-3-cooldown-dps" title="交互图表：练习3：冷却变短，持续输出怎样增加；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-3-cooldown-dps"><span>答案图解</span>每击100、普攻每秒1次；技能500伤害，10秒CD、缩减30%；技能不挤占普攻。<a class="formula-chart__open" href="assets/formula-charts/chapter1/exercise-3-cooldown-dps.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

**题目4：属性权重计算**
某角色当前属性：ATK=1000，暴击率=30%，暴击总倍率=2。假设命中和攻击间隔不变。
计算增加以下属性对DPS的提升：
- +100 ATK
- +10个百分点暴击率

<!-- combat-lab:weights -->
<figure class="curve-tuning-lab combat-tuning-lab" data-mode="weights">
  <div class="curve-tuning-lab__viewport">
    <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter1/combat-tuning-lab.html#weights" title="第一章互动练习 · 4 属性预算" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先达到题目目标，再逐步体验同一规则下的战斗。<a href="assets/formula-charts/chapter1/combat-tuning-lab.html#weights" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /combat-lab:weights -->

*提示：分别计算提升前后的期望伤害。*

<details>
<summary>参考答案</summary>

当前期望伤害：1000 × [1 + 0.3 × 1] = 1300

+100 ATK后：1100 × [1 + 0.3 × 1] = 1430
提升：(1430 - 1300) / 1300 = 10%

+10个百分点暴击后：1000 × [1 + 0.4 × 1] = 1400

提升：(1400 - 1300) / 1300 = 7.7%

在当前属性下，这两项给定增量中，+100 ATK的提升更高。它没有比较获取成本，不能直接推广成所有阶段的配装优先级。实验室的“100点预算”会另外明确每点能换多少攻击或暴击。

<!-- formula-chart:exercise-4-marginal-gain -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/exercise-4-marginal-gain.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-4-marginal-gain" title="交互图表：练习4：比较同一角色的两种属性增量；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-4-marginal-gain"><span>答案图解</span>基础ATK=1000、暴击30%、总倍率2；仅比较+100攻击与+10个百分点暴击。<a class="formula-chart__open" href="assets/formula-charts/chapter1/exercise-4-marginal-gain.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

### 挑战题（深度思考与实践）

**题目5：设计伤害公式**
为一款MOBA游戏设计伤害公式，要求：
1. 在常规正护甲50–500区间内，减伤率保持20%–80%
2. 支持负护甲（护甲穿透）
3. 零护甲时减伤为0，零点连续且一阶导数连续

请给出公式并画出护甲-减伤曲线（-100到500护甲）。

**体验小问：对手变硬以后，这场对决会怎样？**
两位玩家的英雄都拥有3000生命、1000攻击，每秒同时命中对方一次，首次命中在第1秒；没有暴击、闪避、技能或回血。我方护甲固定为100，对方护甲可在-100到500之间调整，初始也为100。双方使用同一防御模型和同一个K，实验室初始K=150。

先保持K=150，把对方护甲依次改为100、300、500：我方每击造成多少伤害？假设我方能一直攻击，需要几秒击败对方？实际双方互相攻击时，谁先倒下？再调整K，观察同一防御模型的参数如何改变双方掉血速度。每秒先同时结算双方攻击，再判断死亡；同秒倒下记为平局，死亡后不能继续攻击。

这一体验用于理解公式的战斗效果；本题是否合格仍按上面三项数学条件判断，不要求我方获胜，也不另设击杀次数上限。

<!-- combat-lab:armor -->
<figure class="curve-tuning-lab combat-tuning-lab" data-mode="armor">
  <div class="curve-tuning-lab__viewport">
    <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter1/combat-tuning-lab.html#armor" title="第一章互动练习 · 5 护甲曲线与英雄对决" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>使用题目5的参考公式，观察对方护甲提高后，理论击败时间与实际对决结果怎样变化。<a href="assets/formula-charts/chapter1/combat-tuning-lab.html#armor" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /combat-lab:armor -->

*提示：可以参考英雄联盟的护甲公式，考虑分段函数。*

<details>
<summary>参考答案</summary>

设K>0为护甲尺度，采用同一尺度处理正负护甲：
$$\text{DamageReduction} = \begin{cases}
\frac{\text{Armor}}{K + \text{Armor}} & \text{if Armor} \geq 0 \\
\frac{\text{Armor}}{K - \text{Armor}} & \text{if Armor} < 0
\end{cases}$$

<!-- formula-chart:exercise-armor-curve -->
<figure class="formula-chart formula-chart--interactive" data-formulas="35">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/exercise-armor-curve.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-armor-curve" title="交互图表：练习5：让护甲曲线平滑且满足目标；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-armor-curve"><span>答案图解</span>K=150；验收正护甲50–500，减伤20%–80%；负护甲另按易伤处理。<a class="formula-chart__open" href="assets/formula-charts/chapter1/exercise-armor-curve.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>

这等价于R=A/(K+|A|)。正护甲分支单调增加，只需检查验收区间两端：50/(50+K)≥20%给出K≤200，500/(500+K)≤80%给出K≥125。因此**125≤K≤200**均满足数值条件；本答案和图取K=150。

关键点（K=150）：
- Armor = -100: -40%（承受伤害为1.4倍）
- Armor = 0: 0%
- Armor = 50: 25%
- Armor = 100: 40%
- Armor = 300: 66.67%
- Armor = 500: 76.92%

零点两侧都趋于0，左右一阶导数都是1/K，因此没有值或斜率突变。负减伤表示易伤，最终伤害为基础伤害×(1−R)，不能把它截成零。20%–80%的要求仅用于题设50–500区间；它不要求零护甲也减伤20%，也不保证所有更高护甲都低于80%。

**把参考公式放进两位英雄的对决：**
取K=150，我方每击伤害=1000×(1−对方减伤率)。理论击败时间=⌈3000÷每击伤害⌉秒，因为每秒命中一次，首次在第1秒。计算保留未取整的伤害，表内小数只用于显示。

| 对方护甲 | 我方每击伤害 | 我方理论击败时间 | 实际对决结果 |
| --- | --- | --- | --- |
| 100 | 600 | 5秒 | 第5秒双方同时倒下，平局 |
| 300 | 333.33… | 9秒 | 第5秒我方先倒下，对方还剩1333.33…生命 |
| 500 | 230.769… | 13秒 | 第5秒我方先倒下，对方还剩1846.153…生命 |

三组对决中，我方护甲始终为100，减伤40%，因此每秒受到600伤害，第5秒归零。对方护甲提高后，我方打掉它同样3000生命所需的时间变长，但我方自己的存活时间没有增加。**9秒、13秒是假设我方能持续攻击的理论时间，不是这两场实际发生的击杀时间。**实际回放在第5秒结束；最后一秒双方的攻击仍同时生效。

调整K会同时改变双方的减伤和掉血速度。公式合格与对决胜负是两个问题：**125≤K≤200都符合题目的数学要求，包括K=125**；不能因为某一场我方落败或击杀较慢就判公式不合格。若游戏另有战斗时长目标，应先把目标明确写进题设，再增加验收条件。
</details>

**题目6：概率系统优化**
游戏中有一个30%触发率的被动技能，玩家抱怨"经常10次都不触发"。请设计一个伪随机系统，要求：
1. 长期期望仍是30%
2. 最多连续7次不触发
3. 给出具体的概率递增方案

<!-- combat-lab:prd -->
<figure class="curve-tuning-lab combat-tuning-lab" data-mode="prd">
  <div class="curve-tuning-lab__viewport">
    <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter1/combat-tuning-lab.html#prd" title="第一章互动练习 · 6 PRD与重置" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先达到题目目标，再逐步体验同一规则下的战斗。<a href="assets/formula-charts/chapter1/combat-tuning-lab.html#prd" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /combat-lab:prd -->

*提示：使用PRD算法，需要计算初始概率C。*

<details>
<summary>参考答案</summary>

采用“线性递增＋第8次硬保底”，不是正文中的纯PRD：
- 前7次，h(n)=min(nC,1)
- 第8次，h(8)=1；成功后下一次回到n=1
- 按长期率30%重新求解，C≈0.11893510077296912，即11.8935101%

概率序列：
1. 11.8935101%
2. 23.7870202%
3. 35.6805302%
4. 47.5740403%
5. 59.4675504%
6. 71.3610605%
7. 83.2545705%
8. 100%（本次硬保底，最多连续7次失败）

验证：令S₀=1，Sₙ=∏ᵢ₌₁ⁿ[1−h(i)]，则E[X]=S₀+…+S₇=10/3，长期触发率1/E[X]=30%。初始概率11.89%不等于长期触发率；若输入仅保留11.89%，长期率约29.9952%，属于显示取整误差。第8次的100%必须单独写入规则，不能把67.792%或95%左右的概率称为必出。

<!-- formula-chart:exercise-6-prd -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/exercise-6-prd.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-6-prd" title="交互图表：练习6：第8次保底，也要重算长期概率；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-6-prd"><span>答案图解</span>前7次h(n)=min(nC,1)，第8次必触发；C≈11.89351%；成功后回到第1次。<a class="formula-chart__open" href="assets/formula-charts/chapter1/exercise-6-prd.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

**题目7：战斗节奏设计**
用以下三个技能安排循环，所有伤害系数都相对于同一个基础伤害：
- 生成技能G：占用2秒，开始时进入4秒CD，结束时造成200%伤害并生成3资源。
- 消耗技能S：瞬发但占用1秒公共动作时间，开始时消耗3资源并进入5秒CD，结束时造成500%伤害。
- 填充技能F：占用1秒，结束时造成100%伤害，无CD、无资源消耗；也可选择等待1秒。

要求：
1. 循环时间10秒
2. 初始资源0、上限5；资源不自动回复，不能不足或溢出，结束时回到0
3. 动作不能重叠，效果必须在10秒结束时或之前结算；同一时刻先结算上个动作，再检查并开始下个动作。相同技能相邻使用的开始时刻须满足CD
4. 序列可以每10秒重复，跨周期也不违反CD，并在这些条件下最大化DPS

给出具体的技能序列和时间轴。

<!-- combat-lab:rotation -->
<figure class="curve-tuning-lab combat-tuning-lab" data-mode="rotation">
  <div class="curve-tuning-lab__viewport">
    <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter1/combat-tuning-lab.html#rotation" title="第一章互动练习 · 7 编排技能循环" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先达到题目目标，再逐步体验同一规则下的战斗。<a href="assets/formula-charts/chapter1/combat-tuning-lab.html#rotation" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /combat-lab:rotation -->

*提示：考虑技能CD和资源生成/消耗的平衡。*

<details>
<summary>参考答案</summary>

一个可行的最优序列是**G、S、F、G、F、S、F、F**：

| 时间段 | 动作 | 资源变化 | 结算伤害 |
| --- | --- | --- | --- |
| 0–2秒 | G | 2秒结束时0→3 | 200% |
| 2–3秒 | S | 2秒开始时3→0 | 500% |
| 3–4秒 | F | 保持0 | 100% |
| 4–6秒 | G | 6秒结束时0→3 | 200% |
| 6–7秒 | F | 保持3 | 100% |
| 7–8秒 | S | 7秒开始时3→0 | 500% |
| 8–9秒 | F | 保持0 | 100% |
| 9–10秒 | F | 保持0 | 100% |

总伤害=200%×2+500%×2+100%×4=1800%，循环DPS=180%基础伤害/秒。若基础伤害100，则总伤害1800、DPS180。

G的开始时刻为0、4秒，S为2、7秒，都满足CD。下一周期G从10秒开始、S从12秒开始，跨边界仍合法；资源也从0重新开始。

为什么这是最优：先生成资源后，S最早从2秒开始，5秒CD使它在10秒内最多用2次；资源闭合要求恰好配2次G。这些动作占用6秒，余下4秒最多安排4次F。少用一次S/G组合并改为3次F，只能得到300%而非700%，因此不能提高总伤害。

<!-- formula-chart:exercise-7-rotation -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/exercise-7-rotation.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-7-rotation" title="交互图表：练习7：伤害和资源都能闭合的10秒循环；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-7-rotation"><span>答案图解</span>G生成：2秒/+3资源/200%；S消耗：1秒/−3/500%；F填充：1秒/100%、无CD与资源消耗。<a class="formula-chart__open" href="assets/formula-charts/chapter1/exercise-7-rotation.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

**题目8：平衡性问题诊断**
某游戏中战士职业胜率只有42%，数据显示：
- 平均输出伤害：其他职业的85%
- 平均承受伤害：其他职业的60%
- 平均存活时间：其他职业的140%
- 技能使用频率：其他职业的70%

请分析问题所在并提出3个具体的数值调整方案。

<!-- combat-lab:diagnosis -->
<figure class="curve-tuning-lab combat-tuning-lab" data-mode="diagnosis">
  <div class="curve-tuning-lab__viewport">
    <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/chapter1/combat-tuning-lab.html#diagnosis" title="第一章互动练习 · 8 诊断战斗瓶颈" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先达到题目目标，再逐步体验同一规则下的战斗。<a href="assets/formula-charts/chapter1/combat-tuning-lab.html#diagnosis" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /combat-lab:diagnosis -->

*提示：考虑职业定位和实际表现的差距。*

<details>
<summary>参考答案</summary>

问题分析：
这些观察提示战士可能偏向生存、输出不足，但“平均承受伤害少”也可能来自被攻击次数、对手选择或统计窗口，不能直接当成减伤能力。技能使用频率低可能因为CD过长、资源不足、距离、控制或操作；42%胜率本身不能确定原因，也不能算出一个必然把胜率修到50%的伤害加成。

下面三项是需要验证的调整假设，不是同时上线的配方：

方案1（提升爆发）：
- 降低主要技能CD 20%
- 提升技能伤害系数15%
- 保持生存能力不变

方案2（提升持续输出）：
- 增加普攻伤害25%
- 增加资源回复速度30%
- 略微降低防御5%

方案3（机制优化）：
- 新增"受伤获得怒气"机制
- 怒气提供伤害加成（最高30%）
- 平衡总体数值，利用坦克优势

先按原因选择实验：若主要在等CD，才测方案1；若技能已亮却没资源，优先测资源供给；方案3还要防止“受伤越多输出越高”的正反馈。对照技能空等时间、资源缺口、分段DPS、击杀时间和各对局胜率，再决定是否采用。

实验室使用一个公开的教学模型说明瓶颈：普攻50DPS，技能500伤害、10秒CD、消耗30资源，每秒回复2.1资源。持续施放间隔为max(10,30/2.1)≈14.286秒，总DPS=50+500/14.286=85。仅降低CD20%仍被资源卡在14.286秒，持续DPS不变；同时提高回复30%，间隔变为max(8,30/2.73)≈10.989秒，总DPS≈95.5。

这个模型能解释“调错参数为什么无效”，不能预测真实胜率。回放中的初始资源、HP和敌人伤害均为已声明的教学参数，有限战斗内的爆发也不等于长期DPS。

<!-- formula-chart:exercise-8-diagnosis -->
<figure class="formula-chart formula-chart--interactive" data-formulas="">
  <div class="formula-chart__viewport">
    <iframe class="formula-chart__frame" src="assets/formula-charts/chapter1/exercise-8-diagnosis.svg" width="960" height="680" loading="lazy" aria-describedby="formula-chart-caption-exercise-8-diagnosis" title="交互图表：练习8：先找到瓶颈，再选择调控参数；悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>
  </div>
  <figcaption id="formula-chart-caption-exercise-8-diagnosis"><span>答案图解</span>教学模型：普攻50DPS，技能500/10秒，耗资源30、每秒回2.1；胜率42%仅是观察数据。<a class="formula-chart__open" href="assets/formula-charts/chapter1/exercise-8-diagnosis.svg" target="_blank" rel="noopener">单独打开图表</a></figcaption>
</figure>
</details>

## 常见陷阱与错误（Gotchas）

### 1. 伤害溢出问题

**问题描述**：攻击力过度超过防御力上限，导致防御属性失去意义。

**典型场景**：
- 后期玩家攻击力10000+，怪物防御力上限2000
- PVP中输出装玩家秒杀防御装玩家

**解决方案**：
1. 使用百分比减伤而非固定减伤
2. 设置伤害减免上限（如最高减免80%）
3. 引入穿透上限机制
4. 采用对数或平方根函数缓解数值膨胀

### 2. 属性稀释陷阱

**问题描述**：混淆绝对增量、相对增幅和资源成本，容易把某项属性误判为“几乎无用”。

**典型场景**：
- 暴击总倍率为2时，暴击率20%→30%和80%→90%都增加0.1倍基础伤害；相对提升分别为8.33%和5.56%，不能说绝对收益不同
- 减伤率增长变慢，不等于有效生命增长停止；还需看伤害模型、成本和其他生存来源

**解决方案**：
1. 设置软上限而非硬上限
2. 不同属性采用不同的收益曲线
3. 增加属性间的协同效应
4. 提供多维度的成长路径

### 3. 概率欺骗感知

**问题描述**：真实概率与玩家感知严重偏离，导致负面体验。

**典型场景**：
- "明明50%概率，为什么连续5次都失败？"
- "这个10%闪避为什么老是触发？"

**解决方案**：
1. 区分固定独立概率、PRD条件概率和长期触发率，按实际规则展示
2. 用完整历史记录和足够样本解释短期波动，不隐藏失败记录
3. 如实说明成功后重置、概率递增和保底规则，显示值与实际规则一致
4. 添加保底时重新标定长期率，并同时验证最长等待和玩家负担

### 4. 技能真空期

**问题描述**：所有技能都在CD中，玩家只能普攻，体验糟糕。

**典型场景**：
- 释放完一套技能后等待5-10秒
- 资源耗尽后的无力期

**解决方案**：
1. 错开技能CD设计
2. 提供低CD填充技能
3. 普攻也要有一定趣味性
4. 资源回复机制要平滑

### 5. 极端Build问题

**问题描述**：某些极端配装打破平衡，如纯输出秒人或纯防御不死。

**典型场景**：
- 全暴击装备100%暴击率
- 全防御装备99%减伤

**解决方案**：
1. 关键属性设置递减收益
2. 强制属性多样化（如装备提供多种属性）
3. 引入克制机制
4. PVP和PVE分离平衡

### 6. 数值可读性

**问题描述**：数值过大或过小，玩家难以理解和比较。

**典型场景**：
- 伤害数字：1,234,567
- 概率显示：0.003729%

**解决方案**：
1. 使用K、M、B等单位简化
2. 百分比保留1-2位小数
3. 用图形化展示代替纯数字
4. 相对值比绝对值更直观

### 调试技巧

1. **建立数值模拟器**：用Excel或Python搭建战斗模拟，快速验证公式

2. **对数坐标图**：发现指数增长等问题

3. **敏感度分析**：测试数值变化1%、5%、10%时的影响

4. **极限测试**：输入0、负数、极大值，检查公式鲁棒性

5. **玩家路径模拟**：模拟玩家1-100级的完整成长曲线

6. **A/B测试**：小范围测试数值改动的实际效果

记住：数值设计是迭代过程，没有完美的公式，只有适合的方案。保持数据驱动，倾听玩家反馈，持续优化。
