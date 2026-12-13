"""Throwaway: which platform fonts does Chromium use for the gate render."""
import collections, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import tempfile
from playwright.sync_api import sync_playwright
from surfaces.inscribe_production import design_gate

with design_gate.Gate(tempfile.mkdtemp()) as gate, sync_playwright() as pw:
    browser = design_gate.launch_chromium(pw)
    for state, dev in (("group-terms-workbench", "mobile"), ("group-terms-chat", "laptop")):
        page = gate.render(browser, state, dev)
        cdp = page.context.new_cdp_session(page)
        cdp.send("DOM.enable"); cdp.send("CSS.enable")
        root = cdp.send("DOM.getDocument", {"depth": -1})["root"]["nodeId"]
        count = collections.Counter()
        for sel in ("body", "h1", "h2", "button", "input", "textarea", "pre", "p", "span", "li", "a", "code"):
            for nid in cdp.send("DOM.querySelectorAll", {"nodeId": root, "selector": sel})["nodeIds"]:
                for f in cdp.send("CSS.getPlatformFontsForNode", {"nodeId": nid})["fonts"]:
                    count[(sel, f["familyName"], f.get("postScriptName"), f["isCustomFont"])] += f["glyphCount"]
        print(state, dev)
        for k, v in sorted(count.items()):
            print("  ", k, v)
        print("  body font-family:", page.evaluate("getComputedStyle(document.body).fontFamily"))
        page.context.close()
    browser.close()
