/* Design files stay inert. A deliberate export copies only bounded map parameters. */
(function (root) {
  'use strict';
  const {operations: catalog, versions} = root.MCMapCatalog;
  const cards = catalog.cards;
  const own = (obj, key) => Object.hasOwn(obj, key);
  const keys = (obj, names) => obj && typeof obj === 'object' && !Array.isArray(obj) &&
    Object.keys(obj).length === names.length && names.every(key => own(obj,key));

  function design(scenario) {
    const card = cards[scenario];
    return {operations_format:1, review_only:true, scenario, revision:card.revision,
      minecraft_version:'26.4.1',
      parameters:Object.fromEntries(Object.entries(card.controls).map(([key, range])=>[key,range[1]]))};
  }

  function valid(spec) {
    if (!keys(spec, ['operations_format','review_only','scenario','revision','minecraft_version','parameters']) ||
        spec.review_only !== true || spec.operations_format !== 1 ||
        typeof spec.scenario !== 'string' || !own(cards,spec.scenario) ||
        typeof spec.minecraft_version !== 'string' || !own(versions,spec.minecraft_version)) return false;
    const card = cards[spec.scenario];
    return card.revision === spec.revision && keys(spec.parameters,Object.keys(card.controls)) &&
      Object.entries(card.controls).every(([key,[min,,max]])=>{
        const n = spec.parameters[key];
        return Number.isSafeInteger(n) && n >= min && n <= max;
      });
  }

  function vanilla(spec) {
    if (!valid(spec)) throw Error('Invalid operations design');
    const map = root.MCMapModel.template(spec.scenario);
    map.minecraft_version = spec.minecraft_version;
    for (const [key,value] of Object.entries(spec.parameters)) {
      if (key==='border') map.play_border.side_blocks=value;
      else map.options[key]=value;
    }
    if (map.build_areas.length) Object.assign(map.build_areas[0],root.MCMapVenues.fit(map));
    root.MCMapModel.validate(map);
    return map;
  }

  function mount(panel, openMap) {
    const $ = selector => panel.querySelector(selector);
    const choose = $('#ops-choice'), version = $('#ops-version'), file = $('#ops-import');
    const error = $('#ops-error'), save = $('#ops-save'), output = $('#ops-output');
    const drafts = new Map();
    const text = (en,ko) => document.documentElement.lang === 'ko' ? ko : en;
    const make = (tag,caption) => {
      const el = document.createElement(tag);
      if (caption !== undefined) el.textContent = caption;
      return el;
    };
    const names = {
      plots:['Plot access','필지 권한'], rounds:['Progress and rewards','진행도·보상'],
      teams:['Team balance','팀 균형'], travel:['Transfer recovery','이동 복구'],
      rotation:['Resource replacement','채집지 교체'], mods:['Pack verification','모드팩 검증']
    };
    const platforms = {
      paper:['Paper + plugins','Paper + 플러그인'], modpack:['Modpack + loader','모드팩 + 로더'],
      velocity:['Velocity + backends','Velocity + 개별 서버']
    };
    let group = 'all', current = 'build_hub', invalidFile = false, seq = 0;
    const filters = [...panel.querySelectorAll('[data-group]')];
    const choices = () => Object.keys(cards).filter(id=>group==='all' || cards[id].group===group);
    const fields = () => [...panel.querySelectorAll('#ops-fields input')];
    const initial = id => ({version:design(id).minecraft_version, values:{...design(id).parameters}});
    const displayName = id => text(cards[id].name,cards[id].ko);

    function describe(p) {
      const format = n => n.toLocaleString(text('en-US','ko-KR'));
      if (p.teams) return text(format(p.teams*p.team_size)+' players',format(p.teams*p.team_size)+'명');
      if (p.floors) return text(p.floors*p.rooms+' rooms', '방 '+p.floors*p.rooms+'개');
      if (p.layers) return text(p.layers*p.depth+' blocks deep','깊이 '+p.layers*p.depth+'블록');
      if (p.piers) return text(p.piers*p.islands+' piers','부두 '+p.piers*p.islands+'개');
      if (p.shops) return text('Up to '+p.shops*p.plots+' shops','상점 최대 '+p.shops*p.plots+'개');
      if (p.width) return text(format(p.width**2)+' blocks per plot','부지당 '+format(p.width**2)+'블록');
      if (p.days) return text(p.days+' day cycle',p.days+'일 주기');
      if (p.party) return text('Party of up to '+p.party,'파티 최대 '+p.party+'명');
      if (p.goals) return text(p.goals+' objectives','목표 '+p.goals+'개');
      return '';
    }

    function update() {
      const card = cards[current], spec = design(current);
      spec.minecraft_version = version.value;
      const draft = {version:version.value,values:{}};
      let badField = '';
      for (const input of fields()) {
        const key = input.name;
        const value = input.valueAsNumber;
        const bad = !/^[0-9]+$/.test(input.value) || !Number.isSafeInteger(value) || !input.validity.valid;
        input.setAttribute('aria-invalid',String(bad));
        if (bad && !badField) badField = text(...catalog.labels[key]);
        spec.parameters[key] = value;
        draft.values[key] = input.value;
      }
      if (!invalidFile) drafts.set(current,draft);
      const ok = !invalidFile && !badField && valid(spec);
      $('#ops-java').textContent = 'Java '+versions[version.value]+'+';
      $('#ops-scope').textContent = [text(...platforms[card.platform]),ok ? describe(spec.parameters) : '']
        .filter(Boolean).join(' · ');
      error.hidden = ok;
      error.textContent = ok ? '' : invalidFile
        ? text('Choose a valid review JSON under 64 KiB or reset.','64 KiB 미만의 운영 설계 JSON을 선택하거나 초기화하세요.')
        : badField+' · '+text('Enter a whole number within the range.','표시된 범위의 정수를 입력하세요.');
      save.disabled = output.hidden = $('#ops-open').disabled = !ok;
      const entry=root.MCMapCatalog.presets[current];
      $('#ops-play').textContent=text(...entry.play);
      $('#ops-external').textContent=text('Separate integration · ','별도 연동 · ')+text(...entry.external);
      const name = current+'.review.json';
      $('#ops-json').textContent = ok ? JSON.stringify(spec,null,2) : '';
      $('#ops-file').textContent = ok ? name : '';
      $('#ops-command').textContent = ok ? 'python -B -m mcagent ops-rehearse '+name : '';
    }

    function show(id) {
      seq++;
      current = id;
      if (!choices().includes(id)) group='all';
      const card = cards[id], draft = drafts.get(id) || initial(id);
      $('#ops-filters').setAttribute('aria-label',text('Scenario filters','운영 시나리오 필터'));
      filters.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.group===group)));
      choose.replaceChildren(...choices().map(k=>new Option(displayName(k),k)));
      choose.value = id;
      version.value = draft.version;
      $('#ops-name').textContent = displayName(id);
      $('#ops-check').textContent = text(...card.checks);
      $('#ops-features').replaceChildren(...card.features.map(f=>make('li',text(...names[f]))));
      fields().forEach(input=>input.parentElement.remove());
      for (const [key,[min,,max]] of Object.entries(card.controls)) {
        const field = make('div'), label = make('label',text(...catalog.labels[key]));
        const input = make('input'), hint = make('small',min+' – '+max);
        input.id = label.htmlFor = 'ops-param-'+key;
        hint.id = input.id+'-hint';
        input.setAttribute('aria-describedby',hint.id);
        Object.assign(input,{type:'number',step:1,required:true,min,max,name:key,value:draft.values[key]});
        field.className = 'map-field';
        field.append(label,input,hint);
        $('#ops-fields').append(field);
      }
      update();
    }

    version.replaceChildren(...Object.keys(versions).reverse().map(v=>new Option(v,v)));
    for (const button of filters) button.onclick = () => {
      group=button.dataset.group; invalidFile=false;
      show(choices().includes(current)?current:choices()[0]);
    };
    choose.onchange = () => { invalidFile=false; show(choose.value); };
    $('#ops-fields').oninput = () => { seq++; invalidFile=false; update(); };
    $('#ops-reset').onclick = () => { invalidFile=false; drafts.delete(current); show(current); };
    $('#ops-load').onclick = () => file.click();
    file.onchange = async () => {
      const selected = file.files[0];
      if (!selected) return;
      file.value = '';
      const token = ++seq;
      try {
        if (selected.size>=65536) throw Error('size');
        const raw = await selected.arrayBuffer();
        if (token!==seq) return;
        const spec = root.MCMapModel.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
        if (!valid(spec)) throw Error('invalid');
        invalidFile=false;
        drafts.set(spec.scenario,{version:spec.minecraft_version,values:spec.parameters});
        show(spec.scenario);
      } catch {
        if (token===seq) { invalidFile=true; update(); }
      }
    };
    $('#ops-open').onclick = () => {
      if ($('#ops-open').disabled) return;
      const design=root.MCMapModel.parse($('#ops-json').textContent);
      openMap(vanilla(design));
    };
    save.onclick = () => {
      if (save.disabled) return;
      const a = make('a');
      a.download = $('#ops-file').textContent;
      a.href = URL.createObjectURL(new Blob([$('#ops-json').textContent+'\n'],{type:'application/json'}));
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    panel.hidden = false;
    show(current);
    return {translate:()=>show(current)};
  }
  root.MCOperations = Object.freeze({design,valid,vanilla,mount});
})(globalThis);
