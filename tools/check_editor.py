"""Optional Chrome checks for the local editor. Requires Playwright and installed Chrome."""
import argparse
import json
import os
import platform
from pathlib import Path
import statistics
import tempfile

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]

BENCH = """
async count => {
  const panel=document.querySelector('#terrain-preview');
  const seed=document.querySelector('#map-seed');
  const wait=()=>new Promise((resolve,reject)=>{
    const done=()=>{
      if(panel.dataset.state==='ready') {observer.disconnect();resolve()}
      if(['invalid','error'].includes(panel.dataset.state)) {observer.disconnect();reject(Error(panel.dataset.state))}
    };
    const observer=new MutationObserver(done);
    observer.observe(panel,{attributes:true,attributeFilter:['data-state']});
    done();
  });
  const times=[[],[]];
  const measure=async (index,fn)=>{
    const start=performance.now();
    fn();
    await wait();
    times[index].push(performance.now()-start);
  };
  for (let i=0;i<count;i++){
    await measure(0,()=>{
      seed.value=String(43+i);
      seed.dispatchEvent(new Event('input',{bubbles:true}));
    });
    await measure(1,()=>panel.querySelector('[data-action=focus]').click());
    panel.querySelector('[data-action=fit]').click();
    await wait();
  }
  return times;
}
"""


def require(ok, detail):
    if not ok:
        raise AssertionError(detail)


def check_views(page):
    def ready():
        page.wait_for_selector("#terrain-preview[data-state=ready]")
        require(page.locator("#layout-error").is_hidden(), page.locator("#layout-error").text_content())

    def select(name):
        page.select_option("#map-preset", name)
        ready()

    def displayed():
        return json.loads(page.locator("#example-json code").text_content())

    for width in (320, 768, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        for lang in ("ko", "en"):
            if page.locator("html").get_attribute("lang") != lang:
                page.locator(".language").click()
            for name in ("city","three_centers","forked_trail","wild_no_structures",
                         "solo_sky","guardian_raid","adventure_region","frontier","town_alliance"):
                select(name)
                require(page.evaluate("document.documentElement.scrollWidth") <= width, (name,lang,width))
                if name == "city":
                    require(page.locator("#map-extensions").is_hidden(), "extensions on baseline")
                if name == "guardian_raid":
                    ext = page.locator("#map-extensions")
                    require(ext.get_attribute("data-state") == "blocked" and not ext.locator("code").count(),
                            "unsupported version leaked a command")
                    require(("조합 미지원" if lang == "ko" else "Unavailable") in ext.text_content(), lang)
            print("Viewport", width, lang, "OK", flush=True)
    with tempfile.TemporaryDirectory() as directory:
        for name in page.evaluate("Object.keys(MCMapCatalog.templates)"):
            select(name)
            page.fill("#map-seed", "-9223372036854775808")
            ready()
            expected = displayed()
            require(expected["seed"] == -(2**63), "rounded seed")
            with page.expect_download() as result:
                page.click(".download-map")
            path = Path(directory) / result.value.suggested_filename
            result.value.save_as(path)
            require(json.loads(path.read_text(encoding="utf-8")) == expected, "changed download")
            page.click(".reset-map")
            page.set_input_files("#map-import", path)
            expect(page.locator("#map-seed")).to_have_value("-9223372036854775808", timeout=15000)
            ready()
            require(displayed() == expected, name)
            command = page.locator(".deploy-command").text_content()
            require("--private-trial" not in command and "--approve CITY_SHA256 --accept-eula" in command,
                    "wrong command for "+name)
            page.click(".reset-map")
    print("Downloads and reimports OK",flush=True)
    page.set_input_files("#map-import", {"name":"x.json","mimeType":"application/json",
                                         "buffer":b'{"seed":1,"seed":2}'})
    page.wait_for_selector("#import-error")
    require(page.locator(".download-map").is_disabled(), "invalid import enabled")
    require(not page.locator(".deploy-command").text_content(), "stale command")
    page.click(".reset-map")
    select("farmstead")
    page.check("#lock-seed")
    require(page.locator("#map-seed").get_attribute("readonly") is not None, "seed lock")
    require(page.locator(".random-seed").is_disabled(), "random seed is still enabled")
    page.uncheck("#lock-seed")
    page.fill("#map-seed","9223372036854775808")
    require(page.locator(".config .copy").is_disabled(), "invalid seed enabled")
    require(not page.locator("#example-json code").text_content(), "stale JSON")
    page.fill("#map-seed","9223372036854775807")
    ready()
    page.click("[data-section=area] > button")
    ready()
    require(len(displayed()["build_areas"]) == 2, "new plot")
    page.locator("[data-section=border] summary").click()
    page.locator("[data-section=border] button").click()
    ready()
    require(displayed()["play_border"]["side_blocks"]==10000 and
            "--approve CITY_SHA256" in page.locator(".deploy-command").text_content(), "border review")
    page.check("input[value='1.20.1']")
    require(displayed()["review_only"] and page.locator(".map-commands").is_hidden(), "version hold")
    page.check("input[value='26.4.1']")
    page.fill("[data-field=side_blocks]","400000")
    ready()
    require(displayed().get("review_only") and page.locator(".map-commands").is_hidden(), "border hold")
    page.locator("#surface").press("+")
    ready()
    require("2×" in page.locator(".view-zoom").text_content(), "zoom")
    page.locator("#surface").press("ArrowLeft")
    ready()
    require("-" in page.locator(".probe-pos").text_content(), "negative coordinates")
    page.locator("#surface").press("Home")
    ready()
    select("three_centers")
    page.locator("[data-section=district] summary").click()
    page.locator("[data-section=district] > button").first.click()
    ready()
    require(len(displayed()["districts"]) == 4, "district")
    select("harbor")
    page.evaluate("""() => {const field=document.querySelector('[data-field=piers]');
      for(const n of [5,4,9,2,3,4,9,5]){field.value=n;field.dispatchEvent(new Event('input',{bubbles:true}));}}""")
    ready()
    require(displayed()["options"]["piers"] == 5 and page.locator(".trail-pins i").count()==5, "stale render")
    page.locator(".marker-list summary").click()
    page.locator(".marker-list button").first.click()
    ready()
    require(page.locator("[data-action=fit]").get_attribute("aria-pressed")=="false","site focus")
    print("Errors, keyboard, districts and cancellation OK",flush=True)


def check_operations(page):
    panel = page.locator("#scenarios")
    panel.scroll_into_view_if_needed()
    previous = page.locator("#example-json code").text_content()
    cards = page.evaluate("MCMapCatalog.operations.cards")
    require(len(cards) == 24, "expected 24 operations scenarios")
    for width in (320, 768, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        for lang in ("ko", "en"):
            if page.locator("html").get_attribute("lang") != lang:
                page.locator(".language").click()
            for group in ("contest", "network", "life", "build", "explore", "all"):
                page.locator(f"#ops-filters button[data-group={group}]").press("Enter")
                ids = page.locator("#ops-choice option").evaluate_all("opts=>opts.map(o=>o.value)")
                require(ids == [k for k,v in cards.items() if group in ("all",v["group"])], group)
                require(page.evaluate("document.documentElement.scrollWidth") <= width, (group, lang, width))
            print("Scenarios viewport", width, lang, "OK", flush=True)

    def spec():
        return json.loads(page.locator("#ops-json").text_content())

    with tempfile.TemporaryDirectory() as directory:
        for key, card in cards.items():
            page.select_option("#ops-choice",key)
            page.select_option("#ops-version","1.20.1")
            field = next(iter(card["controls"]))
            page.fill("#ops-param-"+field,str(card["controls"][field][2]))
            expected = spec()
            require(expected["review_only"] and expected["scenario"]==key and
                    expected["minecraft_version"] == "1.20.1" and
                    expected["parameters"][field] == card["controls"][field][2], key)
            require("ops-rehearse" in page.locator("#ops-command").text_content(), "unexpected command")
            require(page.locator("#ops-extensions-version").input_value()=="1.20.1", key)
            with page.expect_download() as result:
                page.click("#ops-save")
            path = Path(directory) / result.value.suggested_filename
            require(path.name == key+".review.json", path.name)
            result.value.save_as(path)
            require(json.loads(path.read_text(encoding="utf-8")) == expected, "changed design")
            page.click("#ops-reset")
            page.set_input_files("#ops-import", path)
            expect(page.locator("#ops-version")).to_have_value("1.20.1", timeout=15000)
            require(spec() == expected, "import mismatch")
    page.fill("#ops-param-"+field,"0")
    require(page.locator("#ops-save").is_disabled() and not page.locator("#ops-json").text_content(), "stale plan")
    require(page.locator("#ops-extensions").is_hidden() and not page.locator("#ops-extensions code").count(),
            "stale design installation")
    page.click("#ops-reset")
    page.set_input_files("#ops-import", {"name":"bad.json","mimeType":"application/json",
                                        "buffer":b'{"review_only":true,"review_only":false}'})
    page.wait_for_selector("#ops-error")
    require(page.locator("#ops-save").is_disabled() and not page.locator("#ops-command").text_content(), "bad import")
    page.click("#ops-reset")
    # Imported labels must never reach the release selector, commands or rendered markup.
    invalid = {**expected, "minecraft_version": "26.4.1<em id='imported-label'>extra</em>"}
    page.set_input_files("#ops-import", {"name": "custom.json", "mimeType": "application/json",
                                        "buffer": json.dumps(invalid).encode()})
    page.wait_for_selector("#ops-error")
    require(page.locator("#ops-open").is_disabled() and page.locator("#ops-save").is_disabled()
            and not page.locator("#ops-command").text_content() and not page.locator("#ops-extensions code").count()
            and not page.locator("#imported-label").count(), "untrusted version entered the editor")
    page.click("#ops-reset")
    require(page.locator("#example-json code").text_content() == previous, "map draft changed during review")
    for key in cards:
        page.select_option("#ops-choice",key)
        page.click("#ops-reset")
        page.select_option("#ops-version","1.20.1")
        ext = page.locator("#ops-extensions")
        require(ext.get_attribute("data-state")=="stable" and
                f"extension-install {key}.review.json ../{key}-server --dry-run" in ext.locator("code").text_content(),key)
        page.click("#ops-open")
        page.wait_for_selector("#terrain-preview[data-state=ready]")
        require(page.locator("#layout-error").is_hidden(),key)
        cfg = json.loads(page.locator("#example-json code").text_content())
        require(cfg["preset"] == key and cfg["minecraft_version"] == "1.20.1" and "review_only" not in cfg, key)
        require(page.locator("#scenario-note").is_visible() and page.locator(".map-commands").is_visible(),key)
        require(f"extension-install my-{key}.json ../{key}-server --dry-run"
                in page.locator("#map-extensions code").text_content(),key)
    page.select_option("#ops-choice","market_district")
    page.select_option("#ops-extensions-version","26.4.1")
    require(spec()["minecraft_version"]=="26.4.1" and
            "--allow-preview --dry-run" in page.locator("#ops-extensions code").text_content(), "beta switch")
    page.select_option("#ops-extensions-version","26.3")
    require(spec()["minecraft_version"]=="26.3" and
            "QuickShop-Hikari" in page.locator("#ops-extensions").text_content(), "market stack")
    page.select_option("#map-preset","guardian_raid")
    page.select_option("#map-extensions-version","26.3")
    page.wait_for_selector("#terrain-preview[data-state=ready]")
    require(json.loads(page.locator("#example-json code").text_content())["minecraft_version"]=="26.3"
            and page.locator("input[value='26.3']").is_checked() and
            "AdventureZ" in page.locator("#map-extensions").text_content(), "modded boss stack")
    page.check("input[value='26.4.1']")
    require(not page.locator("#map-extensions code").count(), "stale boss command")
    page.select_option("#map-preset","coop_isles")
    page.fill(".scenario-fields [data-field=spacing]","512")
    page.wait_for_selector("#terrain-preview[data-state=ready]")
    area = json.loads(page.locator("#example-json code").text_content())["build_areas"][0]
    require(area["width"]==1120 and area["origin"]==[32,-560], "site resize")
    page.fill(".scenario-fields [data-field=spacing]","2048")
    require(page.locator("#map-stage").get_attribute("data-stage")=="review" and
            page.locator(".map-commands").is_hidden(), "oversized site")
    require(not page.locator("#map-extensions code").count(), "oversized extension")
    page.fill(".scenario-fields [data-field=spacing]","384")
    page.fill("[data-section=area] [data-field=width]","32")
    require(page.locator("#map-stage").get_attribute("data-stage")=="invalid", "truncated site")
    require(page.locator("#map-extensions").is_hidden(), "stale map extension")
    page.click(".fit-site")
    page.wait_for_selector("#terrain-preview[data-state=ready]")
    require(page.locator("#map-stage").get_attribute("data-stage")=="managed", "refit site")
    print("24 Vanilla exports, auto-fit and edit limits OK", flush=True)
    print("24 independent designs, local reimports and errors OK", flush=True)
    print("24 external installations, version switches and blocked commands OK", flush=True)



def check_release_profiles(page):
    """The installation choice travels in a CLI flag only. Maps and designs stay inert."""
    scenarios = page.evaluate("MCMapCatalog.extensions.scenarios")
    changed = 0
    for key, row in scenarios.items():
        page.select_option("#ops-choice", key)
        page.click("#ops-reset")
        for version in ("26.4", "26.4.1"):
            page.select_option("#ops-version", version)
            original = version in row["stable"]
            if not original:
                if page.locator("#ops-extensions .ext-available").count():
                    require("Paper" not in page.locator("#ops-scope").text_content(), "unavailable Paper")
                    page.click("#ops-extensions .ext-action button")
                else:
                    page.select_option("#ops-extensions-profile", "fabric")
                require("Fabric" in page.locator("#ops-scope").text_content(), (key, version))
                features = page.locator("#ops-features").text_content()
                if row["platform"] == "velocity":
                    require("fallback" in features or "대체 경로" in features, key)
                else:
                    require("Pack verification" in features or "모드팩 검증" in features, key)
                changed += 1
            page.click("#ops-open")
            page.wait_for_selector("#terrain-preview[data-state=ready]")
            for editor, output in (("ops", "#ops-json"), ("map", "#example-json code")):
                box = page.locator(f"#{editor}-extensions")
                doc = json.loads(page.locator(output).text_content())
                require("profile" not in doc and doc["minecraft_version"] == version, (key, version, editor))
                line = box.locator("code").text_content()
                require(box.get_attribute("data-state") == "stable" and "Fabric " in
                        box.locator(".ext-stack").text_content(), (key, version, editor))
                require(("--profile fabric" in line) != original and "--allow-preview" not in line
                        and line.endswith(" --dry-run"), line)
                profile = row["fabric"][version]
                require(("client.mrpack" in box.text_content()) == profile["client_pack"], key)
                movement = key in {"parkour_chain", "drop_course", "closing_ring"}
                stack = box.locator(".ext-stack").text_content()
                require(("GrimAC" in stack) == ("LuckPerms" in stack) == movement, (key, stack))
                caution = box.locator(".ext-caution")
                require(caution.count() == int(movement), key)
                if movement:
                    require(not profile["client_pack"] and all(name in caution.text_content()
                            for name in ("Cloud", "PacketEvents")), key)
    require(changed == 43, changed)
    page.select_option("#ops-choice", "guardian_raid")
    page.select_option("#ops-version", "26.4.1")
    page.select_option("#ops-extensions-profile", "fabric")
    page.fill("#ops-param-waves", "8")
    page.click("#ops-open")
    page.wait_for_selector("#terrain-preview[data-state=ready]")
    for width in (320, 768, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        for lang in ("ko", "en"):
            if page.locator("html").get_attribute("lang") != lang:
                page.locator(".language").click()
            for editor in ("ops", "map"):
                box = page.locator(f"#{editor}-extensions")
                expect(box.locator("select[id$='-profile']")).to_have_value("fabric")
                require("Icy Foes" in box.text_content() and "--profile fabric" in box.locator("code").text_content(),
                        (width, lang, editor))
                require(box.evaluate("b=>b.scrollWidth<=b.clientWidth+1"), (width, lang, editor, "overflow"))
            require(page.evaluate("document.documentElement.scrollWidth") <= width, (width, lang, "page overflow"))
    page.select_option("#map-extensions-profile", "original")
    require(not page.locator("#map-extensions code").count(), "unsupported original inherited a command")
    page.select_option("#ops-extensions-version", "26.3")
    require(not page.locator("#ops-extensions-profile").count() and
            "AdventureZ" in page.locator("#ops-extensions .ext-stack").text_content() and
            "--profile" not in page.locator("#ops-extensions code").text_content(), "stale profile")
    page.select_option("#ops-extensions-version", "26.4")
    page.select_option("#ops-extensions-profile", "fabric")
    page.click("#ops-reset")
    require(page.locator("#ops-extensions-profile").input_value() == "original", "reset leaked a profile")
    page.set_viewport_size({"width": 320, "height": 900})
    for key in ("seasonal_ranch", "build_hub", "parkour_chain"):
        page.select_option("#ops-choice", key)
        page.select_option("#ops-version", "26.4")
        for lang in ("en", "ko"):
            if page.locator("html").get_attribute("lang") != lang:
                page.locator(".language").click()
            for profile in ("original", "fabric"):
                page.select_option("#ops-extensions-profile", profile)
                page.click("#ops-open")
                page.wait_for_selector("#terrain-preview[data-state=ready]")
                for editor in ("ops", "map"):
                    box = page.locator(f"#{editor}-extensions")
                    require(box.evaluate("b=>b.scrollWidth<=b.clientWidth+1"), (key, lang, profile, editor))
        page.click("#ops-reset")
    print("48 release setups in both editors, 43 explicit switches, KO/EN and profile reset OK", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples",type=int,default=0)
    parser.add_argument("--benchmark-only",action="store_true")
    args=parser.parse_args()
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="chrome",headless=True)
        page=browser.new_page(viewport={"width":1440,"height":900},offline=True)
        errors=[]
        page.on("pageerror", lambda error:errors.append(str(error)))
        page.on("request", lambda req: errors.append("Unexpected external request")
                if req.url.startswith(("http:", "https:")) else None)
        page.on("console", lambda msg: errors.append(msg.text) if "Content Security Policy" in msg.text else None)
        page.set_default_timeout(60000)
        page.goto((ROOT / "index.html").as_uri()+"?lang=ko#example")
        if not args.benchmark_only:
            check_views(page)
            check_operations(page)
            check_release_profiles(page)
        if args.samples>=2:
            page.set_viewport_size({"width":1440,"height":900})
            print(browser.version, platform.system(),platform.release(),platform.machine(),os.cpu_count(),
                  "logical CPUs", flush=True)
            for name in ("city","three_centers"):
                page.select_option("#map-preset",name)
                page.click(".reset-map")
                page.wait_for_selector("#terrain-preview[data-state=ready]")
                for label,values in zip(("overview","detail"),page.evaluate(BENCH,args.samples)):
                    print(name,label,len(values),"p50",round(statistics.median(values)),
                          "p95",round(sorted(values)[(len(values)*95+99)//100-1]),"ms",flush=True)
        require(not page.context.cookies(), "Unexpected cookie")
        require(not errors, errors)
        browser.close()


if __name__ == "__main__":
    main()
