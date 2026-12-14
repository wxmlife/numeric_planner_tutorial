// Run with node tests/test_chapter2_advanced.cjs
const assert = require('node:assert/strict');
require('../html/assets/chapter2-advanced.js');
const models = globalThis.GrowthModels;
function sample(id, changes = {}) {
    return models[id].run({...models[id].preset, ...changes});
}
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-8, a + ' vs ' + b);
const passed = result => result.checks.every(([ok]) => ok);

for (const [id, model] of Object.entries(models)) {
    assert.ok(!passed(model.run(model.defaults)), 'unsolved starting point ' + id);
    assert.ok(passed(sample(id)), 'example ' + id);
    // All control extrema must yield usable charts and valid player progress meters.
    for (const field of model.controls) {
        for (const value of [field.min, field.max]) {
            const result = sample(id, {[field.key]:value});
            assert.equal(result.charts.length, 2);
            for (const chart of result.charts) {
                if (chart.type === 'bar') {
                    chart.bars.forEach(([,n]) => assert.ok(n >= 0 && n <= chart.max));
                } else {
                    chart.series.forEach(s => s.points.forEach(pair => assert.ok(pair.every(Number.isFinite))));
                }
            }
            for (const frame of result.frames) {
                assert.equal(frame.meters.length, 2);
                frame.meters.forEach(([,n,cap]) => assert.ok(n >= 0 && n <= cap && Number.isFinite(cap)));
            }
            result.quiz.forEach(([,n]) => assert.ok(Number.isFinite(n)));
        }
    }
}

const expansion = sample(5);
assert.equal(expansion.frames.length, 21);
assert.deepEqual(expansion.quiz.slice(0, 2).map(q => q[1]), [350, 180]);
close(expansion.quiz[2][1], 1000 * Math.log10(19));
const growth = expansion.charts[0].series[1].points.map(p => p[1]);
const gains = expansion.charts[1].series[0].points;
assert.equal(gains.length, 20);
gains.forEach(([i, n]) => close(n, growth[i] - growth[i-1]));
assert.ok(!passed(sample(5, {limit:0})), 'log alone remains unbounded');
const capped = sample(5, {limit:1});
assert.equal(capped.charts[1].series[0].points.at(-1)[1], 0);
assert.ok(!passed(capped), 'early plateau');

const routes = sample(6);
const shares = routes.charts[0].bars.map(b => b[1]);
assert.deepEqual(shares, [60, 30, 10]);
assert.deepEqual(sample(6, {power:30, speed:15, magic:5}).charts[0].bars, routes.charts[0].bars);
const yields = routes.charts[1].bars.map(b => b[1]);
close(yields[0], 1000 * (1 + .3 / 1.1));
close(yields[1], 1375);
close(yields[2], 1500);
assert.equal(routes.frames[1].meters[0][1], 9500);
assert.equal(routes.frames[7].meters[1][1], 1);
assert.equal(routes.frames[8].meters[1][1], 0);
close(routes.frames[8].meters[0][1], (8000 + 7 * 1500) * .8 + yields[0]);
assert.ok(!passed(sample(6, {power:100, speed:0, magic:0, bonus:.6})));
assert.ok(!passed(sample(6, {power:10, speed:10, magic:10})));
assert.ok(!passed(sample(6, {keep:100})));

const rebirth = sample(7, {rounds:80});
const pct = rebirth.charts[0].series;
assert.equal(pct[0].points[10][1], 60);
assert.equal(pct[0].points[11][1], 59);
assert.equal(pct[2].points[71][1], -1);
assert.equal(pct[0].points[71][1], 10);
close(pct[1].points[10][1], Math.sqrt(10)*10);
assert.equal(pct[1].points[80][1], 35);
assert.equal(rebirth.frames[10].meters[0][1], 1333);
assert.equal(rebirth.frames[11].meters[0][1], 1478);
assert.equal(sample(7).quiz[0][1], 145);
assert.ok(!passed(sample(7, {base:50})));
assert.ok(!passed(sample(7, {cap:100})));
assert.ok(!passed(sample(7, {floor:0})));

const diagnosis = sample(8);
assert.equal(diagnosis.frames.length, 41);
assert.deepEqual(diagnosis.frames[0].meters.map(m => m[1]), [10, 30]);
assert.deepEqual(diagnosis.frames[40].meters.map(m => m[1]), [70, 80]);
assert.deepEqual(diagnosis.charts[1].bars.map(b => b[1]), [4, 14, 14, 24]);
assert.equal(sample(8, {bridge:0, catchup:0}).quiz[0][1], 6);
assert.equal(sample(8, {paid:1, catchup:100}).quiz[1][1], 0);
assert.ok(!passed(sample(8, {goals:0})));
assert.ok(!passed(sample(8, {unlock:40})));
for (const frame of diagnosis.frames) assert.doesNotMatch(frame.text, /留存率|流失率|在线时长/);
console.log('Chapter 2 exercises 5–8: examples, guardrails, edge values, charts, worksheets and progression passed.');
