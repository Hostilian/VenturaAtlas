"""Offline homepage browser checks; no external requests or private data."""
import functools, http.server, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
def main():
    handler=functools.partial(Quiet,directory=str(ROOT))
    server=http.server.ThreadingHTTPServer(("127.0.0.1",0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{server.server_port}/"
    try:
        with sync_playwright() as p:
            with p.chromium.launch(channel="msedge",headless=True) as browser:
                for width,height in [(1440,900),(390,844)]:
                    page=browser.new_page(viewport={"width":width,"height":height},reduced_motion="reduce")
                    page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(url) else route.abort())
                    page.goto(url,wait_until="domcontentloaded")
                    page.locator("#heroTitle").wait_for()
                    page.locator(".hero-actions .button").first.wait_for()
                    assert page.locator("#heroTitle").is_visible()
                    assert page.locator(".hero-actions .button").first.bounding_box()["height"]>=44
                    assert page.locator(".hero").evaluate("(e)=>getComputedStyle(e,'::before').content")=="none"
                    assert page.locator(".hero-gradient-title").evaluate("(e)=>getComputedStyle(e).backgroundImage")=="none"
                    assert page.locator("html").evaluate("(e)=>getComputedStyle(e).scrollBehavior")=="auto"
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),f"horizontal overflow at {width}"
                    page.locator("#themeBtn").click()
                    assert page.locator("html").get_attribute("data-theme")=="dark"
                    assert page.locator("#heroTitle").is_visible()
                    if width==390:
                        page.locator("#navToggle").click()
                        assert page.locator("#navToggle").get_attribute("aria-expanded")=="true"
                    page.close()
                    print(f"PASS {width}x{height}: layout, targets, reduced motion, theme"+(", nav" if width==390 else ""))
    finally: server.shutdown();server.server_close()
if __name__=="__main__":main()
