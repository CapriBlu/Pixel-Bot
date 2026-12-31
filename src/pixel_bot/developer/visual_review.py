"""Opt-in Playwright review for trusted local HTML fixtures, no real site sessions."""
from dataclasses import dataclass, field
from pathlib import Path
import json
import mimetypes
import re
import time

from .models import TestResult
from .visual_contrast import inspect_contrast

ORIGIN = "https://pixel-preview.invalid"
VIEWPORTS = {"desktop": (1366, 768), "tablet": (768, 1024), "mobile": (390, 844)}
PROPERTIES = ("backgroundColor", "color", "paddingTop", "paddingRight",
              "paddingBottom", "paddingLeft", "borderTopLeftRadius", "fontSize")

@dataclass(frozen=True)
class VisualSpec:
    files: tuple[str, ...]
    name: str
    expected: dict
    other_buttons: tuple[str, ...] = ()
    click_to: str | None = None
    required_texts: tuple[str, ...] = ()

    def __post_init__(self):
        if not self.name or set(self.expected) - set(PROPERTIES) or not self.expected:
            raise ValueError("invalid visual specification")
        if "index.html" not in self.files or len(self.files)>30:
            raise ValueError("missing entry or too many files")
        if self.click_to is not None and (self.click_to not in self.files or not self.click_to.endswith(".html")):
            raise ValueError("invalid navigation destination")

def assets(root: Path, spec: VisualSpec):
    root = root.resolve()
    result = {}
    total = 0
    for name in spec.files:
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*",name) or any(
                p.startswith(".") for p in name.split("/")):
            raise ValueError("invalid preview file")
        path = root / name
        if path.resolve().relative_to(root).as_posix()!=name or path.suffix not in (".html",".css",".js",".png",".jpg",".webp"):
            raise ValueError("unsupported preview file")
        if not path.is_file() or path.stat().st_size>1_000_000:
            raise ValueError("invalid preview size")
        body=path.read_bytes()
        total+=len(body)
        if total>4_000_000:
            raise ValueError("preview budget exceeded")
        result[ORIGIN+"/"+name]=(body,mimetypes.guess_type(name)[0] or "application/octet-stream")
    return result

def inspect(root: Path, spec: VisualSpec, output: Path):
    # Lazy import: existing Pixel installation does not require Playwright.
    from playwright.sync_api import sync_playwright
    data=assets(root,spec)
    output.mkdir(parents=True,exist_ok=True)
    records=[]
    started=time.perf_counter()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True,timeout=20000)
        try:
            for label,(width,height) in VIEWPORTS.items():
                context=browser.new_context(viewport={"width":width,"height":height},
                    device_scale_factor=1,has_touch=label!="desktop",is_mobile=label=="mobile",
                    service_workers="block",accept_downloads=False)
                context.set_default_timeout(3000)
                blocked=[]
                errors=[]
                def route_request(route):
                    request=route.request
                    item=data.get(request.url)
                    if request.method=="GET" and item:
                        route.fulfill(status=200,body=item[0],content_type=item[1])
                    else:
                        blocked.append("blocked_request")
                        route.abort()
                context.route("**/*",route_request)
                context.route_web_socket("**/*",lambda ws:ws.close())
                page=context.new_page()
                page.on("pageerror",lambda e: errors.append("pageerror"))
                page.on("console",lambda msg:errors.append("console_error") if msg.type=="error" else None)
                failures=[]
                row={"viewport":label,"width":width,"height":height,"buttons":[],"styles":{}}
                try:
                    page.goto(ORIGIN+"/index.html",wait_until="load",timeout=6000)
                    page.locator("body").wait_for(state="visible")
                    row["buttons"]=page.get_by_role("button").all_text_contents()
                    for name in (spec.name,*spec.other_buttons):
                        loc=page.get_by_role("button",name=name,exact=True)
                        if loc.count()!=1:
                            failures.append("missing_or_ambiguous:"+name)
                            continue
                        if not loc.is_visible() or not loc.is_enabled() or not loc.evaluate(
                            "e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})"
                        ):
                            failures.append("not_interactive:"+name)
                            continue
                        loc.scroll_into_view_if_needed()
                        box=loc.bounding_box()
                        row.setdefault("boxes",{})[name]=box
                        if not box or box["x"]<0 or box["y"]<0 or box["x"]+box["width"]>width+1 or box["y"]+box["height"]>height+1:
                            failures.append("outside_viewport:"+name)
                        unobstructed=loc.evaluate("""e=>{const r=e.getBoundingClientRect();const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return hit===e||e.contains(hit)}""")
                        if not unobstructed:
                            failures.append("covered:"+name)
                        if name==spec.name:
                            row["styles"]=loc.evaluate("(e,props)=>Object.fromEntries(props.map(p=>[p,getComputedStyle(e)[p]]))",list(PROPERTIES))
                            for prop,value in spec.expected.items():
                                if row["styles"][prop]!=value:
                                    failures.append("style:"+prop)
                    for index, text in enumerate(spec.required_texts):
                        loc = page.get_by_text(text, exact=True)
                        if loc.count()!=1 or not loc.is_visible() or not loc.evaluate(
                            "e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})"
                        ):
                            failures.append("required_text_hidden_or_missing:"+str(index))
                    row["layout_width"] = page.evaluate("window.innerWidth")
                    if abs(row["layout_width"] - width) > 1:
                        failures.append("viewport_mismatch")
                    row["contrast"], contrast_failures = inspect_contrast(page)
                    failures.extend(contrast_failures)
                    if page.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"):
                        failures.append("horizontal_overflow")
                    page.screenshot(path=str(output/(label+".png")),timeout=6000,animations="disabled")
                    if spec.click_to and not failures and not errors and not blocked:
                        page.get_by_role("button",name=spec.name,exact=True).click(timeout=3000)
                        page.wait_for_url(ORIGIN+"/"+spec.click_to,timeout=3000)
                        row["navigation"]=True
                except Exception as exc:
                    failures.append("browser_check:"+type(exc).__name__)
                finally:
                    row["failures"]=failures+errors+blocked
                    row["passed"]=not row["failures"]
                    records.append(row)
                    context.close()
        finally:
            browser.close()
    report={"passed":all(x["passed"] for x in records),"seconds":round(time.perf_counter()-started,3),"viewports":records}
    (output/"visual.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report

@dataclass
class VisualTestRunner:
    """DeveloperAgent-compatible extension; static failure short circuits visual tests."""
    static: object
    root: Path
    spec: VisualSpec
    output: Path
    last_report: dict | None = field(default=None,init=False)

    def run(self, command):
        self.last_report=None
        initial=self.static.run(command)
        if not initial.passed:
            return initial
        try:
            self.last_report=inspect(self.root,self.spec,self.output)
        except Exception as exc:
            self.last_report={"passed":False,"error":type(exc).__name__}
            return TestResult(initial.command,1,initial.stdout,initial.stderr+"\nVisual review unavailable: "+type(exc).__name__)
        if self.last_report["passed"]:
            return initial
        return TestResult(initial.command,1,initial.stdout,initial.stderr+"\nVisual review failed")
