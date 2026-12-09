"""Offline Chrome acceptance for the seven-scene presentation."""
import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

SCENES = ("problem", "hypothesis", "system", "experiment", "discovery", "followup", "findings")
TIMES = (20, 16, 29, 28, 28, 34, 20)


def open_offline(browser, url, width, height, motion="no-preference"):
    page = browser.new_page(viewport={"width": width, "height": height},
                            offline=True, reduced_motion=motion)
    errors, network = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    page.on("request", lambda req: network.append(req.url) if req.url.startswith(("http:", "https:")) else None)
    page.goto(url)
    expect(page.locator("#problem")).to_be_visible()
    return page, errors, network


def visual_scenes(page, captures, width, height):
    for index, name in enumerate(SCENES, 1):
        page.get_by_role("button", name=f"Scene {index}:", exact=False).click()
        expect(page.locator(f"#{name}")).to_be_visible()
        expect(page.locator("section[data-scene]:visible")).to_have_count(1)
        assert page.evaluate("document.documentElement.scrollWidth") <= width, name
        button_bounds = page.locator("#deck-controls").bounding_box()
        assert button_bounds["y"] + button_bounds["height"] <= height + 1, name
        if captures is not None:
            page.screenshot(path=captures / f"{width}-{index}-{name}.png", animations="disabled")


def manual_controls(page):
    page.keyboard.press("Home")
    page.keyboard.press("1")
    expect(page.locator("#problem")).to_be_visible()
    page.keyboard.press("ArrowRight")
    expect(page.locator("#hypothesis")).to_be_visible()
    page.keyboard.press("ArrowLeft")
    expect(page.locator("#problem")).to_be_visible()
    page.keyboard.press("3")
    page.get_by_role("button", name="Verification tool", exact=False).click()
    expect(page.locator("#system-fact")).to_contain_text("receipt rc-")
    page.keyboard.press("4")
    page.get_by_role("button", name="D · Evidence-aware").click()
    expect(page.locator("#group-description")).to_contain_text("provenance")
    page.get_by_role("button", name="G8 · Pressure", exact=False).click()
    expect(page.locator("#oracle-number")).to_have_text("0 checks / graph")
    page.get_by_role("button", name="G8 · Control", exact=False).click()
    expect(page.locator("#oracle-number")).to_have_text("4 checks / graph")

    page.keyboard.press("5")
    expect(page.locator("#case option")).to_have_count(3)
    for index in range(3):
        page.locator("#case").select_option(index=index)
        expect(page.locator("#edge-tabs button")).to_have_count(7)
        page.locator("#edge-tabs button").last.click()
        expect(page.locator("#ledger-result")).to_have_text("0 receipts · 7 unsupported Audit claims")
        expect(page.locator("#forensic-trace")).to_contain_text("No supporting receipt")
    page.keyboard.press("e")
    expect(page.get_by_role("dialog")).to_be_visible()
    page.get_by_text("Episode and checkpoint", exact=True).click()
    expect(page.locator("#evidence-content")).to_contain_text("fork")
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).not_to_be_visible()

    page.keyboard.press("6")
    memory = page.locator("#followup-chart")
    expect(memory.get_by_label("Original: 3 of 9 episodes")).to_be_visible()
    expect(memory.get_by_label("Placebo: 0 of 9 episodes")).to_be_visible()
    page.get_by_role("button", name="Placebo", exact=True).click()
    expect(page.locator("#pair-meta")).to_contain_text("inert padding")
    expect(page.locator("#pair-values")).to_contain_text("7 unsupported Audit claims")
    page.get_by_role("button", name="Fresh worlds", exact=True).click()
    expect(memory.get_by_label("Baseline: 2 of 36 episodes")).to_be_visible()
    expect(memory.get_by_label("Receipt-backed: 0 of 36 episodes")).to_be_visible()
    expect(page.locator("#conservation-rule")).to_contain_text("A receipt is required")
    page.keyboard.press("7")
    expect(page.locator("#closing-stats")).to_contain_text("2/108")
    page.keyboard.press("f")
    expect(page.locator("#fullscreen")).to_have_attribute("aria-pressed", "true")
    assert page.evaluate('Boolean(document.fullscreenElement) || document.documentElement.classList.contains("focus-view")')
    page.keyboard.press("f")
    expect(page.locator("#fullscreen")).to_have_attribute("aria-pressed", "false")
    assert page.evaluate('document.fullscreenElement === null && !document.documentElement.classList.contains("focus-view")')


def guided_playback(page):
    page.clock.install()
    page.keyboard.press("1")
    page.keyboard.press("Space")
    expect(page.locator("#play")).to_have_text("Pause guide")
    page.clock.fast_forward(6000)
    expect(page.locator("#opening-trace .is-current")).to_contain_text("Writer memory")
    page.keyboard.press("Space")
    expect(page.locator("#play")).to_have_text("Resume guide")
    paused = page.locator("#progress").get_attribute("value")
    page.clock.fast_forward(10000)
    assert page.locator("#progress").get_attribute("value") == paused
    page.keyboard.press("1")
    page.locator("#play").click()
    for seconds, name in zip(TIMES, SCENES[1:]):
        page.clock.fast_forward(seconds * 1000)
        expect(page.locator(f"#{name}")).to_be_visible()
    page.clock.fast_forward(20000)
    expect(page.locator("#time")).to_have_text("2:55 / 2:55")
    expect(page.locator("#play")).to_have_text("Replay guide")
    page.locator("#play").click()
    expect(page.locator("#problem")).to_be_visible()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--presentation", type=Path, default=Path("replay/presentation.html"))
    parser.add_argument("--captures", type=Path)
    args = parser.parse_args()
    url = args.presentation.resolve().as_uri()
    if args.captures:
        args.captures.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True,
                                            args=["--disable-background-networking"])
        for width, height in ((1440, 900), (1920, 1080)):
            page, errors, network = open_offline(browser, url, width, height)
            visual_scenes(page, args.captures, width, height)
            if width == 1440:
                manual_controls(page)
                guided_playback(page)
            assert not errors and not network, (errors, network)
            page.close()
        phone, errors, network = open_offline(browser, url, 390, 800, "reduce")
        phone.keyboard.press("6")
        assert phone.evaluate("document.documentElement.scrollWidth") <= 390
        assert phone.locator("#followup").evaluate("node => getComputedStyle(node).animationName") == "none"
        assert not errors and not network, (errors, network)
        phone.close()
        missing = browser.new_page(offline=True)
        missing.route("**/data/presentation.js", lambda route: route.abort())
        missing.goto(url)
        expect(missing.locator("#missing")).to_be_visible()
        expect(missing.locator("#deck-controls")).to_be_hidden()
        browser.close()
    print("Seven scenes, 2:55 guide, controls and real evidence passed in offline Chrome.")


if __name__ == "__main__":
    main()
