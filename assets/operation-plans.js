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

  // Both editors use the generated CLI matrix. An unsupported choice never changes silently.
  function extension(box, id, version, file, select, blocked=false) {
    const matrix=root.MCMapCatalog.extensions;
    const row=matrix.scenarios[id];
    const refocus=box.contains(document.activeElement) && document.activeElement.tagName==='SELECT';
    box.replaceChildren();
    box.hidden=!row || !file;
    delete box.dataset.state;
    if (box.hidden) return;
    const ko=document.documentElement.lang==='ko', text=(en,kr)=>ko?kr:en;
    const make=(tag,caption,css)=>{
      const node=document.createElement(tag);
      if (caption) node.textContent=caption;
      if (css) node.className=css;
      return node;
    };
    const preview=row.preview.includes(version), ready=preview || row.stable.includes(version);
    const fabric=row.platform==='modpack', network=row.platform==='velocity';
    const build=matrix.paper[version];
    const state=box.dataset.state=(!ready || blocked)?'blocked':preview?'preview':'stable';
    const top=make('div','','ext-row'), title=make('h4',text('Automatic setup','외부 기능 자동 설치'));
    const status=blocked?text('Check size','규모 확인'):!ready?text('Unavailable','조합 미지원'):
      preview?build.channel+text(' · Trial',' · 시험용'):text('Stable builds','안정 빌드');
    const badge=make('span',status,'ext-status');
    badge.setAttribute('role','status');
    top.append(title,badge);
    box.append(top,make('p',text(...row.included)));
    const choice=make('div','','ext-row'), label=make('label',text('Supported game versions','설치 지원 버전'));
    const picker=make('select');
    picker.id=label.htmlFor=box.id+'-version';
    if (!ready) {
      const unavailable=new Option(version+' · '+text('Unavailable','미지원'),version);
      unavailable.disabled=true;
      picker.add(unavailable);
    }
    for (const [items,caption] of [[row.stable,text('Stable','안정 빌드')],[row.preview,text('Trials','시험 빌드')]]) {
      if (!items.length) continue;
      const group=make('optgroup');
      group.label=caption;
      for (const v of [...items].reverse()) {
        const suffix=row.preview.includes(v)?' · '+matrix.paper[v].channel:'';
        group.append(new Option(v+suffix,v));
      }
      picker.add(group);
    }
    picker.value=version;
    picker.onchange=()=>select(picker.value);
    choice.append(label,picker);
    box.append(choice);
    if (ready) {
      const stack=fabric?['Fabric '+matrix.fabric_loader,'Java '+versions[version]]:
        ['Paper #'+build.build,'Java '+build.java];
      if (network) stack.unshift('Velocity '+matrix.velocity+' #'+matrix.velocity_build+' (Java 25)');
      stack.push(...row.components[version].map(project=>matrix.names[project]));
      box.append(make('p',stack.join(' · '),'ext-stack'));
    }
    const action=make('div','','ext-row ext-action');
    const link=make('a',text('Installation guide ↗','설치 안내 ↗'));
    link.href='https://github.com/Protocol314/MC-Agent-Server/blob/main/docs/'+
      (ko?'quickstart-ko.md#외부-기능-자동-설치':'extensions.md');
    action.append(link);
    if (state==='blocked') {
      box.append(make('p',blocked?text('Reduce the footprint to prepare an install.','맵 범위를 줄여 설치를 준비하세요.'):
        text('No complete set for '+version+'. Choose a supported release above.',
             version+'용 배포 파일이 모두 준비되지 않았습니다. 위 목록에서 지원 버전을 선택하세요.'),'ext-note'));
    } else {
      const note=preview?text('Test build for private trials only. ','비공개 시험용 빌드입니다. '):'';
      box.append(make('p',note+text('Review locally before installing. The server stays stopped.',
        'JSON을 저장하고 설치 계획을 확인하세요. 설치 후에는 직접 서버를 시작해야 합니다.'),'ext-note'));
      const line='python -B -m mcagent extension-install '+file+' ../'+id+'-server'+
        (preview?' --allow-preview':'')+' --dry-run';
      const code=make('code',line,'ext-command');
      const copy=make('button',text('Copy preview command','검토 명령 복사'));
      copy.type='button';
      copy.onclick=async()=>{
        try {
          await navigator.clipboard.writeText(line);
          copy.textContent=text('Copied','복사됨');
        } catch {
          if (!code.isConnected) return;
          const range=document.createRange();
          range.selectNodeContents(code);
          const selection=window.getSelection();
          selection.removeAllRanges();
          selection.addRange(range);
          copy.textContent=text('Copy selected text','선택한 문구 복사');
        }
      };
      action.append(copy);
      box.append(code);
    }
    box.append(action);
    if (refocus) picker.focus({preventScroll:true});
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
      if (p.shops) return text(p.shops*p.plots+' stalls · '+p.shops+' shops per player',
                               '가판대 '+p.shops*p.plots+'개 · 1인당 상점 최대 '+p.shops+'개');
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
      $('#ops-java').textContent = 'Vanilla · Java '+versions[version.value]+'+';
      $('#ops-scope').textContent = [text(...platforms[card.platform]),ok ? describe(spec.parameters) : '']
        .filter(Boolean).join(' · ');
      error.hidden = ok;
      error.textContent = ok ? '' : invalidFile
        ? text('Choose a valid review JSON under 64 KiB or reset.','64 KiB 미만의 운영 설계 JSON을 선택하거나 초기화하세요.')
        : badField+' · '+text('Enter a whole number within the range.','표시된 범위의 정수를 입력하세요.');
      save.disabled = output.hidden = $('#ops-open').disabled = !ok;
      const entry=root.MCMapCatalog.presets[current];
      $('#ops-play').textContent=text(...entry.play);
      $('#ops-external').textContent=text('Outside the Vanilla preset · ','기본 바닐라 범위 밖 · ')+text(...entry.external);
      const name = current+'.review.json';
      $('#ops-json').textContent = ok ? JSON.stringify(spec,null,2) : '';
      $('#ops-file').textContent = ok ? name : '';
      $('#ops-command').textContent = ok ? 'python -B -m mcagent ops-rehearse '+name : '';
      let blocked=false;
      if (ok) {
        try { blocked=root.MCMapModel.analyze(vanilla(spec),current).planOnly; }
        catch { blocked=true; }
      }
      extension($('#ops-extensions'),current,version.value,ok?name:'',next=>{
        version.value=next;
        version.dispatchEvent(new Event('input',{bubbles:true}));
      },blocked);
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
  root.MCOperations = Object.freeze({design,valid,vanilla,mount,extension});
})(globalThis);
