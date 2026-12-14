// Run with node tests/test_chapter2_basics.cjs. Exercises work without a DOM.
'use strict';
const assert = require('node:assert/strict');
require('../html/assets/chapter2-basics.js');
const {2: attack, 3: power, 4: materials} = globalThis.GrowthModels;
const passed = result => result.checks.every(([ok]) => ok);
const answers = result => result.quiz.map(([, value]) => value);
const extremes = model => Array.from({length: 2 ** model.controls.length}, (_, mask) =>
    Object.fromEntries(model.controls.map(({key, min, max}, i) => [key, (mask >> i) & 1 ? max : min])));

for (const model of [attack, power, materials]) {
    assert.ok(passed(model.run(model.preset)), model.name);
    assert.ok(!passed(model.run(model.defaults)), model.name);
    for (const values of [model.defaults, model.preset, ...extremes(model)]) {
        const result = model.run(values);
        assert.equal(result.charts.length, 2);
        for (const chart of result.charts) {
            const pairs = chart.type === 'line' ? chart.series.flatMap(s => s.points) : chart.bars;
            assert(pairs.every(([, value]) => Number.isFinite(value) && value >= 0), model.name);
        }
        for (const frame of result.frames) {
            assert.equal(frame.meters.length, 2);
            assert(frame.meters.every(([, n, max]) => n >= 0 && n <= max && max > 0), frame.text);
        }
    }
}

const target = attack.run(attack.preset);
assert.deepEqual(answers(target), [1180, 1630, 2119]);
assert.deepEqual(target.charts[1].bars.map(([, n]) => n), [100, 1180, 350, 489]);
assert.equal(target.frames.length, 60);
const [before, after] = target.charts[0].series.map(s => s.points.map(([, value]) => value));
assert.deepEqual([before[0],after[0]],[100,130]);
for (let i = 1; i < 60; i++) {
    const extra = ({20: 50, 40: 100, 60: 200})[i + 1] || 0;
    assert.equal(before[i] - before[i-1], 20 + extra);
    assert.equal(after[i] - after[i-1], (20 + extra) * 1.3);
    assert.equal(target.frames[i].text.includes('突破'), extra > 0);
}
assert.deepEqual(attack.run({...attack.preset, level: 20}).frames, target.frames, 'inspecting a level does not advance replay');
assert.deepEqual(answers(attack.run({level: 50, growth: 11, gear: 5})), [649,1099,1153.95]);
assert.deepEqual(answers(attack.run({...attack.preset, gear: 0})), [1180,1630,1630]);

const scores = power.run(power.preset);
assert.deepEqual(answers(scores), [2180,7300,74000]);
assert.deepEqual(scores.charts[1].bars.map(([, n]) => n), [2000,1200,2000,600,1500]);
for (const v of [power.defaults, power.preset, ...extremes(power)]) {
    const result = power.run(v);
    assert.deepEqual(result.frames.slice(1).map(f => f.meters[1][1]), [2100,23000,375000], 'scoring weights must not affect hit damage');
    assert.deepEqual(result.frames.slice(1).map(f => f.meters[0][1]), answers(result));
    assert.equal(passed(result), Object.values(v).every(n => n > 0) && answers(result).every(cp => cp >= 1000 && cp <= 100000));
}
const low = {atk: 1, def: 1, hp: 0.1, crit: 2000, mult: 200};
const high = {atk: 1, def: 1, hp: 0.17, crit: 4000, mult: 1000};
assert.equal(answers(power.run(low))[0], 1000);
assert.equal(answers(power.run(high))[2], 100000);
assert(passed(power.run(low)) && passed(power.run(high)));
assert(!passed(power.run({...low, hp: 0.09})));
assert(!passed(power.run({...high, hp: 0.18})));

const plan = materials.run(materials.preset);
assert.deepEqual(plan.charts[1].bars.map(([, n]) => n), [6,7,8,11,16]);
assert.deepEqual(answers(plan), [21,48]);
assert.deepEqual(plan.charts[0].series.map(s => s.points.map(([, n]) => n)), [
    [6,12,19,28,40], [5,13,21,30,41], [2,8,18,32,48]
]);
for (const v of [materials.preset, materials.defaults, ...extremes(materials)]) {
    const result = materials.run(v);
    const recipes = [[v.first,10,1],[60,v.second,3],[70,v.third,5],[90,18,v.fourth],[120,22,v.fifth]];
    const days = [];
    let stage = 0;
    for (const [day, frame] of result.frames.entries()) {
        if (frame.meters[0][1] > stage) {
            days.push(day);
            stage++;
        }
        if (day === 0) continue;
        const stock = [day * 10, day * 2, Math.floor(day / 2)];
        for (const recipe of recipes.slice(0, stage)) recipe.forEach((qty, i) => stock[i] -= qty);
        assert(stock.every(n => n >= 0 && Number.isInteger(n)));
        assert(frame.text.includes(`普通 ${stock[0]}、稀有 ${stock[1]}、史诗 ${stock[2]}。`));
        if (stage < 5) assert(recipes[stage].some((n, i) => n > stock[i]), 'breakthrough as soon as all materials arrive');
    }
    assert.equal(stage, 5);
    assert.equal(days[4], result.frames.length - 1);
    assert.deepEqual([days[2], days[4]], answers(result));
    assert.deepEqual(days.map((day, i) => day - (days[i-1] || 0)), result.charts[1].bars.map(([, n]) => n));
}
console.log('Chapter 2 exercises 2–4: upgrade order, score samples, combat invariance, daily inventory, slider boundaries and presets passed.');
