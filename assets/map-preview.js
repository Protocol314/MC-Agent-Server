// Interactive, local surface map for the bounded designs in the map editor.
globalThis.MCMapPreview = (() => {
  'use strict';
  const root = document.getElementById('terrain-preview');
  const find = selector => root.querySelector(selector);
  const canvas = find('canvas');
  const layers = find('.map-layers');
  const grid = find('.chunk-grid');
  const pins = find('.trail-pins');
  const notice = find('.map-notice');
  const buttons = [...root.querySelectorAll('[data-action]')];
  const clamp = (v, low, high) => Math.max(low, Math.min(high, v));
  const colors = {
    grass_block: 0x8bc460, water: 0x378dda, andesite: 0x94a4a4, calcite: 0xc6d1cc,
    snow_block: 0xf1f7fa, stone_bricks: 0xa59f91, smooth_stone: 0xe6dcc4,
    cobblestone: 0x7c8585, polished_andesite: 0xb6b3a8, chiseled_stone_bricks: 0xd5d4c7,
    deepslate_bricks: 0x515971, bricks: 0xd26540, spruce_planks: 0xb87c3b,
    sea_lantern: 0xeaffef, white_wool: 0xfff8e1, yellow_wool: 0xffd54a,
    red_wool: 0xda4031, blue_wool: 0x3567db, yellow_terracotta: 0xf9b73e
  };
  const kinds = {
    protected: ['Protected', '보호 구역'], ground: ['Grass', '초지'], high: ['Highlands', '고지대'],
    river: ['River', '강'], road: ['Road', '도로'], bridge: ['Bridge', '교량'],
    houses: ['House', '주택'], market: ['Market', '시장'], castle: ['Castle', '성'],
    quest_route: ['Quest route', '탐사 경로']
  };
  let terrain, view, profile, lastKey, timer, drag;
  let revision = 0;

  function state(name) {
    root.dataset.state = name;
    root.setAttribute('aria-busy', String(name === 'rendering'));
    notice.hidden = name === 'ready';
    for (const label of notice.children) label.hidden = label.dataset.state !== name;
    for (const button of buttons) {
      const action = button.dataset.action;
      button.disabled = name !== 'ready' || (action === 'out' && view.span === terrain.size)
        || (action === 'in' && view.span === 32);
    }
    layers.hidden = name !== 'ready';
    if (name !== 'ready') {
      find('.probe-kind').hidden = true;
      find('.probe-pos').textContent = '';
    }
  }

  function inspect(x, z) {
    const point = terrain.at(x, z);
    if (!point) return;
    const kind = point.kind === 'ground' && point.y >= 85 ? 'high' : point.kind;
    const label = find('.probe-kind');
    label.hidden = false;
    [label.dataset.en, label.dataset.ko] = kinds[kind];
    label.textContent = label.dataset[document.documentElement.lang];
    find('.probe-pos').textContent = 'X ' + x + '   Y ' + point.y + '   Z ' + z;
    find('.probe').title = 'minecraft:' + point.block;
  }

  // For a close-up draw every column. At larger scales sample up to 1024²
  // evenly spaced columns, then re-sample the selected area on each zoom.
  async function draw(map, frame, ticket) {
    const {left, top, span} = frame;
    const width = Math.min(span, 1024);
    const stride = span / width;
    const image = new ImageData(width, width);
    const pixels = image.data;
    const heights = new Uint8Array(width * width);
    const coords = Int16Array.from({length: width}, (_, i) => Math.floor(i * stride));
    let start = performance.now();
    for (let row = 0; row < width; row++) {
      const z = top + coords[row];
      for (let col = 0; col < width; col++) {
        const x = left + coords[col];
        const index = row * width + col;
        const {y, block} = map.at(x, z);
        heights[index] = y;
        const tint = colors[block];
        // Hill shading from the north-west and a small, fixed per-block dither.
        const dy = row ? y - heights[index - width] : 0;
        const dx = col ? y - heights[index - 1] : 0;
        const grain = ((Math.imul(x, 0x3ad8025f) ^ Math.imul(z, 0x1e35a7bd)) >>> 28) - 7;
        const light = 1 + clamp((dy * 0.16 + dx * 0.11) / stride, -0.35, 0.24) + grain / 240;
        const rise = block === 'grass_block' ? y - 64 : 0;
        const i = index * 4;
        pixels[i] = ((tint >> 16) - 4.4 * rise) * light;
        pixels[i+1] = (((tint >> 8) & 255) - 3.2 * rise) * light;
        pixels[i+2] = ((tint & 255) - rise * 0.85) * light;
        pixels[i+3] = 255;
      }
      if (row % 16 === 15 && performance.now() - start > 8) {
        await new Promise(requestAnimationFrame);
        if (ticket !== revision) return;
        start = performance.now();
      }
    }
    if (ticket !== revision) return;
    canvas.width = canvas.height = width;
    canvas.getContext('2d', {alpha: false}).putImageData(image, 0, 0);
    canvas.classList.toggle('zoomed', span < map.size);
    overlays(frame);
    state('ready');
    inspect(left + span / 2, top + span / 2);
  }

  function overlays({left, top, span}) {
    canvas.style.imageRendering = canvas.width <= canvas.clientWidth ? 'pixelated' : 'auto';
    const percent = units => (100 * units / span) + '%';
    const reserve = find('.protected-area');
    reserve.style.left = percent(-16 - left);
    reserve.style.top = percent(-16 - top);
    reserve.style.width = reserve.style.height = percent(32);
    grid.style.backgroundSize = percent(16) + ' ' + percent(16);
    grid.style.backgroundPosition = (-left * canvas.clientWidth / span) + 'px '
      + (-top * canvas.clientHeight / span) + 'px';
    // Pick a power of two that leaves room for the label even on phones.
    const scale = 2 ** Math.ceil(Math.log2(span * 72 / canvas.clientWidth));
    const ruler = find('.map-scale');
    ruler.style.width = percent(scale);
    ruler.querySelector('b').textContent = scale;
    pins.hidden = profile !== 'quest' || span > 512;
    for (const pin of pins.children) {
      const x = Number(pin.dataset.x);
      pin.style.left = percent(x + 0.5 - left);
      pin.style.top = 'calc(' + percent(0.5 - top) + ' - 10px)';
      pin.hidden = x < left || x >= left + span || top > 0 || top + span <= 0;
    }
    find('[data-action=fit]').setAttribute('aria-pressed', String(span === terrain.size));
  }

  function frame(size, x, z, span) {
    span = clamp(Math.round(span / 2) * 2, 32, size);
    const origin = center => clamp(Math.round(center - span / 2), -size / 2, size / 2 - span);
    return {left: origin(x), top: origin(z), span};
  }

  // A new setting cancels both pending builds and unfinished canvas frames.
  // Game version and backup interval do not change the generator's layout.
  function update(settings, type) {
    const key = settings && JSON.stringify([type, settings.size, settings.seed, settings.features]);
    root.hidden = type === 'survival';
    if (key === lastKey && type === profile) return;
    const reset = type !== profile || terrain?.size !== settings?.size;
    lastKey = key;
    profile = type;
    const ticket = ++revision;
    clearTimeout(timer);
    endDrag();
    if (root.hidden || !settings) {
      state('invalid');
      terrain = view = null;
      canvas.width = canvas.width;
      return;
    }
    state('rendering');
    const quest = type === 'quest';
    const focus = find('[data-action=focus]');
    focus.firstElementChild.hidden = quest;
    focus.lastElementChild.hidden = !quest;
    for (const item of root.querySelectorAll('[data-if]')) {
      item.hidden = !item.dataset.if.split(' ').some(key => settings.features.includes(key));
    }
    timer = setTimeout(async () => {
      try {
        const map = await globalThis.MCMapTerrain.build(settings);
        if (ticket !== revision) return;
        terrain = map;
        if (reset) view = frame(map.size, 0, 0, map.size);
        await draw(map, view, ticket);
      } catch {
        if (ticket === revision) state('error');
      }
    }, 65);
  }

  function move(x, z, span) {
    if (root.dataset.state !== 'ready') return;
    const next = frame(terrain.size, x, z, span);
    if (next.left === view.left && next.top === view.top && next.span === view.span) return;
    view = next;
    state('rendering');
    const ticket = ++revision;
    draw(terrain, view, ticket).catch(() => {
      if (ticket === revision) state('error');
    });
  }

  function navigate(action) {
    if (root.dataset.state !== 'ready') return;
    const {left, top, span} = view;
    const x = left + span / 2, z = top + span / 2;
    const step = Math.max(1, Math.round(span / 8));
    switch (action) {
      case 'fit': return move(0, 0, terrain.size);
      case 'focus': return profile === 'quest' ? move(52, 0, 144) : move(0, 0, Math.min(128, terrain.size / 2));
      case 'in': return move(x, z, span / 2);
      case 'out': return move(x, z, span * 2);
      case 'ArrowLeft': return move(x - step, z, span);
      case 'ArrowRight': return move(x + step, z, span);
      case 'ArrowUp': return move(x, z - step, span);
      case 'ArrowDown': return move(x, z + step, span);
    }
  }
  for (const button of buttons) button.onclick = () => navigate(button.dataset.action);
  find('#show-chunks').onchange = event => { grid.hidden = !event.target.checked; };
  canvas.onkeydown = event => {
    const action = ({'+': 'in', '=': 'in', '-': 'out', Home: 'fit'})[event.key];
    if (!action && !event.key.startsWith('Arrow')) return;
    event.preventDefault();
    navigate(action || event.key);
  };
  function location(event) {
    const rect = canvas.getBoundingClientRect();
    const unit = view.span / rect.width;
    return [view.left + Math.floor((event.clientX - rect.left) * unit),
            view.top + Math.floor((event.clientY - rect.top) * unit)];
  }
  function endDrag() {
    drag = null;
    canvas.style.transform = layers.style.transform = '';
  }
  canvas.onpointerdown = event => {
    if (!event.isPrimary || event.button !== 0 || root.dataset.state !== 'ready') return;
    drag = {x: event.clientX, z: event.clientY};
    canvas.setPointerCapture(event.pointerId);
  };
  canvas.onpointermove = event => {
    if (!event.isPrimary || root.dataset.state !== 'ready') return;
    if (!drag) return inspect(...location(event));
    if (view.span < terrain.size) {
      const shift = 'translate(' + (event.clientX - drag.x) + 'px,' + (event.clientY - drag.z) + 'px)';
      canvas.style.transform = layers.style.transform = shift;
    }
  };
  canvas.onpointercancel = endDrag;
  canvas.onlostpointercapture = endDrag;
  canvas.onpointerup = event => {
    if (!drag || !event.isPrimary) return;
    const dx = event.clientX - drag.x, dz = event.clientY - drag.z;
    endDrag();
    if (root.dataset.state !== 'ready') return;
    const {left, top, span} = view;
    if (Math.hypot(dx, dz) < 5) {
      const [x, z] = location(event);
      inspect(x, z);
      if (span > 32) move(x, z, span / 2);
    } else {
      const unit = span / canvas.clientWidth;
      move(left + span / 2 - dx * unit, top + span / 2 - dz * unit, span);
    }
  };
  new ResizeObserver(() => {
    if (!root.hidden && root.dataset.state === 'ready') overlays(view);
  }).observe(canvas);
  return {update};
})();
