// A top-down projection of mcagent.scenarios and mcagent.world.venues.
// Use half-open stamps. Nothing in the editor runs the server's game functions.
globalThis.MCMapVenues = (() => {
  'use strict';
  const {ceil,floor,max,min,sqrt} = Math;
  const sky = ['solo_sky','coop_isles','tiered_isle'];
  const plots = ['commons','town_alliance','growing_farm','market_district'];
  function grid(count,side,stride=side) {
    const n=ceil(sqrt(count));
    return [side+(n-1)*stride,side+floor((count-1)/n)*stride,n,stride];
  }
  function footprint(id,p) {
    if (plots.includes(id)) return grid(p.plots,p.width+10);
    switch (id) {
      case 'fishing_isles':return grid(p.islands,80,p.spacing);
      case 'trade_route':return [496,32+floor(p.span/496)*16];
      case 'canal_puzzle':return [160+p.rooms*24,p.floors*40];
      case 'guardian_raid':case 'coop_defense':return grid(p.instances??1,64);
      case 'seasonal_ranch':return grid(p.pens,32);
      case 'drop_course':return grid(p.goals,32);
      case 'parkour_chain':return [12+p.goals*(p.gap+5),32];
      case 'solo_sky':return grid(p.stages,p.width+16,p.spacing);
      case 'coop_isles':return grid(p.islands,64,p.spacing);
      case 'tiered_isle':return grid(p.stages,p.width+24);
      case 'resource_cycle':return grid(4,48);
      case 'growth_quarry':return grid(p.stages,48);
      case 'layer_mine':return [64+p.layers*(p.depth+24),64];
      case 'capture':case 'closing_ring':return Array(2).fill(max(88,(p.diameter??32)+56));
      case 'build_hub':case 'season_network':case 'adventure_region':return grid(p.worlds,80);
      default:throw Error('Unknown Vanilla site');
    }
  }
  function fit(spec) {
    const [w,d]=footprint(spec.preset,spec.options).map(n=>ceil((n+32)/16)*16);
    return {width:w,depth:d,origin:[32,-d/2]};
  }

  function build(spec,box,{paint,require,reserve,overlap,points,random}) {
    const [l,t,u,v]=box, id=spec.preset, p=spec.options;
    const [w,d,n,pitch]=footprint(id,p);
    const cx=floor((l+u)/2), cz=floor((t+v)/2);
    const X=floor((l+u-w)/2), Z=floor((t+v-d)/2);
    reserve(box,id);
    require(!overlap(box,[-16,-16,16,16]),'Keep a clear 32 × 32 spawn square','스폰 중앙 32 × 32 블록을 비워 주세요.');
    require(w+32<=u-l && d+32<=v-t,'Site needs at least '+(w+32)+' × '+(d+32)+' blocks',
      '부지 크기를 '+(w+32)+' × '+(d+32)+' 블록 이상으로 늘려 주세요.');
    const cell=i=>{
      const r=floor((w-(n-1)*pitch)/2);
      return [X+r+i%n*pitch,Z+r+floor(i/n)*pitch];
    };
    const light='sea_lantern', wood='oak_planks', gold='yellow_wool', stone='stone_bricks', path='smooth_stone';
    const colours=['red_wool','blue_wool','green_wool','purple_wool'];
    const ores=['coal_ore','copper_ore','iron_ore','gold_ore','diamond_ore','emerald_ore'];
    const square=(x,z,r)=>[x-r,z-r,x+r+1,z+r+1];
    function ring([x,z,a,b],kind,block,h) {
      for (const edge of [[x,z,a,z+1],[x,b-1,a,b],[x,z+1,x+1,b-1],[a-1,z+1,a,b-1]]) paint(edge,kind,block,h);
    }
    const lamp=(x,z)=>paint(square(x,z,0),'lamp',light,67);
    const mark=(x,z,block=light,h=64)=>paint(square(x,z,0),'marker',block,h);
    const gates=[], goals=[], extras=[];
    function building(kind,x,z,key,y=64) {
      const data=MCMapCatalog.shapes[[kind,1,random(key,3)].join(':')];
      for (const [a,b,h,block] of data)
        paint(square(x+a-8,z+b-8,0),kind,MCMapCatalog.blocks[block],y+h);
    }
    const gate=(x,y,z)=>gates.push({id:'gate_'+(gates.length+1),feet:[x,y,z]});
    function step(feet,optional=false) {
      const a=optional?extras:goals;
      a.push({id:(optional?'side_':'step_')+(a.length+1),feet,optional});
    }

    function islands() {
      const fishing=id==='fishing_isles';
      paint([X,Z,X+w,Z+d],fishing?'water':'void',fishing?'water':'bedrock',fishing?63:-64);
      for (let i=0;i<(p.islands??p.stages);i++) {
        const [x,z]=cell(i);
        const m=fishing?29:id==='solo_sky' && i?15:p.width??37;
        const y=fishing?64:88+(id==='tiered_isle'?5*i:0);
        const a=x-floor(m/2),b=z-floor(m/2);
        paint([a,b,a+m,b+m],'island','grass_block',y);
        if (fishing) {
          paint([x-1,z-2,x+2,z+14],'path',wood);
          paint([a+1,z+11,a+m-1,z+14],'path',wood);
          building('houses',x-6,z-8,'house_'+i);
          building('market',x+7,z-7,'market_'+i);
          for (let j=0;j<p.piers;j++) {
            const c=a+floor((j+1)*m/(p.piers+1));
            paint([c-1,z+13,c+2,z+27],'pier',wood);
            lamp(c+1,z+26);
          }
          mark(x,z);
        } else {
          for (let j=0;j<floor(m/5);j++) {
            const cut=floor(m/5)-j;
            for (const left of [a,a+m-cut]) for (const top of [b+j,b+m-j-1])
              paint([left,top,left+cut,top+1],'void','bedrock',-64);
          }
          if (m>=37) building('houses',x,b+8,'lodge_'+i,y);
          for (let j=0;j<4;j++) {
            const ore=ores[(random('ore_'+i,6)+j+i)%6];
            paint(square(x+(j%2?-4:4),z+(j<2?-4:4),1),'ore',ore,y);
          }
          paint(square(x,z,1),'marker',light,y);
          paint(square(x,z+4,1),'marker',gold,y);
          if (id!=='coop_isles') step([x,y+1,z+4]);
        }
        gate(x,y+1,z);
      }
    }

    function lots() {
      const ranch=id==='seasonal_ranch', width=p.width??22, shops=p.shops??0;
      const r=ceil(sqrt(shops));
      require(3*r<=width,'Each stall needs 3 × 3 blocks','가판대당 3 × 3 블록이 필요합니다.');
      for (let i=0;i<(p.plots??p.pens);i++) {
        const [x,z]=cell(i), a=x-floor(width/2), b=z-floor(width/2), c=a+width, e=b+width;
        const farm=ranch||id==='growing_farm', m=farm?4:5;
        paint([a-m,b-m,c+m,e+m],'road',path);
        paint([a,b,c,e],farm?'bed':'plot',farm&&!ranch?'dirt':'grass_block');
        if (ranch) {
          ring([a,b,c,e],'wall','spruce_planks',66);
          paint([x-2,b-1,x+3,b+1],'stair',wood,65);
          paint([x-2,b+1,x+3,b+2],'stair',wood);
          paint([a+2,b+3,a+4,e-3],'canal','water');
          paint([c-6,b+3,c-2,e-3],'bed','yellow_terracotta');
        } else if (farm) {
          for (let j=a+4;j<c-1;j+=9) paint([j,b+1,j+1,e-1],'canal','water');
          paint([x-1,b,x+2,e],'path',wood);
          paint([a,z-1,c,z+2],'path',wood);
          if (i===0) for (let j=0;j<p.stages;j++) {
            const xx=a+1+j%4*floor((width-3)/3),zz=[b-3,z,e+2][floor(j/4)];
            mark(xx,zz,gold);
            step([xx,65,zz]);
          }
        } else {
          if (id==='town_alliance') {
            ring([a-1,b-1,c+1,e+1],'wall',stone,67);
            for (const j of [b-1,e]) paint([x-2,j,x+3,j+1],'path',wood);
            for (const xx of [a-2,c+1]) for (const zz of [b-2,e+1])
              paint(square(xx,zz,1),'tower','deepslate_bricks',69);
          }
          for (let j=0;j<shops;j++) {
            const xx=a+floor((2*(j%r)+1)*width/(2*r))-1, zz=b+floor((2*floor(j/r)+1)*width/(2*r))-1;
            paint([xx,zz,xx+3,zz+3],'market',colours[random('stall_'+i+'_'+j,4)],68);
            for (const col of [xx,xx+2]) paint(square(col,zz,0),'pillar',wood,68);
          }
          mark(x,b-3,colours[i%4]);
        }
        lamp(a-m+3,b-m+3);
        gate(x,65,b-3);
      }
    }

    function trade() {
      function pos(at) {
        const row=floor(at/496), shift=min(480,at%496);
        return [X+8+(row%2?480-shift:shift),65,Z+8+row*16+max(0,at%496-480)];
      }
      for (let i=0;i<p.span;) {
        const [x,,z]=pos(i);
        i=min(p.span,i+(i%496?16:480));
        const [xx,,zz]=pos(i);
        paint([min(x,xx)-2,min(z,zz)-2,max(x,xx)+3,max(z,zz)+3],'road',path);
      }
      gate(...pos(0));
      for (const [group,count] of [[1,p.optional],[0,p.goals]]) for (let j=0;j<count;j++) {
        let [x,,z]=pos(floor((j+1)*p.span/count));
        if (group) {
          if (x<=X+13 || x>=X+483) {
            const tip=x<=X+13?X+2:X+494;
            paint([min(x,tip),z-1,max(x,tip)+1,z+2],'path',wood);
            x=tip;
          } else {
            z+=6;
            paint([x-1,z-5,x+2,z+1],'path',wood);
          }
        }
        paint(square(x,z,1),'marker',group?'blue_wool':gold);
        step([x,65,z],!!group);
      }
    }

    function canal() {
      for (let i=0;i<p.floors;i++) {
        const z=Z+20+i*40, h=57-8*i, drop=65-h;
        const first=X+80, start=X+10, end=first+24*(p.rooms-1)+22;
        for (let j=0;j<=drop;j++) {
          paint([start+j,z-2,start+j+1,z+3],'stair',path,64-j);
          paint([end+j,z-2,end+j+1,z+3],'stair',path,h-1+j);
        }
        paint([start+drop+1,z-2,end,z+3],'tunnel','grass_block');
        for (let j=0;j<p.rooms;j++) paint([first+j*24-7,z-8,first+j*24+8,z+9],'tunnel','grass_block');
        for (let j=0;j<p.keys;j++) {
          const x=first+floor(j*p.rooms/p.keys)*24;
          step([x,h,z+(random('key_'+i+'_'+j,2)?5:-5)]);
          step([x+10,h,z]);
        }
        gate(start,65,z);
      }
    }

    function jumps() {
      if (id==='parkour_chain') {
        for (let i=0;i<=p.goals;i++) {
          const x=X+6+i*(p.gap+5);
          paint(square(x,cz,2),'platform',wood,75);
          paint(square(x,cz,1),'marker',i?gold:light,75);
          if (i) step([x,76,cz]); else gate(x,76,cz);
        }
      } else for (let i=0;i<p.goals;i++) {
        const [x,z]=cell(i);
        paint(square(x,z,4),'water','water');
        ring(square(x,z,6),'ring',light,65+floor(p.drop/2));
        paint([x-14,z-3,x-5,z+4],'platform',gold,64+p.drop);
        gate(x-12,65+p.drop,z);
      }
    }

    function vein(i,a,b,h,depth,ore) {
      const offset=random('vein_'+i,400);
      for (let j=0;j<400;j++) {
        const x=a+j%20,z=b+floor(j/20);
        const block=(j*137+(depth-1)*61+offset)%400<4*ore?ores[i%6]:'stone';
        paint(square(x,z,0),'ore',block,h+depth);
      }
      mark(a+10,b-1,light,h);
      gate(a+10,h+1,b-1);
    }
    function mines() {
      if (id==='layer_mine') {
        require(p.depth*p.layers<=120,'Mine descent exceeds 120 blocks','광산의 총 깊이는 최대 120블록입니다.');
        for (let i=0;i<p.layers;i++) {
          const h=64-(i+1)*p.depth, x=X+8+(p.depth+24)*i;
          for (let j=0;j<=p.depth;j++) paint([x+j,cz-2,x+j+1,cz+3],'stair',path,h+p.depth-j);
          paint([x+p.depth,cz-2,x+p.depth+25,cz+3],'path',path,h);
          vein(i,x+p.depth+2,cz+3,h,p.depth,p.ore);
        }
      } else for (let i=0;i<(p.stages??4);i++) {
        const [x,z]=cell(i),h=64-(p.stages?min(16,6+2*i):12);
        paint(square(x,z,12),'path',path,h);
        for (let j=0;j<=64-h;j++) paint([x-12+j,z-12,x-11+j,z-9],'stair',path,64-j);
        vein(i,x-10,z-9,h,64-h,p.ore??8+i);
      }
    }
    function arenas() {
      for (let i=0;i<(p.instances??1);i++) {
        const [x,z]=p.waves?cell(i):[cx,cz],r=p.waves?26:floor(w/2)-3;
        paint(square(x,z,r),'arena','polished_andesite');
        ring(square(x,z,r),'wall','deepslate_bricks',70);
        paint(square(x,z,4),'marker',gold);
        if (p.waves) {
          for (const a of [-1,1]) for (const b of [-1,1]) {
            paint(square(x+11*a,z+11*b,2),'tower',stone,67);
            lamp(x+13*a,z+13*b);
            paint(square(x+18*a,z+18*b,1),'marker','red_wool');
          }
          gate(x,65,z);
        } else {
          if (p.diameter) for (let j=0;j<=16;j+=4) ring(square(x,z,floor(p.diameter/2)+j),'ring',light,64);
          const dist=p.diameter?floor(p.diameter/2)+12:r-5;
          for (const [j,[a,b]] of [[1,0],[-1,0],[0,1],[0,-1]].slice(0,p.teams).entries()) {
            paint(square(x+a*dist,z+b*dist,3),'marker',colours[j]);
            gate(x+a*dist,65,z+b*dist);
          }
        }
      }
    }
    function hubs() {
      for (let i=0;i<p.worlds;i++) {
        const [x,z]=cell(i);
        paint(square(x,z,32),'district',['snow_block','grass_block','andesite','yellow_terracotta'][i%4]);
        paint([x-2,z-32,x+3,z+33],'road',path);
        paint([x-32,z-2,x+33,z+3],'road',path);
        for (let j=p.channels??p.instances;j<16;j++) if ((i+j)%3!==1)
          building(j%2?'houses':'market',x-24+16*(j%4),z-24+16*floor(j/4),'outpost_'+i+'_'+j);
        for (let j=0;j<(p.channels??p.instances);j++) {
          const a=x-24+16*(j%4),b=z-24+16*floor(j/4);
          paint(square(a,b,4),'gate',wood);
          paint([a-3,b,a+4,b+1],'gate',light,69);
          for (const xx of [a-3,a+3]) paint(square(xx,b,0),'tower',stone,69);
          if (p.instances) step([a,65,b]);
        }
        if (id==='build_hub' && i%2)
          for (let j=0;j<4;j++) paint([x+5+j*5,z+29,x+10+j*5,z+32],'ore',ores[j],67);
        mark(x,z);
        gate(x,65,z);
      }
    }
    paint(square(l+4,cz,2),'path',path);
    mark(l+4,cz);
    if (id==='fishing_isles'||sky.includes(id)) islands();
    else if (plots.includes(id)||id==='seasonal_ranch') lots();
    else if (id==='trade_route') trade();
    else if (id==='canal_puzzle') canal();
    else if (id==='parkour_chain'||id==='drop_course') jumps();
    else if (p.teams||p.waves) arenas();
    else if (p.worlds) hubs();
    else mines();
    points.push(...(goals.length?[...goals,...extras]:gates));
  }
  return Object.freeze({build,fit});
})();
