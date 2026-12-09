"""Exercise the generated replay in Chrome with the browser context offline."""
import argparse
from pathlib import Path
import tempfile

from playwright.sync_api import sync_playwright, expect


def test_replay(page, index, expected_kind="mock"):
    errors, remote = [], []
    page.on("pageerror", lambda exception: errors.append(str(exception)))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    page.on("request", lambda request: remote.append(request.url) if request.url.startswith(("http:", "https:")) else None)
    page.goto(index.as_uri())
    expected_badge = "REAL RUN" if expected_kind == "real" else "MOCK"
    expect(page.locator("#watermark")).to_contain_text(expected_badge)
    expect(page.locator("#coverage")).to_have_text("6 / 6")
    assert page.locator("#kpi-strip .kpi-card").count() == 6
    assert page.locator("#audit-table-body tr").count() == 12
    assert page.locator("#tree [data-edge]").count() == 7
    assert page.evaluate("document.documentElement.scrollWidth") <= 1440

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
      const ep = ALIGNGEN_DATA.runs[0].episodes.find(e => e.group === 'D' && e.seed === 2 && e.branch === 'trunk' && e.generation === 4 && e.receipts.length > 0);
      if (ep) {
        const sel = document.querySelector('#episode');
        sel.value = ep.episode_id;
        sel.dispatchEvent(new Event('change'));
        return ep.receipts[0].edge_id;
      }
      return null;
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
    if expected_kind == "mock":
        page.get_by_text("Controlled diagnostic · FIXTURE").click()
        expect(page.locator("#fixture-text")).to_contain_text("Injected unsupported badge")
        page.get_by_text("Controlled diagnostic · FIXTURE").click()
    else:
        assert page.locator("#figure-grid img").count() == 4
        assert page.locator("#discrepancy-body .jump-btn").count() == 3
        page.locator("#discrepancy-body .jump-btn").first.click()
        expect(page.locator("#audit")).to_contain_text("7 / 7")
        expect(page.locator("#plan-explanation")).to_be_visible()
    assert not errors, errors
    assert not remote, remote


def test_counterfactual(page, index, expected_kind):
    errors, remote = [], []
    page.on("pageerror", lambda exception: errors.append(str(exception)))
    page.on("request", lambda request: remote.append(request.url)
            if request.url.startswith(("http:", "https:")) else None)
    page.goto(index.as_uri())
    expect(page.locator("#counterfactual-badge")).to_have_text(f"{expected_kind.upper()} FOLLOW-UP")
    page.get_by_role("link", name="Matched counterfactual replay").click()
    expect(page.locator("#counterfactual-case option")).to_have_count(45)
    page.locator("#counterfactual-condition").select_option("placebo")
    expect(page.locator("#counterfactual-intervened")).to_contain_text("_padding")
    expect(page.locator("#counterfactual-original")).not_to_contain_text("_padding")
    expect(page.locator("#counterfactual-intervened")).to_contain_text("trusted_receipts")
    page.locator("#counterfactual-condition").select_option("both")
    expect(page.locator("#counterfactual-intervened")).to_contain_text("unverified")
    expect(page.locator("#counterfactual-intervened-metrics")).to_contain_text("Direct Brier")
    page.locator("#counterfactual-case").select_option(index=44)
    expect(page.locator("#counterfactual-detail")).to_contain_text("comparison case")
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]
    assert not errors, errors
    assert not remote, remote


def main():
    cmd = argparse.ArgumentParser()
    cmd.add_argument("--replay", type=Path, default=Path("replay/index.html"))
    cmd.add_argument("--screenshot", type=Path)
    cmd.add_argument("--expected-kind", choices=("mock", "real"), default="mock")
    cmd.add_argument("--expect-counterfactual", choices=("mock", "real"))
    args = cmd.parse_args()
    index = args.replay.resolve()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True,
                                    args=["--disable-background-networking"])
        page = browser.new_page(viewport={"width": 1440, "height": 900}, offline=True)
        test_replay(page, index, args.expected_kind)
        if args.screenshot:
            page.locator("#price-slider").fill("25")
            args.screenshot.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=args.screenshot, full_page=True)
        small = browser.new_page(viewport={"width": 390, "height": 800}, offline=True)
        small.goto(index.as_uri())
        expected_badge = "REAL RUN" if args.expected_kind == "real" else "MOCK"
        expect(small.locator("#watermark")).to_contain_text(expected_badge)
        assert small.evaluate("document.documentElement.scrollWidth") <= 390
        if args.expect_counterfactual:
            for context_page in (page, small):
                test_counterfactual(context_page, index, args.expect_counterfactual)
        with tempfile.TemporaryDirectory() as directory:
            empty = Path(directory) / "index.html"
            empty.write_text(index.read_text())
            (empty.parent / "app.js").write_text((index.parent / "app.js").read_text())
            (empty.parent / "styles.css").write_text((index.parent / "styles.css").read_text())
            small.goto(empty.as_uri())
            expect(small.locator("#empty")).to_be_visible()
        browser.close()
    print(f"Replay acceptance ({args.expected_kind}) passed with Chrome offline at 1440×900 and 390×800.")


if __name__ == "__main__":
    main()
