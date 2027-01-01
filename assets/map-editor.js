// The editor only exports local JSON and literal review commands.
globalThis.MCMapEditor = function (example) {
  'use strict';
  const $=q=>example.querySelector(q), $$=q=>[...example.querySelectorAll(q)];
  const catalog=globalThis.MCMapCatalog, model=globalThis.MCMapModel;
  const picker=$('.type-picker'), versions=$('.versions'), editor=$('.map-editor');
  const seed=$('#map-seed'), size=$('#map-size'), hours=$('#backup-hours'), difficulty=$('#map-difficulty');
  const choices=$$('.map-features input'), features=$('.map-features'), metrics=$('.scope-readout');
  const coverage=$('.map-coverage'), path=$('#example-path'), code=$('#example-json code');
  const browser=$('.preset-browser'), preset=$('#map-preset'), extra=$('#custom-fields');
  const commands=$('.map-commands'), download=$('.download-map'), changes=$('.changes');
  const files=$('#map-import'), error=$('#layout-error');
  const ko=()=>document.documentElement.lang==='ko';
  const text=(en,kr)=>ko()?kr:en;
  const drafts=new Map();
  const locks=new Set(), lock=$('#lock-seed');
  function lockSeed() {
    lock.checked=seed.readOnly=$('.random-seed').disabled=locks.has(current);
  }
  lock.onchange=()=>{
    if (lock.checked) locks.add(current);
    else locks.delete(current);
    lockSeed();
  };
  const descriptions={
    farmstead:['Place separate beds around lined irrigation channels. Keep the center and neighboring plots clear.',
               '가장자리를 두른 수로와 밭을 배치합니다. 스폰과 이웃 부지는 비워 두세요.'],
    harbor:['Link a market to piers and two stone bridges. Swap width and depth to rotate the waterfront.',
            '시장, 부두와 석교 두 곳을 잇습니다. 가로와 세로를 바꾸면 물가 방향이 바뀝니다.'],
    three_centers:['Connect named districts by road. Control their centers, radii and house counts separately.',
                   '지구별로 중심, 반경과 주택 수를 바꾸고 도로를 연결하세요.'],
    hillside:['Build on terraces linked by a central stair. Leave room to climb north of spawn.',
              '계단으로 연결된 단층 마을입니다. 스폰 북쪽에 언덕이 들어갈 자리를 남기세요.'],
    wild_no_structures:['Vanilla generates natural terrain with structure generation disabled. Only the boundary can be drawn.',
                        '구조물 생성을 끈 자연 지형입니다. 지형은 마인크래프트가 생성하므로 경계만 표시합니다.'],
    forked_trail:['Pause on yellow markers in order, explore optional blue stops, then return to spawn.',
                  '노란 표지에 순서대로 잠시 멈춘 뒤 스폰으로 돌아오세요. 파란 샛길은 선택할 수 있습니다.'],
    courtyard_maze:['Seven open rooms, two detours. Find the exit and walk home. No combat or rewards.',
                    '방 7개와 샛길 2개를 탐험하고 출구를 지나 귀환하세요. 전투와 보상은 없습니다.'],
    roof_walk:['Follow five rooftop markers between two stairs. The route records visits without teleporting players.',
               '계단 두 곳을 잇는 옥상 표지 5곳을 따라가세요. 방문 기록만 남기며 순간 이동은 없습니다.']
  };
  const labels={
    beds_per_side:['Beds per side','한 줄의 밭 수'],piers:['Piers','부두 수'],pier_length:['Pier length','부두 길이'],
    road_width:['Road width','도로 폭'],levels:['Terraces','지형 단수'],rise:['Rise','단차'],
    houses_per_level:['Homes per level','단별 주택 수'], required_stops:['Required stops','필수 지점'],
    side_trails:['Detours','샛길'],path_width:['Path width','통로 폭'],room_radius:['Room radius','방 반경'],
    corridor_width:['Hall width','회랑 폭'],height:['Height','높이']
  };
  const groups={life:['survival','wild_no_structures','farmstead','village'],
    build:['city','village','harbor','three_centers','hillside','farmstead'],
    explore:['quest','forked_trail','courtyard_maze','roof_walk','survival'],contest:[],network:[]};
  for (const [id,card] of Object.entries(catalog.operations.cards)) groups[card.group].push(id);
  const scenarioLabels={...catalog.operations.labels,worlds:['Districts','거점 수'],
    channels:['Gate lanes','거점별 관문 수'],days:['Cycle (20 min days)','주기(하루 20분)'],
    quota:['Stone per tier','단계별 돌 목표'],members:['Roster capacity','등록 정원'],
    width:['Lot or island width','필지·섬 너비'],party:['Group capacity','그룹 정원']};
  let current='city', filter='all', spec, serial=0, importing=false;
  const node=(tag,content,cls)=>{
    const el=document.createElement(tag);
    if (content!==undefined) el.textContent=content;
    if (cls) el.className=cls;
    return el;
  };
  const button=(title,run)=>{
    const el=node('button',title);
    el.type='button'; el.onclick=run;
    return el;
  };
  const localName=id=>catalog.presets[id][ko()?'ko':'name'];
  const options=()=>groups[filter] || Object.keys(catalog.presets);
  function menu() {
    preset.replaceChildren(...options().map(id=>new Option(localName(id),id)));
    preset.value=current;
    for (const b of $$('.preset-filter button')) b.setAttribute('aria-pressed',String(b.dataset.filter===filter));
    $('.preset-filter').setAttribute('aria-label',text('Map filters','맵 필터'));
  }
  function heading() {
    const entry=catalog.presets[current];
    const choice=entry.family==='farm'?'village':entry.family==='build'?'city':
      ['life','island','mine','network'].includes(entry.family)?'survival':entry.family;
    for (const input of picker.querySelectorAll('input')) input.checked=input.value===choice;
    for (const info of $$('.profile-info')) info.hidden=info.dataset.type!==current;
    const about=$('#preset-description');
    about.hidden=!entry.revision;
    about.textContent=entry.revision?text(...(entry.play||descriptions[current])):'';
    const note=$('#scenario-note');
    note.hidden=!entry.scenario;
    if (entry.scenario) {
      note.querySelector('b').textContent=spec.terrain==='natural'?'/trigger mc_hint':'/trigger mc_go set 1  ·  /trigger mc_hint';
      note.querySelector('span').textContent=text('Outside the Vanilla preset · ','기본 바닐라 범위 밖 · ')+text(...entry.external);
    }
    const counts=catalog.counts, tests=counts.static_combinations;
    $('#catalog-totals').textContent=text(
      counts.candidates+' presets · '+Object.keys(catalog.versions).length+' releases · '+tests.managed+' static checks',
      '예제 '+counts.candidates+'종 · 게임 버전 '+Object.keys(catalog.versions).length+'종 · 정적 검사 '+tests.managed+'개 조합');
    $('.example-file').href='https://github.com/Protocol314/MC-Agent-Server/blob/main/examples/'+current+'.json';
    code.dataset.example=current;
  }
  function rebuild() {
    const expanded=new Set([...extra.querySelectorAll('details[open]')].map(d=>d.dataset.section));
    extra.replaceChildren();
    let seq=0;
    const section=(id,title,open=false)=>{
      const el=node('details',undefined,'extra-section');
      el.dataset.section=id;
      el.append(node('summary',title));
      el.open=open || expanded.has(id);
      extra.append(el);
      return el;
    };
    const row=(group,cls='field-pair')=>{
      const el=node('div',undefined,cls); group.append(el); return el;
    };
    function field(group,title,value,write,{min=-400000,max=400000,list,id=false,key=''}={}) {
      const box=node('div',undefined,'map-field');
      const label=node('label',title);
      const input=node(list?'select':'input');
      input.id=label.htmlFor='custom-'+(++seq);
      input.dataset.field=key;
      if (list) for (const n of list) input.add(new Option(String(n),String(n)));
      else if (id) {
        input.type='text'; input.maxLength=32;
        input.pattern='[a-z][a-z0-9_]{0,31}';
      } else {
        input.type='number'; input.step=1; input.min=min; input.max=max;
      }
      input.required=true; input.value=value ?? '';
      input.oninput=()=>write(id?input.value:input.value===''?null:Number(input.value));
      box.append(label,input); group.append(box);
      return input;
    }
    const v2=spec.deployment_format===2, natural=spec.terrain==='natural';
    const defaults=catalog.templates[current];
    const scenario=catalog.presets[current].scenario;
    const validOptions=()=>scenario && !natural && Object.entries(catalog.operations.cards[current].controls)
      .every(([key,[min,,max]])=>key==='border' || Number.isSafeInteger(spec.options[key]) &&
        spec.options[key]>=min && spec.options[key]<=max);
    const automatic=()=>{
      if (!validOptions()) return false;
      const site=spec.build_areas[0], fitted=MCMapVenues.fit(spec);
      return site.width===fitted.width && site.depth===fitted.depth &&
        site.origin.every((v,i)=>v===fitted.origin[i]);
    };
    let autoFit=automatic();
    function adjustSite() {
      if (!autoFit || !validOptions()) return;
      const site=Object.assign(spec.build_areas[0],MCMapVenues.fit(spec));
      for (const [i,key] of ['width','depth'].entries()) {
        $('[data-section=area] [data-field='+key+']').value=site[key];
        $('[data-section=area] [data-field=center-'+i+']').value=site.origin[i]+Math.floor(site[key]/2);
      }
    }
    if (v2 && defaults.options) {
      const group=row(extra,scenario?'field-pair scenario-fields':'field-pair');
      const rule=catalog.schema.allOf.find(test=>test.if.properties.preset.const===current);
      for (const [key,initial] of Object.entries(defaults.options)) {
        const config=rule.then.properties.options.properties[key];
        const value=spec.options && Object.hasOwn(spec.options,key) ? spec.options[key] : initial;
        const title=key==='instances'&&current==='adventure_region'?['Challenges per district','거점별 도전 수']:
          key==='instances'?['Arenas','경기장 수']:(scenario?scenarioLabels:labels)[key];
        const input=field(group,text(...title),value,n=>{spec.options ??= {}; spec.options[key]=n;adjustSite();},
          {min:config.minimum,max:config.maximum,list:config.enum,key});
        if (scenario) input.parentNode.append(node('small',config.minimum+' – '+config.maximum));
      }
    }
    const act=fn=>()=>{fn();rebuild();update();};
    function entry(parent,title,remove) {
      const block=row(parent,'box-item'), header=row(block,'item-head');
      header.append(node('strong',title));
      if (remove) header.append(button(text('Remove','삭제'),act(remove)));
      return block;
    }
    const pair=(group,pos,name,write,limits={})=>{
      const grid=row(group);
      for (const [i,axis] of ['X','Z'].entries())
        field(grid,name+' '+axis,pos[i],n=>write(i,n),{...limits,key:name+'-'+axis});
    };
    if (v2 && !natural) {
      const area=section('area',text('Build areas','생성 구역')+' · '+spec.build_areas.length,true);
      if (scenario) {
        const fit=button(text('Fit site to settings at X 32','설정에 맞춰 부지 배치 · X 32'),act(()=>{
          if (validOptions())
            Object.assign(spec.build_areas[0],MCMapVenues.fit(spec));
        }));
        fit.className='fit-site';
        area.append(node('small',text('The site adapts to the map until you edit its size or center.',
          '부지 크기나 중심을 직접 바꾸기 전까지 설정에 맞춰 자동 배치합니다.')),fit);
      }
      spec.build_areas.forEach((a,i)=>{
        const block=entry(area,text('Site ','부지 ')+(i+1),
          spec.build_areas.length>1 ? ()=>spec.build_areas.splice(i,1) : null);
        const dimensions=row(block);
        for (const [key,title,j] of [['width',text('Width','가로'),0],['depth',text('Depth','세로'),1]]) {
          field(dimensions,title,a[key],n=>{
            autoFit=false;
            const center=a.origin[j]+Math.floor((a[key]||0)/2);
            a[key]=n; a.origin[j]=center-Math.floor((n||0)/2);
          },{min:1,key});
        }
        const location=row(block);
        for (const [i,key] of ['width','depth'].entries()) {
          field(location,text('Center ','중심 ')+['X','Z'][i],a.origin[i]+Math.floor(a[key]/2),
            n=>{autoFit=false;a.origin[i]=n===null?null:n-Math.floor((a[key]||0)/2);},{key:'center-'+i});
        }
        if (current==='farmstead') field(block,text('Plot ID','부지 ID'),a.id,s=>a.id=s,{id:true,key:'id'});
      });
      if (current==='farmstead' && spec.build_areas.length<64)
        area.append(button(text('+ Add plot','+ 부지 추가'),act(()=>{
          const last=spec.build_areas.at(-1);
          let i=1;
          while (spec.build_areas.some(a=>a.id==='plot_'+i)) i++;
          spec.build_areas.push({...last,id:'plot_'+i,origin:[last.origin[0]+last.width+8,last.origin[1]]});
        })));
    }
    if (spec.districts) {
      const all=spec.districts, sectionTitle=text('Districts & roads','지구와 도로');
      const d=section('district',sectionTitle+' · '+all.length);
      all.forEach((item,i)=>{
        const b=entry(d,text('District ','지구 ')+(i+1),all.length>1?()=>{
          all.splice(i,1); spec.links=spec.links.filter(link=>!link.includes(item.id));
        }:null);
        const name=field(b,text('District ID','지구 ID'),item.id,s=>{
          for (const link of spec.links) for (const j of [0,1]) if (link[j]===item.id) link[j]=s;
          item.id=s;
        },{id:true,key:'district'});
        name.onchange=()=>{rebuild();update();};
        pair(b,item.center,text('Center','중심'),(i,n)=>item.center[i]=n);
        const dims=row(b);
        field(dims,text('Radius','반경'),item.radius,n=>item.radius=n,{min:24,max:1024,key:'radius'});
        field(dims,text('Homes','주택 수'),item.min_houses,n=>item.min_houses=n,{min:1,max:256,key:'min_houses'});
      });
      if (all.length<128) d.append(button(text('+ Add district','+ 지구 추가'),act(()=>{
        let i=1;
        while (all.some(d=>d.id==='hub_'+i)) i++;
        const id='hub_'+i, a=spec.build_areas[0], [x,z]=a.origin;
        let center=[x+96,z+96];
        outer: for (let j=0;j<16;j++) for (let k=0;k<16;k++) {
          const p=x+96+k*192,q=z+96+j*192;
          if (p+96<=x+a.width && q+96<=z+a.depth &&
              all.every(b=>Math.max(Math.abs(b.center[0]-p),Math.abs(b.center[1]-q))>=96+b.radius)) {
            center=[p,q];break outer;
          }
        }
        all.push({id,center,radius:96,min_houses:8});spec.links.push([all[0].id,id]);
      })));
      const list=all.map(d=>d.id);
      spec.links.forEach((link,i)=>{
        const b=entry(d,text('Road ','연결 ')+(i+1),()=>spec.links.splice(i,1));
        const pair=row(b);
        for (const j of [0,1]) field(pair,j?text('To','도착'):text('From','출발'),link[j],s=>link[j]=s,{list,id:true,key:'link'});
      });
      if (all.length>1 && spec.links.length<512) d.append(button(text('+ Add road','+ 도로 추가'),act(()=>{
        for (const a of list) for (const b of list)
          if (a!==b && !spec.links.some(link=>link.includes(a) && link.includes(b))) return spec.links.push([a,b]);
      })));
    }
    if (spec.protected_chunks && !natural) {
      const boxes=spec.protected_chunks;
      const d=section('protect',text('Protected chunks','보호 청크')+' · '+boxes.length);
      d.append(node('small',text('In chunks. End coordinates are excluded.','청크 단위이며 끝 좌표는 제외합니다.')));
      boxes.forEach((box,i)=>{
        const b=entry(d,text('Box ','구역 ')+(i+1),()=>boxes.splice(i,1));
        for (const start of [0,2]) pair(b,box.slice(start,start+2),start?text('End','끝'):text('Start','시작'),
          (j,n)=>box[start+j]=n,{min:-25000,max:25000});
      });
      if (boxes.length<64) d.append(button(text('+ Protect area','+ 보호 구역 추가'),act(()=>boxes.push([1,1,2,2]))));
    }
    if (defaults.play_border) {
      const [min,,max]=catalog.operations.cards[current].controls.border;
      const range=section('border',text('Centered play border','원점 중심 이동 경계'),true);
      field(range,text('Side in blocks','한 변 (블록)'),spec.play_border.side_blocks,
        n=>spec.play_border.side_blocks=n,{min,max,key:'side_blocks'});
      range.append(node('small',min+' – '+max));
    } else if (v2) {
      const border=spec.play_border;
      const d=section('border',text('Play border','이동 경계')+(border?' · '+border.side_blocks:''));
      d.append(node('small',text('Optional · 10,000 centered at 0, 0 across three dimensions, 1.21.9+. Other requests stay in review.',
        '1.21.9 이상에서 원점 중심 10,000블록을 세 차원에 적용할 수 있습니다. 다른 설정은 검토용으로 저장합니다.')));
      if (border) {
        field(d,text('Side in blocks','한 변 (블록)'),border.side_blocks,n=>border.side_blocks=n,{min:32,key:'side_blocks'});
        pair(d,border.center,text('Center','중심'),(i,n)=>border.center[i]=n);
      }
      d.append(button(border?text('Remove border','경계 제거'):text('+ Set border','+ 경계 설정'),act(()=>{
        if (border) delete spec.play_border;
        else spec.play_border={center:[0,0],side_blocks:10000};
      })));
    }
  }
  let uploadProblem=false;
  function stage(status) {
    const el=$('#map-stage');
    el.dataset.stage=status;
    el.textContent=status==='managed'?text('Managed Vanilla','바닐라 배포 지원'):
      status==='review'?text('Review only','설정 검토 전용'):text('Check settings','설정 확인 필요');
  }
  function render(spec, report) {
    stage(report.planOnly?'review':'managed');
    const raw=report.planOnly?{review_only:true,settings:spec}:spec;
    const json=model.stringify(raw,true);
    if (new TextEncoder().encode(json).length+1>=65536) throw Error('JSON · 64 KiB');
    const frag=document.createDocumentFragment();
    // Highlight values as text nodes, including nested coordinates and lists.
    for (const line of json.split('\n')) {
      const pos=line.indexOf('": ');
      if (frag.childNodes.length) frag.append('\n');
      if (pos<0) {frag.append(line);continue;}
      frag.append(line.slice(0,pos+3));
      const value=node('em',line.slice(pos+3));
      if (line.includes('"minecraft_version"')) value.id='map-version';
      frag.append(value);
    }
    code.replaceChildren(frag);
    const old=model.template(current), list=$('.changes dl');
    list.replaceChildren();
    const keys=new Set([...Object.keys(spec),...Object.keys(old)]);
    for (const key of keys) {
      const before=model.stringify(old[key]??null), after=model.stringify(spec[key]??null);
      if (before===after) continue;
      list.append(node('dt',key),node('dd',before+' → '+after));
    }
    const edited=!!list.childNodes.length;
    changes.hidden=!edited;
    const file=report.planOnly?'my-'+current+'.review.json':edited?'my-'+current+'.json':'examples/'+current+'.json';
    path.textContent=file;
    $('.review-hint').hidden=!report.planOnly;
    commands.hidden=report.planOnly;
    MCOperations.extension($('#map-extensions'),current,spec.minecraft_version,file,next=>{
      const radio=[...versions.querySelectorAll('input')].find(el=>el.value===next);
      radio.checked=true;
      radio.dispatchEvent(new Event('change',{bubbles:true}));
    },report.planOnly);
    $('#scenario-note a').hidden=false;
    $('.custom-hint').hidden=!edited;
    $('.original-hint').hidden=edited;
    const command='python -B -m mcagent deploy '+file;
    $('.example-command').textContent=report.planOnly?'':command+' --dry-run';
    $('.deploy-command').textContent=report.planOnly?'':command+' --approve CITY_SHA256 --accept-eula';
    $('#map-platform').textContent='Java '+catalog.versions[spec.minecraft_version]+'+ · '+spec.minecraft_version;
    const format=n=>n.toLocaleString('en-US');
    coverage.hidden=!report.totals.chunks;
    if (!coverage.hidden) {
      const areas=spec.build_areas || [{width:spec.size,depth:spec.size}];
      coverage.querySelector('strong').textContent=areas.length===1
        ?format(areas[0].width)+' × '+format(areas[0].depth)
        :format(report.totals.columns_requested);
      coverage.querySelector('b').textContent=format(report.totals.chunks);
    }
    const points=report.map?.points || [], houses=report.map?.doors.length;
    const markers=$('.marker-list div');
    markers.replaceChildren();
    for (const {id,feet,optional} of points) {
      const name=id.startsWith('gate_')?text('Gate ','이동 ')+id.slice(5):
        optional===undefined?id:(optional?text('Detour ','샛길 '):text('Stop ','필수 '))+id.split('_')[1];
      const item=button(name,()=>MCMapPreview.focus(feet[0],feet[2]));
      item.append(node('code',feet.join(', ')));
      markers.append(item);
    }
    const hints=[];
    if (houses) hints.push(text('House entrances ','주택 출입구 ')+houses);
    if (points[0]?.optional!==undefined) hints.push(text('Required ','필수 ')+points.filter(p=>!p.optional).length,
                                                    text('Optional ','선택 ')+points.filter(p=>p.optional).length);
    if (spec.play_border) hints.push(text('Border ','경계 ')+format(spec.play_border.side_blocks));
    if (report.totals.columns_preserved) hints.push(text('Edge columns kept ','가장자리 보존 열 ')+format(report.totals.columns_preserved));
    if (report.big) hints.push(text('Capacity review required','대형 구역 용량 검토 필요'));
    $('#map-summary').textContent=hints.join(' · ');
    MCMapSpace.show(metrics,spec);
  }
  function update() {
    if (!importing) {uploadProblem=false;$('#import-error').hidden=true;}
    serial++;
    spec.seed=/^[+-]?\d{1,19}$/.test(seed.value.trim())?BigInt(seed.value.trim()):seed.value;
    spec.backup_hours=hours.value===''?null:Number(hours.value);
    if (!size.disabled) spec.size=size.value===''?null:Number(size.value);
    if (!difficulty.disabled) spec.difficulty=difficulty.value;
    if (!features.disabled) {
      const checked=choices.filter(box=>box.checked).map(box=>box.value);
      if (checked.length!==spec.features.length || !checked.every(s=>spec.features.includes(s))) spec.features=checked;
      $('.flat-hint').hidden=!!checked.length;
    }
    drafts.set(current,spec);
    $('.deploy-guide').open=false;
    let invalid='';
    for (const el of editor.querySelectorAll('input, select')) {
      if (el.disabled) continue;
      const bad=el===seed ? typeof spec.seed!=='bigint' || BigInt.asIntN(64,spec.seed)!==spec.seed :
        !el.validity.valid || el.type==='number' && !/^-?\d+$/.test(el.value);
      el.setAttribute('aria-invalid',String(bad));
      if (bad && !invalid) invalid=el.dataset.field || el.name || 'JSON';
    }
    $('#seed-error').hidden=seed.getAttribute('aria-invalid')!=='true';
    lock.disabled=!$('#seed-error').hidden && !lock.checked;
    try {
      if (uploadProblem) throw Error(text('Select another file or edit to resume.','다른 파일을 선택하거나 설정을 수정하세요.'));
      if (invalid) throw Error(invalid+' · '+text('Check this field','입력값을 확인하세요.'));
      const report=model.analyze(spec,current);
      render(spec,report);
      $('.config pre').hidden=$('.config .copy').disabled=download.disabled=false;
      $('.invalid-map').hidden=error.hidden=true;
      MCMapPreview.update(spec,current,report.map);
    } catch (err) {
      stage('invalid');
      MCOperations.extension($('#map-extensions'));
      $('#scenario-note a').hidden=true;
      error.hidden=false;
      error.textContent=ko()&&err.ko?err.ko:err.message;
      code.replaceChildren();
      $('.example-command').textContent=$('.deploy-command').textContent='';
      $('#map-summary').textContent=$('#map-platform').textContent='';
      path.textContent='my-'+current+'.json';
      $('.invalid-map').hidden=false;
      $('.config pre').hidden=$('.config .copy').disabled=download.disabled=commands.hidden=true;
      $('.review-hint').hidden=changes.hidden=coverage.hidden=metrics.hidden=true;
      MCMapPreview.update(null,current);
    }
  }
  function show(id, imported, profile='original') {
    if (imported) {
      const box=$('#map-extensions');
      box.dataset.scenario=id;
      box.dataset.profile=profile;
    }
    const switching=current!==id;
    current=id;
    if (!options().includes(current)) filter='all';
    if (switching) extra.replaceChildren();
    spec=imported || drafts.get(id) || model.template(id);
    if (imported) locks.delete(id);
    lockSeed();
    seed.value=String(spec.seed);
    hours.value=spec.backup_hours ?? '';
    size.disabled=size.parentElement.hidden=!Object.hasOwn(spec,'size');
    size.min=$('#min-size').textContent=id==='quest'?'256':'128';
    size.value=spec.size ?? '';
    difficulty.disabled=difficulty.parentElement.hidden=!Object.hasOwn(spec,'difficulty');
    const rule=catalog.schema.allOf.find(x=>x.if.properties.preset.const===id)?.then.properties.difficulty;
    for (const item of difficulty.options) item.disabled=!!rule &&
      (rule.const ? item.value!==rule.const : !!rule.enum && !rule.enum.includes(item.value));
    if (rule?.const) difficulty.disabled=true;
    difficulty.value=spec.difficulty || 'normal';
    features.disabled=features.hidden=!['city','village'].includes(id);
    for (const box of choices) box.checked=!!spec.features?.includes(box.value);
    for (const radio of versions.querySelectorAll('input')) radio.checked=radio.value===spec.minecraft_version;
    menu(); heading(); rebuild(); update();
  }
  for (const li of versions.querySelectorAll('li')) {
    const label=node('label'), input=node('input'), number=node('span',li.textContent.trim());
    input.type='radio';input.name='minecraft_version';input.value=number.textContent;
    input.setAttribute('aria-describedby',li.parentElement.getAttribute('aria-labelledby'));
    input.onchange=()=>{spec.minecraft_version=input.value;update();};
    label.append(input,number);li.replaceChildren(label);
  }
  for (const item of picker.querySelectorAll('input')) item.onclick=()=>show(item.value);
  for (const b of $$('.preset-filter button')) b.onclick=()=>{
    filter=b.dataset.filter;show(options().includes(current)?current:options()[0]);
  };
  preset.onchange=()=>show(preset.value);
  editor.oninput=update;
  $('.random-seed').onclick=()=>{seed.value=String(crypto.getRandomValues(new BigInt64Array(1))[0]);update();};
  $('.reset-map').onclick=()=>show(current,model.template(current));
  $('.import-button').onclick=()=>files.click();
  files.onchange=async()=>{
    const file=files.files[0]; files.value='';
    if (!file) return;
    const ticket=++serial;
    try {
      if (file.size>=65536) throw Error('64 KiB');
      const raw=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
      if (ticket!==serial) return;
      const preferred=/^(?:my-)?(village|city)\.json$/.exec(file.name)?.[1];
      const result=model.read(raw,preferred);
      show(result.id,result.settings);
    } catch (e) {
      if (ticket!==serial) return;
      const label=$('#import-error');
      label.hidden=false;label.textContent=text('Import failed · ','불러오기 실패 · ')+(ko()&&e.ko?e.ko:e.message);
      importing=uploadProblem=true;update();importing=false;
    }
  };
  download.onclick=()=>{
    if (download.disabled || !code.textContent) return;
    const link=node('a');link.download=path.textContent.split('/').pop();
    link.href=URL.createObjectURL(new Blob([code.textContent+'\n'],{type:'application/json'}));
    link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
  document.querySelector('#quick-start a[href="#example"]').onclick=()=>show('city');
  picker.hidden=editor.hidden=download.hidden=browser.hidden=false;
  for (const link of $$('.jump-config')) link.hidden=false;
  show(current);
  return {open(map,profile){
    filter='all';
    show(map.preset,map,profile);
    location.hash='example';
    preset.focus({preventScroll:true});
    browser.scrollIntoView({block:'start'});
  },translate(){
    menu();heading();rebuild();
    importing=uploadProblem;update();importing=false;MCMapPreview.translate();
  }};
};
