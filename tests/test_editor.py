"""Browser JSON, surface and area parity using only local templates."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from mcagent import catalog, capacity, opsdesign, scenarios
from mcagent.world import generator, space
from mcagent.world.layout import compile_layout
from mcagent.world.structures import BLOCKS
from tools.build_catalog import javascript
from tools.check_plan import ROOT

NODE = shutil.which("node")

PROGRAM = r"""
for (const name of ['catalog','space','model','venues','layout']) require('./assets/map-'+name+'.js');
const model=MCMapModel;
const requests=JSON.parse(require('fs').readFileSync(0,'utf8'));
const results=requests.map(({raw,id,coords,versions})=>{
  try {
    const {settings,map,planOnly,totals}=model.read(raw,id);
    const exported=model.stringify(planOnly?{review_only:true, settings}:settings,true);
    const after=model.read(exported,id);
    const points=coords?.map(([x,z])=>map.at(x,z));
    if (map && coords) {
      const width=Math.min(97,map.size);
      const left=map.center[0]-Math.floor(map.size/2), top=map.center[1]-Math.floor(map.size/2);
      const pixel=map.raster({left,top,span:map.size},width);
      for(let i=0;i<width*width;i++){
        const x=left+Math.floor((i%width)*map.size/width),z=top+Math.floor(Math.floor(i/width)*map.size/width);
        const a=map.at(x,z), b=pixel(i);
        if(a.kind!==b.kind||a.y!==b.y||a.block!==b.block) throw Error('Bad pixel '+x+','+z);
      }
    }
    const back=versions?Object.keys(MCMapCatalog.versions).map(v=>{
      const spec=model.template(id);
      spec.minecraft_version=v;
      return model.stringify(model.read(model.stringify(spec),id).settings);
    }):[];
    return {id:after.id,raw:model.stringify(after.settings),planOnly,totals,points,back,
            budget:MCMapSpace.budget(settings),
            pins:map?.points,doors:map?.doors};
  } catch(e) {return {error:String(e)}}
});
process.stdout.write(JSON.stringify(results));
"""


class Editor(unittest.TestCase):
    def test_operations_json_matches_every_design_and_version(self):
        if not NODE:
            self.skipTest("Node.js is needed for the local editor")
        program = r"""
for (const file of ['map-catalog','map-model','operation-plans']) require('./assets/'+file+'.js');
const {cards}=MCMapCatalog.operations;
const samples=[];
for (const name of Object.keys(cards)) {
  const spec=MCOperations.design(name);
  samples.push(spec);
  for (const version of Object.keys(MCMapCatalog.versions)) {
    const draft={...spec,minecraft_version:version};
    if (!MCOperations.valid(MCMapModel.parse(JSON.stringify(draft)))) throw Error(name+version);
    try {MCMapModel.read(JSON.stringify(draft));throw Error('accepted design as map');}
    catch(e) {if(e.message==='accepted design as map') throw e;}
  }
  for (const [field,[lo,,hi]] of Object.entries(cards[name].controls)){
    for(const value of [lo-1,hi+1,true,'1',null,1.5]){
      if(MCOperations.valid({...spec,parameters:{...spec.parameters,[field]:value}})) throw Error(name+field);
    }
  }
  for (const extra of [{admin:true},{review_only:false},{scenario:'constructor'},{revision:true},{parameters:[]}]){
    if(MCOperations.valid({...spec,...extra})) throw Error(name);
  }
}
process.stdout.write(JSON.stringify(samples));
"""
        out = subprocess.run([NODE, "-e", program], capture_output=True, encoding="utf-8", cwd=ROOT, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout), [opsdesign.design(k) for k in opsdesign.CARDS])

    @unittest.skipUnless(NODE, "Node.js is needed for the local editor")
    def test_vanilla_conversion_matches_cli_and_leaves_drafts_unchanged(self):
        program = r"""
for (const file of ['map-catalog','map-space','map-model','map-venues','operation-plans'])
  require('./assets/'+file+'.js');
const designs = JSON.parse(require('fs').readFileSync(0,'utf8'));
const result = designs.map(draft => {
  const before = JSON.stringify(draft);
  const raw = MCMapModel.stringify(MCOperations.vanilla(draft));
  if (JSON.stringify(draft)!==before) throw Error('mutated review');
  let blocked = false;
  try {MCOperations.vanilla({...draft,command:'test'});} catch(e) {blocked = true;}
  if (!blocked) throw Error('unknown option accepted');
  return JSON.parse(raw);
});
process.stdout.write(JSON.stringify(result));
"""
        drafts = []
        for name, card in opsdesign.CARDS.items():
            for index, version in enumerate(("1.19.4", "1.20.1", "26.4.1")):
                values = {key: bounds[index] for key, bounds in card["controls"].items()}
                drafts.append(dict(opsdesign.design(name), minecraft_version=version, parameters=values))
        out = subprocess.run([NODE, "-e", program], input=json.dumps(drafts), capture_output=True,
                             encoding="utf-8", cwd=ROOT, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        for draft, spec in zip(drafts, json.loads(out.stdout), strict=True):
            self.assertEqual(spec, scenarios.from_design(draft), draft["scenario"])

    def test_catalog_is_current(self):
        self.assertEqual((ROOT / "assets/map-catalog.js").read_text(encoding="utf-8"), javascript())
        for name, evidence in catalog.listing()["checks"].items():
            spec = catalog.template(name)
            if spec.get("deployment_format") and evidence["probe_xz"]:
                x,z = evidence["probe_xz"]
                layout = compile_layout(spec)
                self.assertTrue(layout.scope.mask(x//16,z//16)[16*(z%16)+x%16], name)
                if layout.course:
                    self.assertIn((x,65+spec.get("options",{}).get("height",0),z), layout.course.visits.values())

    def query(self, requests):
        if not NODE:
            self.skipTest("Node.js is needed for the local editor")
        out = subprocess.run([NODE, "-e", PROGRAM], input=json.dumps(requests), capture_output=True,
                             encoding="utf-8", cwd=ROOT, timeout=90)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_all_templates_versions_and_integer_round_trip(self):
        cases = []
        for name in catalog.PRESETS:
            spec = catalog.template(name)
            for seed in (-(2**63), 2**63 - 1):
                cases.append(dict(raw=json.dumps(dict(spec, seed=seed)), id=name, versions=seed < 0))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "web.json"
            for request, output in zip(cases, self.query(cases), strict=True):
                name = request["id"]
                self.assertNotIn("error", output, name)
                self.assertEqual(name, output["id"])
                self.assertEqual(json.loads(request["raw"]), json.loads(output["raw"]))
                if request["versions"]:
                    for release, raw in zip(catalog.RELEASES, output["back"], strict=True):
                        path.write_text(raw, encoding="utf-8")
                        self.assertEqual(generator.specification(path),
                                         dict(catalog.template(name), minecraft_version=release))

    def test_surfaces_markers_entrances_and_tiles(self):
        cases = []
        for name, meta in catalog.PRESETS.items():
            if not meta.get("revision") or name in ("wild_no_structures", "frontier"):
                continue
            for seed in (42, -9223372036854775808):
                spec = dict(catalog.template(name), seed=seed)
                if seed < 0:
                    if name == "harbor":
                        spec["build_areas"] = [dict(id="site", origin=[-192,-384], width=384,depth=768)]
                    if name == "forked_trail":
                        spec["options"].update(required_stops=3, side_trails=1)
                    if name == "hillside":
                        spec["options"].update(houses_per_level=5)
                layout = compile_layout(spec)
                coords = {(0,0),(-1,-1),(15,15)}
                for group in layout.tiles.values():
                    for stamp in group[::max(1,len(group)//4)]:
                        x,z,u,v = stamp.rect
                        coords.update(((x,z), (u-1,v-1), ((x+u)//2,(z+v)//2)))
                for group in layout.landmarks:
                    coords.update((x,z) for x,_,z in group.get("entrances", []))
                    coords.update((m["feet"][0],m["feet"][2]) for m in group.get("markers", []))
                cases.append(dict(raw=json.dumps(spec), id=name, coords=sorted(coords)))
        for request, out in zip(cases, self.query(cases), strict=True):
            name = request["id"]
            self.assertNotIn("error",out,name)
            spec = json.loads(request["raw"])
            layout = compile_layout(spec)
            self.assertEqual(out["totals"],space.scope(spec).summary())
            self.assertEqual(out["budget"]["free_required_mb"],capacity.estimate(spec)["free_required_mb"])
            self.assertEqual(out["doors"],[p for g in layout.landmarks for p in g.get("entrances", [])])
            if layout.course:
                self.assertEqual(out["pins"],layout.course.targets)
            if layout.game:
                expected = (layout.game["steps"] + layout.game["optional"]) or layout.game["destinations"]
                self.assertEqual([p["feet"] for p in out["pins"]], [list(pos) for pos in expected])
            chunks = {}
            for (x,z), point in zip(request["coords"],out["points"],strict=True):
                key = x//16,z//16
                if key not in chunks:
                    chunks[key] = layout.columns(*key)
                column = chunks[key][(z%16)*16+x%16]
                self.assertEqual((point["block"], point["y"]), (BLOCKS[column[-1]], len(column)-65), (name,x,z))
                self.assertEqual(point["kind"]=="protected", -16 <= x < 16 and -16 <= z < 16)

    def test_planning_exports_and_import_failures(self):
        trial = dict(catalog.template("wild_no_structures"),play_border={"center":[0,0],"side_blocks":10000})
        requests = [{"raw":json.dumps(dict(trial,minecraft_version=v))} for v in catalog.RELEASES]
        for profile, result in zip(catalog.RELEASES.values(),self.query(requests),strict=True):
            self.assertEqual(result["planOnly"], not profile.has_dimension_borders)
            self.assertEqual(result["totals"]["chunks"],0)
        farm = catalog.template("farmstead")
        large = dict(farm, play_border=dict(center=[0,0], side_blocks=400000))
        raw = json.dumps(farm)
        invalid = [raw.replace('"seed": 42', '"seed": 42, "seed": 41'),
                   raw.replace('"seed": 42', '"seed": 42.0'), "["*2000+"]"*2000, " "*65536,
                   '{"__proto__":{},"seed":12}', json.dumps(dict(farm,seed="42")),
                   json.dumps(dict(farm, minecraft_version="unknown")),
                   json.dumps(dict(farm,protected_chunks=[[0,0,8,8]])),
                   json.dumps(dict(farm, options={"beds_per_side":200})),
                   json.dumps(dict(farm, options={"path":".."})),
                   json.dumps(dict(catalog.template("three_centers"),links=[])),
                   json.dumps(dict(catalog.template("quest"),protected_chunks=[[2,-1,3,1]]))]
        first, *failures = self.query([dict(raw=json.dumps(large),coords=[[0,0]])]+
                                      [dict(raw=value) for value in invalid])
        self.assertTrue(first["planOnly"])
        self.assertEqual(first["budget"]["border_chunks"],25000**2)
        self.assertEqual(json.loads(first["raw"]),large)
        self.assertTrue(all("error" in r for r in failures),failures)
