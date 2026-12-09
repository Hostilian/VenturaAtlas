"""Browser companion smoke test using only synthetic content and loopback."""
import tempfile,threading,os
from pathlib import Path
from playwright.sync_api import sync_playwright
import api,brain
with tempfile.TemporaryDirectory() as td:
 path=Path(td)/"test.sqlite3";c=brain.connect(path)
 a=brain.save(c,"Synthetic orchard","Fixture only, not personal data");b=brain.save(c,"Synthetic link","Fixture only")
 brain.link(c,a["id"],b["id"]);c.close()
 s=api.make_server(path,"synthetic-owner-token");threading.Thread(target=s.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   opts={"executable_path":os.environ["DESIGN_TEST_BROWSER"]} if os.environ.get("DESIGN_TEST_BROWSER") else {}
   with p.chromium.launch(headless=True,**opts) as browser:
    for width,height in [(1440,900),(390,844)]:
     page=browser.new_page(viewport={"width":width,"height":height})
     base=f"http://127.0.0.1:{s.server_port}"
     page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base+"/") else r.abort())
     page.goto(base+"/app");page.locator("#token").fill("synthetic-owner-token");page.get_by_role("button",name="Unlock").click()
     page.locator("#workspace").wait_for(state="visible");page.locator("#q").fill("orchard");page.get_by_role("button",name="Search",exact=True).click()
     page.get_by_role("button",name="Synthetic orchard").click();page.locator("#graph").get_by_role("button",name="Synthetic link").wait_for()
     page.get_by_role("button",name="New note").click();page.locator("#title").fill("Synthetic new "+str(width));page.locator("#body").fill("Fixture");page.get_by_role("button",name="Save locally").click()
     page.get_by_text("Saved locally.",exact=True).wait_for()
     assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
     page.get_by_role("button",name="Lock").click();page.locator("#login").wait_for();assert not page.locator("#record").inner_text()
     page.close();print(f"Companion PASS {width}x{height}: unlock, ranked search, related nodes, local note, lock, no overflow")
 finally:s.shutdown();s.server_close()
