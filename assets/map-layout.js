// Pure surface projection of mcagent.world.layout, settlements and adventures.
// Coordinates are half open. The preview never allocates the requested world.
globalThis.MCMapLayout = (() => {
  'use strict';
  const {floor,min,max,abs} = Math;
  const catalog = globalThis.MCMapCatalog;
  const inside = ([a,b,c,d],x,z) => a<=x && x<c && b<=z && z<d;
  const overlap = (a,b) => globalThis.MCMapModel.intersects(a,b);
  const flat = {y:64,block:'grass_block',kind:'ground'};
  const saved = {...flat,kind:'protected'};
  const empty = {y:64,block:'grass_block',kind:'outside'};
  const unknown = {y:0,block:'unknown',kind:'plan'};
  const f = (seed, name, count) => {
    let n = Number(BigInt.asUintN(32,seed ^ (seed >> 32n)));
    for (const letter of name) n = Math.imul(n ^ letter.charCodeAt(0), 16777619);
    return (n >>> 0) % count;
  };
  function require(ok, en, ko) {
    if (!ok) throw Object.assign(new Error(en),{ko});
  }
  function build(spec, boxes, protect, big) {
    const opt = spec.options || {};
    const stamps = [], walks = [], points = [], doors = [];
    const [l,t,u,v] = boxes[0] || [0,0,0,0];
    const cx = floor((l+u)/2), cz = floor((t+v)/2);
    const half = min(-l,u-1), north = -t;
    const seed = BigInt(spec.seed);
    let refs = 0, pathSamples = 0;
    const index = new Map();
    const tile = (a,b) => a*65536 + b;
    function reserve(box, id) {
      require(!protect.some(p=>overlap(box,p)), id+' touches protected chunks',id+' · 보호 청크와 겹칩니다.');
    }
    function paint(box,kind,block,y=64,passage) {
      const [x,z,r,b] = box;
      const a = floor(x/64), c = Math.ceil(r/64), d = floor(z/64), e = Math.ceil(b/64);
      refs += (c-a)*(e-d);
      require(stamps.length<150000 && refs<=350000,'Split this layout into smaller jobs','배치를 나누세요.');
      const entry = {box, value:{kind,block,y}, passage};
      stamps.push(entry);
      for (let i=a;i<c;i++) for (let j=d;j<e;j++) {
        const id = tile(i,j);
        if (!index.has(id)) index.set(id,[]);
        index.get(id).push(entry);
      }
    }
    function find(x,z) {
      if (protect.some(p=>inside(p,x,z))) return {value:saved};
      if (big || !boxes.length) return {value:unknown};
      if (!boxes.some(p=>inside(p,x,z))) return {value:empty};
      const here = index.get(tile(floor(x/64),floor(z/64))) || [];
      for (let i=here.length-1;i>=0;i--) if (inside(here[i].box,x,z)) return here[i];
      return {value:flat};
    }
    function walk(...xyz) {
      for (let i=1;i<xyz.length;i++) {
        const [x,y,z] = xyz[i-1], [a,h,b] = xyz[i];
        const n = abs(a-x)+abs(b-z);
        pathSamples += n+1;
        require(pathSamples<=120000,'Split the route','경로를 더 작은 단위로 나누세요.');
        walks.push([x,y,z,a,h,b,n]);
      }
    }
    function validateWalks() {
      for (const [x,y,z,a,h,b,n] of walks) for (let i=0;i<=n;i++) {
        const m = max(n,1);
        const X=x+floor((a-x)*i/m), Z=z+floor((b-z)*i/m), Y=y+floor((h-y)*i/m);
        const {value,passage} = find(X,Z);
        require(value.y === Y-1 && value.block !== 'water' || passage === Y-1,
                'Blocked route at '+[X,Y,Z], '길이 막힌 위치 '+[X,Y,Z]);
      }
    }
    function street([x,z],[a,b],width,h=64,kind='road') {
      const r = floor(width/2);
      paint([min(x,a)-r,min(z,b)-r,max(x,a)+r+1,max(z,b)+r+1],kind,'smooth_stone',h);
      walk([x,h+1,z],[a,h+1,b]);
    }
    function link([x,z],[a,b],width) {
      street([x,z],[x,b],width);
      street([x,b],[a,b],width);
    }
    function stamp(kind,x,z,side,key,h,transform=(a,b)=>[a,b]) {
      const rows = catalog.shapes[[kind,Number(side),f(seed,key,3)].join(':')];
      for (const [dx,dz,dy,block,clear] of rows) {
        const [a,b] = transform(x+dx,z+dz);
        paint([a,b,a+1,b+1],kind,catalog.blocks[block],h+dy,clear ? h : undefined);
      }
    }
    function house(name,x,z,side,h) {
      reserve([x+6,z+6,x+18,z+19],name);
      stamp('houses',x+4,z+4,side,[name,x,z].join(':'),h);
      const a=x+12, b=z+(side?16:8), road=z+(side?24:0);
      paint([a-1,min(b,road)+1,a+2,max(b,road)],'path','smooth_stone',h);
      walk([a,h+1,road],[a,h+1,b]);
      doors.push([a,h+1,b]);
    }
    function site(x,z) {
      require(u-l>=x && v-t>=z && l<=-2 && t<=-2 && u>2 && v>2,
        'Include spawn and at least '+x+' × '+z+' blocks','스폰을 포함해 최소 '+x+' × '+z+'블록이 필요합니다.');
    }
    function farmstead() {
      const n=opt.beds_per_side ?? 2, minimum=n*6+4;
      for (const [i,rect] of boxes.entries()) {
        const [x,z,a,b] = rect, name=spec.build_areas[i].id;
        reserve(rect,name);
        require(!boxes.slice(0,i).some(p=>overlap(rect,p)) && !overlap(rect,[-2,-2,3,3]),
                'Move plot '+name+' clear of spawn and other plots',name+' · 스폰이나 다른 부지를 피하세요.');
        require(min(a-x,b-z)>=minimum,'Minimum side '+minimum,'한 변의 최소 크기 '+minimum);
        paint(rect,'path','smooth_stone');
        paint([x+1,z+1,a-1,b-1],'canal','water');
        paint([x+2,z+2,a-2,b-2],'path','oak_planks');
        for (let j=0;j<n;j++) for (let k=0;k<n;k++) {
          const A=x+3+floor((a-x-4)*j/n), B=z+3+floor((b-z-4)*k/n);
          const C=x+1+floor((a-x-4)*(j+1)/n), D=z+1+floor((b-z-4)*(k+1)/n);
          const mid=floor((B+D)/2);
          paint([A,B,C,D],'bed','dirt');
          paint([A,mid,C,mid+1],'canal','water');
        }
        const mid=floor((z+b)/2);
        paint([x,mid-1,x+3,mid+2],'path','oak_planks');
        for (const X of [x,a-1]) for (const Z of [z,b-1]) paint([X,Z,X+1,Z+1],'lamp','sea_lantern',67);
        points.push({id:name,feet:[x,65,mid]});
      }
    }
    function harbor() {
      const turn = v-t>u-l;
      site(turn ? 224 : 320,turn ? 320 : 224);
      const point = (a,b) => turn ? [cx+b,cz+a] : [cx+a,cz+b];
      const rect = (a,b,c,d) => [...point(a,b),...point(c,d)];
      const feet = (a,b) => {const [x,z]=point(a,b);return [x,65,z];};
      const edge = floor(max(u-l,v-t)/2)-24;
      reserve(rect(-edge-3,16,edge+3,109),'harbor');
      link([0,0],[cx,cz],3);
      paint(rect(-edge-3,35,edge+3,106),'quay','stone_bricks');
      paint(rect(-edge,40,edge,102),'water','water',62);
      paint(rect(-edge,33,edge,38),'road','smooth_stone');
      paint(rect(-edge,103,edge,108),'road','smooth_stone');
      paint(rect(-1,0,2,36),'road','smooth_stone');
      walk(feet(0,0),feet(0,35));
      for (const b of [35,105]) walk(feet(-edge,b),feet(edge-1,b));
      for (const s of [-1,0]) stamp('market',s*16,16,s<0,'stall'+s,64,point);
      const count = opt.piers ?? 3, length = opt.pier_length ?? 28;
      for (let i=1;i<=count;i++) {
        const x=floor(i*edge*2/(count+1))-edge;
        paint(rect(x-2,40,x+3,40+length),'pier','spruce_planks');
        for (const p of [x-2,x+2]) paint(rect(p,39+length,p+1,40+length),'lamp','sea_lantern',66);
        points.push({id:'pier_'+i,feet:feet(x,39+length)});
        walk(feet(x,35),feet(x,39+length));
      }
      for (const x of [-edge+12,edge-12]) {
        paint(rect(x-3,40,x+4,102),'bridge','stone_bricks');
        for (const p of [x-3,x+3]) {
          paint(rect(p,40,p+1,102),'bridge','stone_bricks',65);
          for (let b=42;b<100;b+=14) paint(rect(p,b,p+1,b+1),'lamp','sea_lantern',66);
        }
        walk(feet(x,35),feet(x,105));
      }
    }
    function districts() {
      site(64,64);
      const w=opt.road_width ?? 3, nodes=new Map(), graph=new Map(), occupied=[];
      let total=0;
      for (const {id,center:[x,z],radius:r,min_houses:n} of spec.districts) {
        const box=[x-r,z-r,x+r,z+r];
        require(!nodes.has(id),'Duplicate district · '+id,'지구 ID 중복 · '+id);
        require(l<=x-r && t<=z-r && x+r<=u && z+r<=v && !occupied.some(b=>overlap(b,box)),
                id+' overlaps or leaves the site',id+' · 겹치거나 부지를 벗어납니다.');
        total+=n;
        require(n<=(2*floor(r/24))**2 && total<=640,
                id+' · increase radius or reduce houses (640 total)',id+' · 반경을 늘리거나 주택 수를 줄이세요. 전체 최대 640채');
        nodes.set(id,[x,z]); graph.set(id,new Set()); occupied.push(box);
      }
      for (const [a,b] of spec.links) {
        require(graph.has(a) && graph.has(b) && !graph.get(a).has(b),
                'Check link '+[a,b],'중복 또는 미등록 연결 '+[a,b]);
        graph.get(a).add(b); graph.get(b).add(a);
      }
      const start=spec.districts[0].id;
      const visited=new Set([start]);
      for (const id of visited) for (const next of graph.get(id)) visited.add(next);
      require(visited.size===nodes.size,'Connect all districts','모든 지구를 연결하세요.');
      link([0,0],nodes.get(start),w);
      for (const [a,b] of spec.links) link(nodes.get(a),nodes.get(b),w);
      for (const {id,center:[x,z],radius,min_houses:n} of spec.districts) {
        const r=floor(radius/24), lots=[];
        for (let i=-r;i<r;i++) for (let j=-r;j<r;j++) lots.push([i,j,(2*i+1)**2+(2*j+1)**2]);
        lots.sort((a,b)=>a[2]-b[2]||a[1]-b[1]||a[0]-b[0]);
        lots.length=n;
        const reach=max(...lots.map(([i,j])=>max(abs(i),i+1,abs(j),j+1)))*24-4;
        street([x,z-reach],[x,z+reach],w);
        for (const row of new Set(lots.map(([,j])=>j+Number(j<0)))) {
          const lane=z+24*row;
          street([x-reach,lane],[x+reach,lane],w);
        }
        for (const [i,j] of lots) house(id,x+24*i,z+24*j,j<0,64);
        points.push({id,feet:[x,65,z]});
      }
    }
    function hillside() {
      const levels=opt.levels ?? 3, n=opt.houses_per_level ?? 4, rise=opt.rise ?? 4;
      site((n+n%2)*24+24,levels*64+48);
      const left=cx-(n+n%2)*12;
      let prev=[cx,65,cz];
      link([0,0],[cx,cz],3);
      for (let i=1;i<=levels;i++) {
        const z=cz-32*i, h=64+rise*i, id='terrace_'+i;
        const box=[left-8,z-21,2*cx-left+8,z+8];
        reserve(box,id); paint(box,'slope','grass_block',h);
        for (let k=0;k<3;k++) for (const edge of [left-8+k,2*cx-left+7-k])
          paint([edge,z-21,edge+1,z+8],'slope','andesite',h-3+k);
        const start=z+8+rise;
        reserve([cx-1,z,cx+2,start+1],id);
        for (let b=z;b<=prev[2];b++) paint([cx-1,b,cx+2,b+1],'road','smooth_stone',h-min(rise,max(0,b-z-8)));
        walk(prev,[cx,h-rise+1,start],[cx,h+1,z+8],[cx,h+1,z]);
        prev=[cx,h+1,z];
        street([left,z],[2*cx-left,z],3,h);
        for (let j=0;j<n;j++) house(id,left+24*(j+Number(n%2 && j>=floor(n/2))),z-24,true,h);
        points.push({id,feet:prev});
      }
    }
    const home=[0,65,0];
    function path(w,...path) {
      for (let i=1;i<path.length;i++) {
        const [x,y,z]=path[i-1], [a,,b]=path[i];
        street([x,z],[a,b],w,y-1,'path');
      }
    }
    function goals(main,side=[]) {
      for (const [optional,group] of [main,side].entries()) for (const [i,feet] of group.entries()) {
        const [x,y,z]=feet, id=(optional?'side_':'step_')+(i+1);
        const accent=optional?'blue_wool':'yellow_wool';
        const block=['deepslate_bricks','bricks','stone_bricks'][f(seed,id,3)];
        reserve([x-4,z-4,x+5,z+5],id);
        for (const [r,material] of [[4,block],[3,accent],[2,'smooth_stone'],[1,'sea_lantern']])
          paint([x-r,z-r,x+r+1,z+r+1],'marker',material,y-1);
        for (const a of [x-4,x+4]) for (const b of [z-4,z+4]) paint([a,b,a+1,b+1],'lamp','sea_lantern',y+2);
        points.push({id,feet,optional:!!optional});
      }
    }
    function extent(x,z) {
      require(half>=x && north>=z && v>4,'Extend the site around spawn','스폰 주변의 생성 구역을 넓혀 주세요.');
    }
    function trail() {
      extent(64,72);
      const x=half-10, z=floor((min(north,v-1)-10)/2), w=opt.path_width ?? 5;
      require(z>=28,'Extend the trail south','남쪽으로 구역을 넓혀 주세요.');
      const short=opt.required_stops===3;
      const main=[[0,65,-z],[x,65,-z],[x,65,z],[-x,65,z],[-x,65,-z],[-floor(x/2),65,-z]].slice(0,short?3:6);
      const side=[[x,65,-2*z],[x,65,2*z],[short?0:-x,65,-2*z]].slice(0,opt.side_trails ?? 3);
      path(w,home,...main,...(short?[[0,65,z],home]:[main[0]]));
      side.forEach((p,i)=>path(3,main[[1,2,short?0:4][i]],p));
      for (let a=(short?0:-x)+16;a<x-10;a+=24) if (abs(a)>6 && abs(a+floor(x/2))>6)
        for (const b of [-z-5,z+5]) paint([a,b,a+1,b+1],'lamp','sea_lantern',66);
      goals(main,side);
    }
    function maze() {
      extent(64,104);
      const w=opt.corridor_width ?? 3, r=opt.room_radius ?? 8;
      const a=min(floor((north-r-2)/4),floor((half-r-2)/2));
      require(a>=2*r+5,'Add room for the maze','미궁의 방을 놓을 공간이 부족합니다.');
      const main=[[0,65,-a],[-2*a,65,-a],[-2*a,65,-3*a],[2*a,65,-3*a],[2*a,65,-a]];
      const side=[[-2*a,65,-4*a],[2*a,65,-4*a]];
      const box=[-2*a-r-2,-4*a-r-2,2*a+r+3,-a+r+3];
      reserve(box,'maze'); paint(box,'wall','chiseled_stone_bricks',68);
      for (const [x,,z] of [...main,...side]) {
        paint([x-r,z-r,x+r+1,z+r+1],'room','polished_andesite');
        paint([x-r+1,z-r+1,x+r,z+r],'room','andesite');
      }
      path(w,home,main[0],main[1],main[2],[-a,65,-3*a],[-a,65,-2*a],[a,65,-2*a],[a,65,-3*a],
           main[3],main[4],main[0]);
      path(w,main[2],side[0]); path(w,main[3],side[1]);
      goals(main,side);
    }
    function roof() {
      extent(56,42);
      const w=opt.path_width ?? 3, h=opt.height ?? 3, r=floor(w/2);
      const a=floor((half-10)/2), z=10-north;
      const main=[-2,-1,0,1,2].map(i=>[i*a,65+h,z]);
      reserve([-2*a-6,z-6,2*a+7,z+7+h],'roof');
      for (const [x] of main) paint([x-6,z-6,x+7,z+7],'roof','oak_planks',64+h);
      path(w,...main);
      for (const p of [main[0],main[4]]) {
        const [x]=p, base=z+6+h;
        path(w,home,[x,65,0]);
        paint([x-r,base,x+r+1,1],'path','smooth_stone');
        for (let i=1;i<=h;i++) paint([x-r,base-i,x+r+1,base-i+1],'stair','oak_planks',64+i);
        walk([x,65,0],[x,65,base],[x,65+h,z+6],p);
      }
      goals(main);
    }
    const builders = {farmstead,harbor,three_centers:districts,hillside,
                      forked_trail:trail,courtyard_maze:maze,roof_walk:roof};
    if (!big && boxes.length) {
      if (catalog.presets[spec.preset]?.scenario)
        MCMapVenues.build(spec,boxes[0],{paint,require,reserve,overlap,points,random:(key,n)=>f(seed,key,n)});
      else builders[spec.preset]();
      validateWalks();
    }
    const work = boxes.length ? boxes : [[-32,-32,32,32]];
    const [X,Z,R,B] = [min(...work.map(b=>b[0])), min(...work.map(b=>b[1])),
                       max(...work.map(b=>b[2])), max(...work.map(b=>b[3]))];
    const [bx,bz]=spec.play_border?.center ?? [0,0], radius=(spec.play_border?.side_blocks ?? 0)/2;
    const left=floor(min(X,bx-radius)), top=floor(min(Z,bz-radius));
    const right=Math.ceil(max(R,bx+radius)), bottom=Math.ceil(max(B,bz+radius));
    const size=max(right-left,bottom-top,32);
    const center=[floor((right+left)/2),floor((bottom+top)/2)];
    // Fill only a screen-sized tile. An index, not a column array, backs each pixel.
    function raster({left,top,span},width) {
      const values=[empty,flat,saved,unknown];
      const data=new Int32Array(width*width);
      const scale=(x,origin)=>max(0,min(width,Math.ceil((x-origin)*width/span)));
      function fill([x,z,r,b],id) {
        const a=scale(x,left), c=scale(r,left);
        if (a>=c) return;
        const end=scale(b,top);
        for (let row=scale(z,top);row<end;row++) data.fill(id,row*width+a,row*width+c);
      }
      if (!boxes.length || big) data.fill(3);
      else {
        for (const rect of boxes) fill(rect,1);
        for (const {box,value} of stamps) {
          const target = boxes.length===1 ? [max(box[0],l),max(box[1],t),min(box[2],u),min(box[3],v)] : box;
          fill(target,values.push(value)-1);
        }
      }
      for (const rect of protect) fill(rect,2);
      return i=>values[data[i]];
    }
    return {size,center,focus:[floor((X+R)/2),floor((Z+B)/2),max(R-X,B-Z,32)],
      boxes,protect,points,doors,kinds:new Set(stamps.map(s=>s.value.kind)),
      plan:big || !boxes.length,at:(x,z)=>find(x,z).value,raster};
  }
  return Object.freeze({build});
})();
