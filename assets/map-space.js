// Project half-open block boxes onto chunks and regions without allocating a map.
globalThis.MCMapSpace = (() => {
  'use strict';
  const project = ([x,z,u,v], scale) =>
    [Math.floor(x/scale), Math.floor(z/scale), Math.ceil(u/scale), Math.ceil(v/scale)];
  const area = boxes => boxes.reduce((n, [x,z,u,v]) => n+(u-x)*(v-z), 0);

  function difference(areas, cuts = []) {
    const events = new Map();
    for (const [group, boxes] of [areas, cuts].entries()) {
      for (const [x,z,u,v] of boxes) {
        for (const [row, amount] of [[z,1],[v,-1]]) {
          if (!events.has(row)) events.set(row, []);
          events.get(row).push([group,x,u,amount]);
        }
      }
    }
    const result = [], edges = new Map();
    const stops = [...events.keys()].sort((a,b) => a-b);
    for (let i = 0; i+1 < stops.length; i++) {
      const z = stops[i];
      for (const [group,x,u,amount] of events.get(z)) {
        for (const [pos, weight] of [[x,amount],[u,-amount]]) {
          const pair = edges.get(pos) || [0,0];
          pair[group] += weight;
          if (pair[0] || pair[1]) edges.set(pos, pair);
          else edges.delete(pos);
        }
      }
      let start = null, inside = 0, excluded = 0;
      for (const x of [...edges.keys()].sort((a,b) => a-b)) {
        const [enter, leave] = edges.get(x);
        inside += enter;
        excluded += leave;
        if (inside && !excluded) start ??= x;
        else if (start !== null) {
          result.push([start,z,x,stops[i+1]]);
          start = null;
        }
      }
    }
    return result;
  }

  function summary(spec) {
    const cuts = spec.protected_chunks || [];
    const boxes = spec.build_areas
      ? spec.build_areas.map(({origin:[x,z], width, depth}) => [x,z,x+width,z+depth])
      : spec.size ? [[-spec.size/2,-spec.size/2,spec.size/2,spec.size/2]] : [];
    const requested = area(difference(boxes));
    const columns = area(difference(boxes, cuts.map(rect => rect.map(n => n*16))));
    const touched = boxes.map(b => project(b,16));
    const available = difference(touched, cuts);
    const chunks = area(available);
    const regions = area(difference(available.map(b => project(b,32))));
    return {
      columns_requested:requested, columns, columns_excluded:requested-columns,
      columns_preserved:chunks*256-columns, chunks, regions, protected:area(difference(touched))-chunks,
      minimum_bytes:chunks*4096 + regions*8192
    };
  }

  function budget(spec, totals=summary(spec)) {
    const {reserve, sectors}=globalThis.MCMapCatalog.limits;
    const {chunks, regions}=totals;
    const growth=4096*sectors*chunks + 8192*regions;
    const temporary=chunks ? 8192+4096*sectors*Math.min(chunks,1024) : 0;
    let border_chunks=0;
    if (spec.play_border) {
      const {center:[x,z],side_blocks:n}=spec.play_border;
      border_chunks=area([project([2*x-n,2*z-n,2*x+n,2*z+n],32)]);
    }
    return {free_required_mb:Math.ceil((reserve + 3*growth + temporary)/1048576),border_chunks};
  }

  function show(node, spec) {
    node.hidden = !spec;
    if (!spec) return;
    const totals = summary(spec);
    if (spec.deployment_format) Object.assign(totals,budget(spec,totals));
    for (const slot of node.querySelectorAll('[data-metric]')) {
      const key = slot.dataset.metric;
      const value = totals[key];
      const hide = value===undefined || key==='border_chunks' && !spec.play_border;
      slot.hidden=slot.previousElementSibling.hidden=hide;
      if (hide) continue;
      slot.textContent = key === 'minimum_bytes'
        ? (value / 1048576).toLocaleString('en-US', {maximumFractionDigits:3}) + ' MiB'
        : value.toLocaleString('en-US');
    }
  }
  return {summary, budget, show};
})();
