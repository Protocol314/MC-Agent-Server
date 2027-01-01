"""Optional Chrome checks for the local editor. Requires Playwright and installed Chrome."""
import argparse
import json
import os
import platform
from pathlib import Path
import statistics
import tempfile

from playwright.sync_api import sync_playwright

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
            for name in ("city","three_centers","forked_trail","wild_no_structures"):
                select(name)
                require(page.evaluate("document.documentElement.scrollWidth") <= width, (name,lang,width))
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
            page.wait_for_function("document.querySelector('#map-seed').value==='-9223372036854775808'")
            ready()
            require(displayed() == expected, name)
            require(("--private-trial" in page.locator(".deploy-command").text_content())
                    == ("deployment_format" in expected), "wrong command")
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
            "--private-trial" in page.locator(".deploy-command").text_content(), "border trial")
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
        page.set_default_timeout(60000)
        page.goto((ROOT / "index.html").as_uri()+"?lang=ko#example")
        if not args.benchmark_only:
            check_views(page)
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
        require(not errors, errors)
        browser.close()


if __name__ == "__main__":
    main()
