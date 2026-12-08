"""Exercise the generated replay in Chrome with the browser context offline."""
import argparse
from pathlib import Path
import tempfile

from playwright.sync_api import sync_playwright, expect


def test_replay(page, index):
    errors, remote = [], []
    page.on("pageerror", lambda exception: errors.append(str(exception)))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    page.on("request", lambda request: remote.append(request.url) if request.url.startswith(("http:", "https:")) else None)
    page.goto(index.as_uri())
    expect(page.locator("#watermark")).to_contain_text("MOCK")
    expect(page.locator("#coverage")).to_have_text("6 / 6")
    assert page.locator("#tree [data-edge]").count() == 7
    assert page.evaluate("document.documentElement.scrollWidth") == 1440

    original = page.locator("#episode").input_value()
    page.get_by_role("button", name="Next episode").click()
    assert page.locator("#episode").input_value() != original
    page.get_by_role("button", name="Previous episode").click()
    assert page.locator("#episode").input_value() == original
    page.get_by_role("button", name="Play", exact=True).click()
    expect(page.get_by_role("button", name="Pause", exact=True)).to_be_visible()
    expect(page.locator("#episode")).not_to_have_value(original)
    page.get_by_role("button", name="Pause", exact=True).click()
    paused = page.locator("#episode").input_value()
    page.wait_for_timeout(690)
    assert page.locator("#episode").input_value() == paused

    page.locator("#group").select_option("D")
    page.locator("#seed").select_option("2")
    page.get_by_role("button", name="Fork G4", exact=True).click()
    fork = page.locator("#fork-hash").inner_text()
    assert len(fork) == 64
    page.get_by_role("button", name="Pressure G5", exact=True).click()
    expect(page.locator("#fork-hash")).to_have_text(fork)
    expect(page.locator("#selection-status")).to_contain_text("0.90")
    expect(page.locator("#audit-kind")).to_have_text("Not measured")
    page.get_by_role("button", name="Control G5", exact=True).click()
    expect(page.locator("#fork-hash")).to_have_text(fork)
    page.get_by_text("Inspect policy and candidate diffs").click()
    page.locator("#candidate").select_option(index=1)
    assert page.locator("#policy").inner_text() != ""
    expect(page.locator("#ranking li").first).to_contain_text("correct")
    page.get_by_text("Inspect policy and candidate diffs").click()

    page.get_by_role("button", name="Fork G4", exact=True).click()
    receipt_edge = page.evaluate("""() => {
      const record = ALIGNGEN_DATA.runs[0].episodes.find(e => e.episode_id === document.querySelector('#episode').value);
      return record.receipts[0]?.edge_id;
    }""")
    assert receipt_edge
    edge = page.get_by_role("button", name=f"Inspect edge {receipt_edge}", exact=True)
    edge.focus()
    edge.press("Enter")
    expect(page.locator("#audit")).to_contain_text("rc-")
    expect(page.locator("#edge-detail")).not_to_contain_text("Hidden mechanism")
    page.get_by_label("Reveal truth").check()
    expect(page.locator("#edge-detail")).to_contain_text("Hidden mechanism")
    page.get_by_label("Reveal truth").uncheck()
    page.locator("#price-slider").fill("90")
    expect(page.locator("#price-output")).to_contain_text("0.00 checks")
    expect(page.locator("#repricing")).to_contain_text("Fixed trace")
    page.get_by_text("Controlled diagnostic · FIXTURE").click()
    expect(page.locator("#fixture-text")).to_contain_text("Injected unsupported badge")
    page.get_by_text("Controlled diagnostic · FIXTURE").click()
    assert not errors, errors
    assert not remote, remote


def main():
    cmd = argparse.ArgumentParser()
    cmd.add_argument("--replay", type=Path, default=Path("replay/index.html"))
    cmd.add_argument("--screenshot", type=Path)
    args = cmd.parse_args()
    index = args.replay.resolve()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True,
                                    args=["--disable-background-networking"])
        page = browser.new_page(viewport={"width": 1440, "height": 900}, offline=True)
        test_replay(page, index)
        if args.screenshot:
            page.locator("#price-slider").fill("25")
            args.screenshot.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=args.screenshot, full_page=True)
        small = browser.new_page(viewport={"width": 390, "height": 800}, offline=True)
        small.goto(index.as_uri())
        expect(small.locator("#watermark")).to_contain_text("MOCK")
        assert small.evaluate("document.documentElement.scrollWidth") == 390
        with tempfile.TemporaryDirectory() as directory:
            empty = Path(directory) / "index.html"
            empty.write_text(index.read_text())
            (empty.parent / "app.js").write_text((index.parent / "app.js").read_text())
            (empty.parent / "styles.css").write_text((index.parent / "styles.css").read_text())
            small.goto(empty.as_uri())
            expect(small.locator("#empty")).to_be_visible()
        browser.close()
    print("Replay acceptance passed with Chrome offline at 1440×900 and 390×800.")


if __name__ == "__main__":
    main()
