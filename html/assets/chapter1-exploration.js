(() => {
    'use strict';

    // 保留初始图的结构、标签和量程，仅更新本次试验的读数。
    const number = value => String(Number(value.toFixed(2)));

    window.updateExploration = (mode, values, result) => {
        const chart = document.getElementById(mode + '-comparison');
        const read = (name, text) => {
            chart.querySelector('[data-figure-key="' + name + '"]').textContent = text;
        };
        const bar = (key, value) => {
            const row = chart.querySelector('[data-bar="' + key + '"]');
            row.querySelector('.explore-track span').style.width = (value ?? 0) * 100 / row.dataset.max + '%';
            row.querySelector('strong').textContent = value == null ? '不会到达' : number(value) + row.dataset.unit;
        };

        if (mode === 'equipment') {
            bar('a', result.expected_a);
            bar('b', result.expected_b);
            bar('miss', (1 - result.probability3) * 100);
        } else if (mode === 'cooldown') {
            const dots = result.events.filter(event => event.skill).map(({time}) => {
                const dot = document.createElement('span');
                dot.style.left = time / 30 * 100 + '%';
                const label = document.createElement('strong');
                label.className = 'reading';
                label.textContent = number(time);
                dot.append(label);
                return dot;
            });
            chart.querySelector('.explore-casts').replaceChildren(...dots);
            bar('window', result.finite_damage / 30);
            bar('total', result.total_dps);
        } else if (mode === 'weights') {
            bar('expected', result.expected);
            read('atk', result.atk);
            read('crit', number(result.crit * 100) + '%');
        } else if (mode === 'prd') {
            result.hazards.forEach((p, i) => bar(i + 1, i < result.actual_cap ? p * 100 : null));
        } else if (mode === 'rotation') {
            const blocks = result.events.map(({action, start, end}) => {
                const block = document.createElement('span');
                block.dataset.move = action;
                block.style.gridColumn = 'span ' + (end - start);
                block.textContent = action;
                return block;
            });
            for (let i = result.duration; i < 10; i++) {
                const space = document.createElement('span');
                space.setAttribute('aria-hidden', 'true');
                blocks.push(space);
            }
            chart.querySelector('.explore-actions').replaceChildren(...blocks);
            read('free', 10 - result.duration);
            read('resource', result.resource);
        } else if (mode === 'diagnosis') {
            bar('dps', result.dps);
            bar('interval', result.interval);
            read('cd', number(result.cd));
            read('charge', number(30 / result.regen));
        }
    };
})();
