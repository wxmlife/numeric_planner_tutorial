// Verify the 49 upgrades independently of the daily replay.
'use strict';
const assert = require('node:assert/strict');
require('../html/assets/chapter2-pace.js');
const model = globalThis.GrowthModels[1];
const example = model.run(model.preset);
const initial = model.run(model.defaults);
const answers = r => r.quiz.map(q => q[1]);
assert.deepEqual(answers(initial), [16560, 38]);
assert.deepEqual(answers(example), [12600, 30]);
assert.equal(example.frames[1].meters[0][1], 10);
assert.equal(example.frames.at(-1).meters[1][1], 378000);
assert.ok(example.checks.every(([ok]) => ok));
assert.equal(initial.checks[0][0], false);
const faster = model.run({...model.preset, late:0});
assert.deepEqual(example.charts[0].series[0].points.slice(0,29),faster.charts[0].series[0].points.slice(0,29));
assert.deepEqual(example.charts[0].series[0].points[29],[30,6940]);
assert.equal(faster.checks[0][0],true,'the original target allows finishing earlier');
assert.equal(faster.checks[1][0],false,'the optional pacing challenge is stricter');

const extremes = Array.from({length: 2**model.controls.length}, (_, mask) =>
    Object.fromEntries(model.controls.map(({key,min,max}, i) => [key, mask & (1<<i) ? max : min])));
for(const params of [model.preset, model.defaults, ...extremes]) {
    const {base,slope,late,rate}=params;
    const cost = n => n*base + slope*n*(n-1)/2 + late*Math.max(0,n-29)*Math.max(0,n-28)/2;
    const r=model.run(params);
    const days=Math.ceil(cost(49)/(rate*2));
    assert.equal(r.charts[0].series[0].points.length,49);
    assert.deepEqual(answers(r),[cost(9),days]);
    assert.equal(r.frames.length,days+1);
    for(const [day,frame] of r.frames.entries()){
        const xp=Math.min(cost(49),day*rate*2);
        const level=frame.meters[0][1];
        assert.equal(frame.meters[1][1],xp);
        assert.ok(xp>=cost(level-1) && (level===50 || xp<cost(level)));
        assert.deepEqual(r.charts[1].series[0].points[day],[day,level]);
        assert.equal(frame.focus[1],day);
        assert.equal(level===50,day===days);
    }
}
console.log('Chapter 2 exercise 1: daily XP carry, level thresholds, replay and extremes passed.');
