/* Local JSON import keeps all 64 seed bits and enforces the CLI grammar. */
(function (root) {
  'use strict';
  const registry = root.MCMapCatalog;
  const own = (obj, field) => Object.hasOwn(obj, field);
  const fail = (field, detail) => {throw new Error(field + ' · ' + detail);};
  const check = (ok, field, detail) => { if (!ok) fail(field, detail); };
  function parse(text) {
    check(new TextEncoder().encode(text).length < 65536, 'JSON', '64 KiB');
    // JSON.parse alone accepts duplicate keys and rounds 64-bit integers.
    let i = 0;
    const string = /"(?:[^"\\\n\r]|\\.)*"/y;
    const scalar = /true|false|null|-?(?:0|[1-9]\d*)/y;
    const skip = () => {while (/[ \t\n\r]/.test(text.charAt(i))) i++;};
    function token(re) {
      re.lastIndex = i;
      const match = re.exec(text);
      if (!match) fail('JSON', i);
      i = re.lastIndex;
      return match[0];
    }
    function take(ch) {
      skip();
      if (text[i] !== ch) return false;
      i++;
      return true;
    }
    function value(depth, key) {
      if (depth > 16) fail('JSON', i);
      if (take('{')) {
        const result = {};
        if (take('}')) return result;
        do {
          skip();
          const k = JSON.parse(token(string));
          check(!own(result,k) && !['__proto__','constructor','prototype'].includes(k), 'JSON', i);
          if (!take(':')) fail('JSON', i);
          result[k] = value(depth+1, k);
        } while (take(','));
        if (!take('}')) fail('JSON', i);
        return result;
      }
      if (take('[')) {
        const result = [];
        if (take(']')) return result;
        do result.push(value(depth+1,'')); while (take(','));
        if (!take(']')) fail('JSON', i);
        return result;
      }
      if (text[i] === '"') return JSON.parse(token(string));
      const raw = token(scalar);
      if (key === 'seed' && /^-?\d{1,19}$/.test(raw)) return BigInt(raw);
      const result = JSON.parse(raw);
      check(typeof result !== 'number' || Number.isSafeInteger(result), key, i);
      return result;
    }
    const data = value(0,'');
    skip();
    if (i !== text.length) fail('JSON', i);
    return data;
  }

  function stringify(value, pretty=false) {
    // Only the top-level seed may be a BigInt. Leave all quoted text intact.
    return JSON.stringify(value, (_,v) => typeof v === 'bigint' ? String(v) : v, pretty ? 2 : 0)
      .replace(/("seed":\s*)"(-?\d+)"/, '$1$2');
  }

  function schema(value, rule, field='map') {
    if (rule === false) fail(field,'unsupported');
    if (rule.$ref) return schema(value, registry.schema.$defs[rule.$ref.split('/').pop()], field);
    const type = Array.isArray(value) ? 'array' : value === null ? 'null' :
      Number.isSafeInteger(value) || typeof value === 'bigint' ? 'integer' : typeof value;
    if (rule.type) check(type === rule.type,field,rule.type);
    if (own(rule,'const')) check(Array.isArray(rule.const)
      ? Array.isArray(value) && value.length===rule.const.length && value.every((v,i)=>v===rule.const[i])
      : value === rule.const,field,String(rule.const));
    if (rule.enum) check(rule.enum.includes(value),field,rule.enum.join(' / '));
    if (rule.maxLength) check(value.length <= rule.maxLength,field,rule.maxLength);
    if (rule.pattern) check(new RegExp(rule.pattern).test(value) && !/[\r\n]/.test(value),field,'ID');
    if (rule.minimum !== undefined && field !== 'seed')
      check(value >= rule.minimum && value <= rule.maximum,field,rule.minimum+' … '+rule.maximum);
    if (type === 'array') {
      if (rule.minItems) check(value.length >= rule.minItems,field,'≥ '+rule.minItems);
      if (rule.maxItems !== undefined) check(value.length <= rule.maxItems,field,'≤ '+rule.maxItems);
      if (rule.uniqueItems) check(new Set(value).size === value.length,field,'duplicate');
      if (rule.items) value.forEach((v,i)=>schema(v,rule.items,field+'['+i+']'));
    }
    if (type === 'object') {
      for (const key of rule.required || []) check(own(value,key),key,'required');
      for (const [key,v] of Object.entries(value)) {
        if (own(rule.properties || {},key)) schema(v,rule.properties[key], key);
        else if (rule.additionalProperties === false) fail(key,'unsupported');
      }
    }
    // This catalog uses only preset-discriminated conditionals.
    for (const entry of rule.allOf || []) {
      const condition=entry.if.properties.preset;
      const match=condition.enum?condition.enum.includes(value.preset):value.preset===condition.const;
      const branch = match ? entry.then : entry.else;
      if (branch) schema(value,branch,field);
    }
  }

  function validate(data) {
    check(data && typeof data === 'object' && !Array.isArray(data), 'JSON','map');
    const v2 = own(data,'deployment_format');
    check(typeof data.seed === 'bigint' && BigInt.asIntN(64,data.seed) === data.seed, 'seed','int64');
    let id = data.preset;
    if (v2) {
      schema(data, registry.schema);
      const ids = new Set();
      for (const a of data.build_areas) {
        const [x,z] = a.origin;
        check(!ids.has(a.id),'id','duplicate');
        ids.add(a.id);
        check(x+a.width <= 400000 && z+a.depth <= 400000,'origin','400000');
      }
    } else {
      const kind = data.server_type;
      check(!own(data, 'server_type') || ['quest','survival'].includes(kind),'server_type','unsupported');
      const natural = kind === 'survival';
      const keys = ['minecraft_version','backup_hours','seed', ...(kind ? ['server_type'] : []),
        ...(natural ? ['difficulty'] : ['size','features','protected_chunks'])];
      for (const key of Object.keys(data)) check(keys.includes(key),key,'unsupported');
      if (natural) {
        if (!own(data,'difficulty')) data.difficulty = 'normal';
        check(registry.difficulties.includes(data.difficulty),'difficulty','unsupported');
      } else {
        const n = data.size;
        check(Number.isInteger(n) && n >= (kind ? 256 : 128) && n <= 4096 && n%32 === 0,'size','32');
        const choices = kind ? registry.templates.quest.features : registry.features;
        const chosen = data.features;
        check(Array.isArray(chosen) && chosen.every(s=>choices.includes(s)) &&
              chosen.length === new Set(chosen).size && (!kind || chosen.length === choices.length),
              'features','unsupported');
        schema(data.protected_chunks, registry.schema.properties.protected_chunks,'protected_chunks');
        for (const [x,z,u,v] of data.protected_chunks) {
          check(Math.max(-x,-z,u,v)<=n/32,'protected_chunks','size');
          if (kind) check(u<=1 || v<=-1 || x>=8 || z>=1,'protected_chunks','quest_route');
        }
      }
      if (!kind && !own(data,'minecraft_version')) data.minecraft_version = registry.legacy;
      if (!own(data,'backup_hours')) data.backup_hours = 24;
      schema(data.backup_hours,registry.schema.properties.backup_hours,'backup_hours');
      id = kind || (data.size <= 512 && !data.features.includes('castle') ? 'village' : 'city');
    }
    check(typeof data.minecraft_version === 'string' && own(registry.versions,data.minecraft_version),
          'minecraft_version','unsupported');
    for (const [x,z,u,v] of data.protected_chunks || []) check(x<u && z<v,'protected_chunks','empty');
    return id;
  }

  const bounds = ({origin:[x,z],width,depth}) => [x,z,x+width,z+depth];
  const intersects = ([x,z,u,v],[a,b,c,d]) => x<c && a<u && z<d && b<v;
  function analyze(spec, id) {
    validate(spec);
    const totals = root.MCMapSpace.summary(spec);
    const boxes = (spec.build_areas || []).map(bounds);
    const protect = (spec.protected_chunks || []).map(b => b.map(n=>n*16));
    const border = spec.play_border;
    let planOnly = false;
    if (border) {
      const [x,z] = border.center, n = border.side_blocks;
      check(2*Math.max(Math.abs(x), Math.abs(z))+2 <= n,'play_border','spawn');
      for (const [a,b,c,d] of boxes)
        check(2*Math.max(x-a,z-b,c-x,d-z)<=n,'play_border','build_areas');
      if (!['frontier','resource_cycle'].includes(spec.preset))
        planOnly = n!==10000 || x!==0 || z!==0 || !registry.dimension_borders.includes(spec.minecraft_version);
    }
    const big = totals.chunks > registry.limits.chunks || (spec.build_areas || [])
      .some(d=>Math.max(d.width,d.depth) > registry.limits.side);
    check(!boxes.length && !spec.size || totals.chunks > 0,'protected_chunks','100%');
    planOnly ||= big;
    const map = spec.deployment_format ?
      root.MCMapLayout.build(spec, boxes, protect, big) : null;
    return {id, totals, map, planOnly, big};
  }

  function read(raw, preferred) {
    let data = parse(raw);
    if (data?.review_only === true && Object.keys(data).length === 2) data = data.settings;
    let id = validate(data);
    // Original flat maps don't carry a preset ID. Use a trusted name hint when possible.
    if (['city','village'].includes(id) && ['city','village'].includes(preferred)) id = preferred;
    return {...analyze(data,id), settings:data};
  }
  function template(id) {
    const spec = structuredClone(registry.templates[id]);
    spec.seed = BigInt(spec.seed);
    return spec;
  }
  root.MCMapModel = Object.freeze({parse, stringify, validate, read, template, analyze, intersects});
})(globalThis);
