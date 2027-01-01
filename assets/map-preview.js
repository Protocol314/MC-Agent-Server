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
    dirt:0x935e32,oak_planks:0xc39c63,dark_oak_planks:0x70492b,unknown:0x21352f,
    grass_block: 0x8bc460, water: 0x378dda, andesite: 0x94a4a4, calcite: 0xc6d1cc,
    snow_block: 0xf1f7fa, stone_bricks: 0xa59f91, smooth_stone: 0xe6dcc4,
    cobblestone: 0x7c8585, polished_andesite: 0xb6b3a8, chiseled_stone_bricks: 0xd5d4c7,
    deepslate_bricks: 0x515971, bricks: 0xd26540, spruce_planks: 0xb87c3b,
    sea_lantern: 0xeaffef, white_wool: 0xfff8e1, yellow_wool: 0xffd54a,
    red_wool: 0xda4031, blue_wool: 0x3567db, yellow_terracotta: 0xf9b73e,
    bedrock:0x141925,stone:0x90969b,green_wool:0x639946,purple_wool:0x9550b2,orange_wool:0xff9133,
    coal_ore:0x3f454a,copper_ore:0xc78962,iron_ore:0xd7b093,gold_ore:0xf9da38,
    diamond_ore:0x59d9d4,emerald_ore:0x3ecb78
  };
  const kinds = {
    outside:['Outside build area','생성 구역 밖'],plan:['Plan only','계획도'],
    canal:['Canal','수로'],bed:['Soil','밭'],path:['Path','통로'],lamp:['Light','조명'],
    stair:['Stair','계단'],slope:['Terrace','언덕'],room:['Room','방'],wall:['Wall','벽'],
    water:['Basin','항만'],quay:['Quay','안벽'],pier:['Pier','부두'],marker:['Marker','표지'],
    roof:['Roof','옥상'],island:['Island','섬'],void:['Catch floor','추락 구역 바닥'],ore:['Seam','광맥'],
    tower:['Tower','탑'],gate:['Gate','관문'],district:['District','지구'],plot:['Lot','필지'],
    platform:['Platform','발판'],ring:['Ring','경계선'],arena:['Arena','경기장'],pillar:['Column','기둥'],
    tunnel:['Gallery below','지하 통로 위'],
    protected: ['Protected', '보호 구역'], ground: ['Grass', '초지'], high: ['Highlands', '고지대'],
    river: ['River', '강'], road: ['Road', '도로'], bridge: ['Bridge', '교량'],
    houses: ['House', '주택'], market: ['Market', '시장'], castle: ['Castle', '성'],
    quest_route: ['Quest route', '탐사 경로']
  };
  let terrain, view, profile, lastKey, timer, drag;
  let revision = 0;
  const ko = () => document.documentElement.lang === 'ko';
  const legacyPins = [...pins.children].map(p=>({id:p.textContent,feet:[Number(p.dataset.x),65,0]}));
  function translate() {
    if (!view || !terrain || root.hidden) return;
    const detailed=view.span<terrain.size;
    const factor=Number((terrain.size/view.span).toFixed(2));
    find('.view-mode').textContent = terrain.plan ? (ko()?'계획도 · 지형 미관측':'Plan · terrain unknown')
      : detailed ? (ko()?'생성 규칙 · 상세':'Generator · detail') : (ko()?'생성 규칙 · 개요':'Generator · overview');
    find('.view-zoom').textContent = factor+'× · '+canvas.width+' × '+canvas.height+' px';
    const tag=find('.probe-kind');
    if (tag.dataset.en) tag.textContent=ko()?tag.dataset.ko:tag.dataset.en;
  }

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
    find('.marker-list').hidden=name!=='ready' || !terrain.points?.length;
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
    const surveyed = !['outside','plan'].includes(point.kind);
    find('.probe-pos').textContent = 'X ' + x + (surveyed?'   Y '+point.y:'') + '   Z ' + z;
    find('.probe').title = surveyed?'minecraft:' + point.block:'';
  }

  // For a close-up draw every column. At larger scales sample up to 512²
  // evenly spaced columns, then re-sample the selected area on each zoom.
  async function draw(map, frame, ticket) {
    const {left, top, span} = frame;
    const width = Math.min(span, 512);
    const lookup = map.raster?.(frame,width);
    const stride = span / width;
    const image = new ImageData(width, width);
    const pixels = image.data;
    const heights = new Int16Array(width * width);
    const coords = Int32Array.from({length: width}, (_, i) => Math.floor(i*span/width));
    let start = performance.now();
    for (let row = 0; row < width; row++) {
      const z = top + coords[row];
      for (let col = 0; col < width; col++) {
        const x = left + coords[col];
        const index = row * width + col;
        const {y, block, kind} = lookup ? lookup(index) : map.at(x, z);
        heights[index] = y;
        const tint = kind==='outside' ? 0x23332a : kind==='tunnel' ? 0x5b9485 : colors[block] ?? 0x948c7b;
        // Hill shading from the north-west and a small, fixed per-block dither.
        const dy = row ? y - heights[index - width] : 0;
        const dx = col ? y - heights[index - 1] : 0;
        const grain = ((Math.imul(x, 0x3ad8025f) ^ Math.imul(z, 0x1e35a7bd)) >>> 28) - 7;
        const light = (kind==='plan' && (row%32===0 || col%32===0) ? 1.25 : 1) + clamp((dy * 0.16 + dx * 0.11) / stride, -0.35, 0.24) + grain / 240;
        const rise = block === 'grass_block' && kind!=='island' ? y - 64 : 0;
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
    inspect(left + Math.floor(span/2), top + Math.floor(span/2));
    translate();
  }

  function overlays({left, top, span}) {
    canvas.style.imageRendering = canvas.width <= canvas.clientWidth ? 'pixelated' : 'auto';
    const percent = units => (100 * units / span) + '%';
    const boxLayer=find('.box-layer');
    boxLayer.replaceChildren();
    function rect([x,z,u,v], cls) {
      if (u<=left || x>=left+span || v<=top || z>=top+span) return;
      const elem=document.createElement('div');
      elem.className=cls;
      Object.assign(elem.style,{left:percent(x-left),top:percent(z-top),width:percent(u-x),height:percent(v-z)});
      boxLayer.append(elem);
    }
    for (const b of terrain.protect) rect(b,'protected-area');
    for (const b of terrain.boxes || []) rect(b,'footprint');
    if (terrain.border) {
      const {center:[x,z],side_blocks:n}=terrain.border;
      rect([x-n/2,z-n/2,x+n/2,z+n/2],'border-line');
    }
    if (terrain.plan && left<=0 && top<=0 && left+span>0 && top+span>0) {
      const mark=document.createElement('i');
      mark.className='spawn-mark';
      mark.style.left=percent(-left);
      mark.style.top=percent(-top);
      boxLayer.append(mark);
    }
    grid.hidden=!find('#show-chunks').checked || span>4096;
    grid.style.backgroundSize = percent(16) + ' ' + percent(16);
    grid.style.backgroundPosition = (-left * canvas.clientWidth / span) + 'px '
      + (-top * canvas.clientHeight / span) + 'px';
    // Pick a power of two that leaves room for the label even on phones.
    const scale = 2 ** Math.ceil(Math.log2(span * 72 / canvas.clientWidth));
    const ruler = find('.map-scale');
    ruler.style.width = percent(scale);
    ruler.querySelector('b').textContent = scale;
    pins.replaceChildren();
    pins.hidden=false;
    const marks=profile==='quest' && span<=512 ? legacyPins : terrain.points || [];
    const placed=[];
    for (const [i,p] of marks.entries()) {
      const [x,,z]=p.feet;
      if (x<left || x>=left+span || z<top || z>=top+span) continue;
      const small=span*24/canvas.clientWidth;
      if (placed.some(([a,b])=>Math.abs(a-x)<small && Math.abs(b-z)<small)) continue;
      placed.push([x,z]);
      const pin=document.createElement('i');
      pin.textContent=profile==='quest' ? p.id : p.optional ? '+' : String(i+1);
      if (profile!=='quest') pin.className=p.optional===undefined?'site-pin':p.optional?'optional':'required';
      pin.style.left=percent(x+.5-left);
      pin.style.top='calc('+percent(z+.5-top)+' - 10px)';
      pins.append(pin);
    }
    find('[data-action=fit]').setAttribute('aria-pressed', String(span === terrain.size));
  }

  function frame(size, x, z, span) {
    span=clamp(Math.round(span),32,size);
    const [a,b]=terrain.center || [0,0];
    const origin=(point,center)=>{
      const edge=center-Math.floor(size/2);
      return clamp(Math.round(point-span/2),edge,edge+size-span);
    };
    return {left:origin(x,a),top:origin(z,b),span};
  }

  // A new setting cancels both pending builds and unfinished canvas frames.
  // Game version and backup interval do not change the generator's layout.
  function update(settings, type, projection) {
    const key=settings && MCMapModel.stringify({...settings,minecraft_version:'',backup_hours:0,type});
    root.hidden=false;
    if (key===lastKey && type===profile && root.dataset.state!=='error') return;
    const reset=type!==profile || !terrain || terrain.size!==(projection?.size ?? settings?.size)
      || String(terrain.center)!==String(projection?.center);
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
    const natural=type==='survival' || settings.terrain==='natural';
    if (natural && !projection) projection=MCMapLayout.build(settings,[],[],false);
    root.dataset.plan=String(!!projection?.plan);
    find('#terrain-help').hidden=!!projection?.plan;
    find('.plan-help').hidden=!projection?.plan;
    const switches=new Set(settings.features || []);
    if (projection?.doors.length) switches.add('houses');
    if (projection?.points[0]?.optional!==undefined) switches.add('quest_route');
    for (const kind of projection?.kinds || []) {
      if (kind==='water' || kind==='canal') switches.add('river');
      if (kind==='road') switches.add('roads');
      switches.add(kind);
    }
    const focus = find('[data-action=focus]');
    focus.firstElementChild.hidden = quest;
    focus.lastElementChild.hidden = !quest;
    for (const item of root.querySelectorAll('[data-if]')) {
      item.hidden = !item.dataset.if.split(' ').some(key => switches.has(key));
    }
    timer = setTimeout(async () => {
      try {
        const map = projection || await globalThis.MCMapTerrain.build({...settings,seed:String(settings.seed)});
        map.protect ??= (settings.protected_chunks||[]).map(r=>r.map(n=>16*n));
        map.border=settings.play_border;
        if (ticket !== revision) return;
        terrain=map;
        if (reset || !view || natural) view = frame(map.size, ...(map.center||[0,0]), map.size);
        await draw(map, view, ticket);
      } catch {
        if (ticket === revision) state('error');
      }
    }, 40);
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
      case 'fit': return move(...(terrain.center||[0,0]), terrain.size);
      case 'focus':
        if (terrain.focus) {
          const [a,b,n]=terrain.focus;
          if (n<terrain.size) return move(a,b,n);
          const [x,,z]=terrain.points[0]?.feet || [a,65,b];
          return move(x,z,Math.min(128,terrain.size/2));
        }
        return profile === 'quest' ? move(52, 0, 144) : move(0, 0, Math.min(128, terrain.size / 2));
      case 'in': return move(x, z, span / 2);
      case 'out': return move(x, z, span * 2);
      case 'ArrowLeft': return move(x - step, z, span);
      case 'ArrowRight': return move(x + step, z, span);
      case 'ArrowUp': return move(x, z - step, span);
      case 'ArrowDown': return move(x, z + step, span);
    }
  }
  for (const button of buttons) button.onclick = () => navigate(button.dataset.action);
  find('#show-chunks').onchange = event => { grid.hidden = !event.target.checked || !view || view.span>4096; };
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
  function focus(x,z) {
    if (!terrain) return;
    move(x,z,64);
    canvas.focus();
  }
  return {update,translate,focus};
})();
