"""Optional visual review using Playwright and a local Edge browser."""
from threading import Thread
from server import Handler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, sync_playwright() as driver:
    Thread(target=server.serve_forever, daemon=True).start()
    browser = driver.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    page.wait_for_selector(".bot", timeout=6000)
    page.locator('[name="traffic"]').hover()
    assert "entrance" in page.inner_text("#hint")
    assert not page.is_visible("#more")
    page.click("#advanced")
    assert page.is_visible('[name="prior_g"]')
    page.click("#advanced")
    page.select_option("#speed", label="2×")

    def change(name, value):
        with page.expect_response("**/frames?*"):
            page.locator(f'[name="{name}"]').evaluate(
                "(el,v)=>{el.value=v; for(const type of ['input','change']) el.dispatchEvent(new Event(type))}", value)
        page.wait_for_function("document.querySelector('#state').textContent.includes('Local replay')")

    def snap(name):
        page.screenshot(path=str(Path(__file__).parent / (name + ".png")), full_page=True)

    page.click("#play")
    page.wait_for_function("Number(document.querySelector('#tick').textContent)>=3")
    page.click("#play")
    page.click("#next")
    page.click("#prev")
    page.click("#home")
    page.check("#stop")
    page.click("#play")
    page.wait_for_function("document.querySelector('#play').textContent.includes('Play')")
    page.mouse.move(0, 0)
    page.wait_for_timeout(500)
    snap("overview")
    page.click("#home")
    page.locator(".lane").nth(2).click(position={"x":100,"y":10})
    assert "Aisle 3" in page.inner_text("#story")
    page.click("#detail button")
    assert "Aisle 3" in page.inner_text("#story") and page.is_visible(".risk")
    page.locator(".lane").nth(2).click(position={"x":100,"y":10})
    change("first", "Custom")
    assert "Custom Go" in page.inner_text("#hint")
    change("mix", "100")
    change("go", "77")
    change("traffic", "100")
    page.wait_for_selector(".risk")
    assert page.inner_text(".risk") == "59.29%"
    page.locator("#time").evaluate("el=>{el.value=85; el.dispatchEvent(new Event('input'))}")
    assert page.inner_text("#tick") == "85"
    total = page.locator("#stats b").all_text_contents()
    assert page.inner_text("#obs") == f"Observed {int(total[2])/int(total[1]):.2%}"
    assert page.inner_text("#pred") == "Predicted 59.29%"
    page.set_viewport_size({"width":1280,"height":720})
    snap("custom")
    change("first","FCFSRobot")
    assert "earlier" in page.inner_text("#hint")
    assert page.inner_text(".risk") == "0.00%"
    page.click("#next")
    bot = page.locator('.bot[data-id="0"]')
    positions = []
    for delay in (40, 120, 140):
        page.wait_for_timeout(delay)
        positions.append(bot.bounding_box()["x"])
    assert positions[0] < positions[1] < positions[2], positions
    print("Robot movement", positions)
    page.uncheck("#stop")
    page.click("#home")
    page.click("#play")
    samples = []
    for _ in range(6):
        page.wait_for_timeout(140)
        samples.append(bot.bounding_box()["x"])
    assert all(x < y for x, y in zip(samples, samples[1:])), samples
    page.click("#play")
    change("traffic","0")
    assert page.locator(".bot.parked").count() == 20
    page.click("#reset")
    page.wait_for_selector(".bot:not(.parked)")
    page.set_viewport_size({"width":1440,"height":960})
    bot.click()
    assert "BeliefLearner" in page.inner_text("#detail")
    page.locator("#time").evaluate("el=>{el.value=80; el.dispatchEvent(new Event('input'))}")
    assert page.locator(".tracked").get_attribute("data-id") == "0"
    assert page.locator(".history span").count() > 1
    snap("tracking")
    page.locator("#time").evaluate("el=>{el.value=49; el.dispatchEvent(new Event('input'))}")
    page.click("#next")
    page.click("#next")
    page.wait_for_timeout(460)
    page.click("#next")
    heights = []
    for delay in (40, 120, 140):
        page.wait_for_timeout(delay)
        heights.append(bot.bounding_box()["y"])
    print("Transfer", heights)
    assert heights[0] < heights[1] < heights[2] or heights[0] > heights[1] > heights[2]
    page.locator(".history button").last.click()
    assert page.locator(".history button").count() == 1
    page.click("#untrack")
    page.click("#advanced")
    assert page.input_value('[name="slow"]') == "0"
    change("traffic","100")
    change("slow","100")
    assert page.inner_text("#matrix .hit") == "(0, 0)"
    assert page.locator("#matrix td").count() == 9
    assert page.inner_text(".risk") == "0.00%"
    change("slow","40")
    page.locator("#time").evaluate("el=>{el.value=50; el.dispatchEvent(new Event('input'))}")
    page.evaluate("""() => {
        const e=frames[50].events[0]
        if(!e) throw Error('Missing demo event')
        const [a,b]=e.pair
        if(document.querySelector('.hit').textContent!== '('+signed(a.payoff)+', '+signed(b.payoff)+')') throw Error('payoff')
        for(const r of e.pair){
            const tile=document.querySelector('[data-robot="'+r.id+'"]')
            if(+tile.querySelector('b').textContent!==frames[50].totals[r.id] ||
                +tile.querySelector('span').textContent!==r.payoff)throw Error('score')
        }
    }""")
    page.mouse.move(0,0)
    snap("payoffs")
    for width in (1366, 1024, 390):
        page.set_viewport_size({"width":width,"height":768})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    assert not errors, errors
    print("Browser checks passed")
    browser.close()
    server.shutdown()
