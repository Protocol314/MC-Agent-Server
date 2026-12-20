// Topmost blocks of the bounded generators in mcagent/world. Coordinates are
// Overworld blocks, +X east and +Z south. No chunks or saves are constructed.
(() => {
  'use strict';

  const blocks = Object.freeze([
    'air', 'bedrock', 'stone', 'dirt', 'grass_block', 'water', 'stone_bricks',
    'andesite', 'cobblestone', 'polished_andesite', 'smooth_stone', 'spruce_planks',
    'dark_oak_planks', 'oak_planks', 'white_terracotta', 'yellow_terracotta',
    'red_terracotta', 'bricks', 'glass', 'sea_lantern', 'red_wool', 'white_wool',
    'blue_wool', 'yellow_wool', 'deepslate_bricks', 'chiseled_stone_bricks',
    'snow_block', 'calcite', 'tuff'
  ]);
  const {abs, min, max, floor, sin} = Math;
  const wool = ['red_wool', 'blue_wool', 'yellow_wool'];
  const roofs = ['bricks', 'deepslate_bricks', 'spruce_planks'];
  const ruinsX = 104;
  const surface = (y, block, kind) => Object.freeze({y, block, kind});
  const reserved = surface(64, 'grass_block', 'protected');
  const road = [surface(64, 'smooth_stone', 'road'), surface(64, 'stone_bricks', 'road')];
  const deck = surface(64, 'spruce_planks', 'bridge');
  const rail = surface(65, 'stone_bricks', 'bridge');
  const water = surface(62, 'water', 'river');
  const soil = [];

  function ground(y) {
    if (y < 62) return water;
    if (!soil[y]) {
      const cap = y >= 99 ? 'snow_block' : y >= 93 ? 'calcite' : y >= 85 ? 'andesite' : 'grass_block';
      soil[y] = y < 64 ? surface(y, 'andesite', 'river') : surface(y, cap, 'ground');
    }
    return soil[y];
  }

  // Python round() resolves exact half-integers towards the even integer.
  function round(value) {
    const n = Math.round(value);
    return value === n - 0.5 && n % 2 !== 0 ? n - 1 : n;
  }

  function wave(length, rng, scale, amplitude) {
    const phase = rng.random() * (2 * Math.PI);
    return Int16Array.from({length}, (_, i) => round(amplitude * sin(i / scale + phase)));
  }

  // structures.py templates. Each nonempty column begins at y=64. Only its
  // visible roof or paving is needed here, including the reflected doorways.
  function house(x, z, variant) {
    const u = abs(x - 8);
    if (u <= 1 && z >= 2 && z < 4) return surface(64, 'smooth_stone', 'houses');
    if (u <= 5 && z >= 3 && z <= 13) return surface(73 - u, roofs[variant], 'houses');
  }

  function market(x, z, variant) {
    if (x < 2 || x > 14) return;
    const front = min(z, 16 - z);
    if (x < 4 || x > 12 || front < 3 || front > 6) return surface(64, 'polished_andesite', 'market');
    const color = wool[(variant + Number(z > 8)) % 3];
    if (front === 4 || front === 5) return surface(69, x === 8 ? 'sea_lantern' : color, 'market');
    return surface(68, x % 2 ? 'white_wool' : color, 'market');
  }

  function castle(x, z) {
    const u = abs(x), v = abs(z - 8);
    if (u > 12 || v > 6) return;
    if (u >= 8 && v >= 2) {
      const rim = u === 8 || u === 12 || v === 2 || v === 6;
      if (rim && (u + v) % 2 === 0) return surface(75, 'chiseled_stone_bricks', 'castle');
      return surface(74, 'deepslate_bricks', 'castle');
    }
    if (v >= 5 || u >= 11) {
      const gate = u === 2 || u === 3;
      const raised = (v === 6 && u % 2 === 0) || (u === 12 && v === 0);
      return surface(71 + 2 * gate + raised, gate || raised ? 'stone_bricks' : 'deepslate_bricks', 'castle');
    }
    if (u === 5 && v === 0) return surface(67, 'sea_lantern', 'castle');
    return surface(64, u <= 1 || v <= 1 ? 'smooth_stone' : 'grass_block', 'castle');
  }

  const templates = new Map();
  function template(kind, mirrored, variant) {
    const key = [kind, mirrored, variant].join('/');
    if (!templates.has(key)) {
      const tile = new Array(256);
      for (let z = 2; z <= 14; z++) {
        for (let x = 0; x < 16; x++) {
          tile[z * 16 + x] = kind === 'castle' ? castle(mirrored ? x - 16 : x, z)
            : kind === 'market' ? market(x, z, variant) : house(x, mirrored ? 16 - z : z, variant);
        }
      }
      templates.set(key, tile);
    }
    return templates.get(key);
  }

  // At most 256 chunks across. Shifts and masks give floor division and
  // positive remainder for negative world coordinates too.
  const key = (cx, cz) => cx + cz * 256;
  const index = (x, z) => (x & 15) + (z & 15) * 16;

  function route(plots, rng) {
    function put(x, z, y, block) {
      const id = key(x >> 4, z >> 4);
      if (!plots.has(id)) plots.set(id, new Array(256));
      plots.get(id)[index(x, z)] = surface(y, block, 'quest_route');
    }
    const light = 'sea_lantern', trim = 'deepslate_bricks', paving = 'polished_andesite';
    const carved = 'chiseled_stone_bricks';
    for (let x = 16; x < ruinsX; x++) {
      put(x, 0, 64, x % 8 ? 'smooth_stone' : light);
      for (const sign of [-1, 1]) put(x, sign, 64, x % 4 ? paving : carved);
    }
    [24, 56, 88].forEach((x, i) => {
      for (const sign of [-1, 1]) {
        for (let dx = -2; dx <= 2; dx++) put(x + dx, sign * (3 - abs(dx)), 64, wool[i]);
        for (const dx of [-1, 1]) put(x + dx, sign * 3, 66, carved);
        put(x, sign * 3, 70 + 2 * i, trim);
      }
      if (i === 0) {
        for (let z = -2; z <= 2; z++) put(x, z, 70, z % 2 ? wool[i] : 'white_wool');
      }
    });
    // The arch overwrites the plaza. Keep the draw order of quest.route_plots.
    for (let dx = -8; dx <= 8; dx++) {
      const x = ruinsX + dx;
      for (let z = -8; z <= 8; z++) {
        const ring = abs(dx) + abs(z);
        const block = ring === 0 ? light : ring === 3 ? 'yellow_terracotta'
          : ring === 5 ? (!dx || !z ? light : trim) : paving;
        put(x, z, 64, block);
      }
      for (const sign of [-1, 1]) {
        put(x, sign * 8, 65 + rng.randrange(1, 4), 'cobblestone');
        if (dx === 0 || abs(dx) === 5) put(x, sign * 6, 67 + rng.randrange(3, 7), trim);
      }
    }
    for (let x = ruinsX - 8; x <= ruinsX - 7; x++) {
      for (let z = -7; z <= 7; z++) {
        const y = abs(z) <= 3 ? 73 : abs(z) === 4 ? 74 : 65 + rng.randrange(3, 8);
        put(x, z, y, trim);
      }
    }
  }

  async function build(spec) {
    const {size, features, protected_chunks: boxes} = spec;
    if (!Number.isInteger(size) || size < 128 || size > 4096 || size % 32) {
      throw new RangeError('Expected a bounded managed map');
    }
    const seed = BigInt(spec.seed);
    const half = size / 2;
    const quest = features.includes('quest_route'), roads = features.includes('roads');
    const river = features.includes('river'), mountains = features.includes('mountains');
    const radius = min(6, 1 + floor(size / 128)) * 16;
    const east = river ? max(48, radius) : radius;
    const riverX = floor(radius / 32) * 16 + 8;
    const protectedLand = boxes.map(box => box.map(n => n * 16));
    const blocked = (cx, cz) => boxes.some(([a, b, c, d]) => cx >= a && cx < c && cz >= b && cz < d);
    const plots = new Map();
    const pending = [];
    const random = globalThis.MCMapRandom.create;
    const channel = river && random('river-v1:' + seed);
    const ridges = mountains && random('ridges-v1:' + seed);
    if (quest) {
      pending.push(random('sun-gate-v1:' + seed).then(rng => route(plots, rng)));
    } else {
      for (const [kind, cz] of [['castle', -2], ['market', 1]]) {
        if (!features.includes(kind) || blocked(-1, cz) || blocked(0, cz)) continue;
        for (const cx of [-1, 0]) {
          const variant = Number(((seed + BigInt(cx)) % 3n + 3n) % 3n);
          plots.set(key(cx, cz), template(kind, cx < 0, variant));
        }
      }
      if (features.includes('houses')) {
        for (let cz = -radius / 16; cz < radius / 16; cz++) {
          for (let cx = -radius / 16; cx < east / 16; cx++) {
            const id = key(cx, cz);
            if (plots.has(id) || blocked(cx, cz) || (river && cx === floor(riverX / 16))
                || (cx >= -1 && cx <= 0 && cz >= -1 && cz <= 0)) continue;
            pending.push(random(`house-v1:${seed}:${cx}:${cz}`).then(rng => {
              plots.set(id, template('houses', cz < 0, rng.randrange(3)));
            }));
          }
        }
      }
    }
    const [riverRng, ridgeRng] = await Promise.all([channel, ridges, ...pending]);
    let path, rise, north, eastward, diagonal, spurs, ramp;
    const fade = min(48, floor(size / 12));
    if (river) {
      const phase = riverRng.random() * (2 * Math.PI);
      const reach = min(64, floor(size / 9));
      path = Int16Array.from({length: size}, (_, i) => {
        const z = i - half;
        const bend = min(1, max(0, (abs(z) - radius - 6) / reach));
        const curve = sin(z / 21 + phase) + 0.4 * sin(z / 9 + phase);
        return max(10, riverX + round((1 + bend * reach / 3) * curve));
      });
    }
    if (mountains) {
      const strength = min(42, 6 + size / 10), scale = min(1, size / 512);
      rise = round(strength / 2);
      north = wave(size, ridgeRng, 38 * scale, strength * 0.34);
      eastward = wave(size, ridgeRng, 65 * scale, strength * 0.48);
      diagonal = wave(2 * size, ridgeRng, 22 * scale, strength * 0.31);
      spurs = wave(2 * size, ridgeRng, 10 * scale, strength * 0.14);
      ramp = Array.from({length: fade + 1}, (_, i) => {
        const t = i / fade;
        return t * t * (3 - 2 * t);
      });
    }

    // Match terrain.columns precedence. A deck always sits at y=64 even when
    // the riverbed below it changes, so it can be resolved before ground().
    function at(x, z) {
      let edge = min(half + x, half + z, half - 1 - x, half - 1 - z);
      if (edge < 0) return null;
      for (const box of protectedLand) {
        const distance = max(box[0] - x, box[1] - z, x - box[2] + 1, z - box[3] + 1);
        if (distance <= 0) return reserved;
        edge = min(edge, distance);
      }
      if (edge === 0) return ground(64);
      const plot = plots.get(key(x >> 4, z >> 4));
      if (plot && plot[index(x, z)]) return plot[index(x, z)];
      if (roads) {
        let dx = abs(x), dz = abs(z);
        if (!quest && -radius - 1 <= x && x <= east + 1 && dz <= radius + 2) {
          dx = abs(((x + 8) & 15) - 8);
          dz = abs(((z + 8) & 15) - 8);
        }
        if (river && abs(x - riverX) <= 6 && dz <= 2) return dz === 2 ? rail : deck;
        if (min(dx, dz) <= 1) return road[min(dx, dz)];
      }
      if (edge <= 1) return ground(64);
      if (river) {
        const bank = abs(x - path[z + half]) - 7;
        if (bank < 0) return ground(64 - min(-bank, edge - 1));
        edge = min(edge, bank + 1);
      }
      if (!mountains) return ground(64);
      let margin = max(-radius - x, x - east, abs(z) - radius) - 2;
      if (roads) margin = min(margin, min(abs(x), abs(z)) - 3);
      if (quest) margin = min(margin, max(16 - x, x - ruinsX - 12, abs(z) - 10));
      if (margin <= 0) return ground(64);
      const ridge = rise + north[z + half] + eastward[x + half] + diagonal[x + z + size] + spurs[x - z + size];
      return ground(64 + round(max(0, ridge) * ramp[min(margin, edge - 1, fade)]));
    }
    return {size, at};
  }

  globalThis.MCMapTerrain = Object.freeze({build, blocks});
})();
