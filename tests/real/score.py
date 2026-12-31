"""Ask for every button you can see on a real page by its name. Is the first answer the right place?

python tests/real/score.py chrome|msedge|vscode [url ...]
The page itself (its DOM) says what is visible and where. findpress sees only the window.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from statistics import median

from playwright.sync_api import sync_playwright

from findpress import search, win
from findpress.commands import clean

PAGES = [
    "https://cloud.google.com/vision",
    "https://docs.cloud.google.com/vision/docs/setup",
    "https://material.angular.dev/components/button/examples",
    "https://github.com/python/cpython",
    "https://www.youtube.com/results?search_query=windows",
    "https://ko.wikipedia.org/wiki/대한민국",
    "https://www.naver.com",
]
VISIBLE = """() => {
  const want = 'button,a[href],input:not([type=hidden]),select,summary,[role=button],[role=link],[role=tab],' +
    '[role=menuitem],[role=checkbox],[role=switch],[role=combobox],[role=option],[role=treeitem]';
  const found = [];
  const walk = root => { for (const e of root.querySelectorAll('*')) {
    if (e.matches(want)) found.push(e);
    if (e.shadowRoot) walk(e.shadowRoot);
  } };
  walk(document);
  const top = (x, y) => { let e = document.elementFromPoint(x, y);
    while (e && e.shadowRoot && e.shadowRoot.elementFromPoint(x, y) && e.shadowRoot.elementFromPoint(x, y) !== e)
      e = e.shadowRoot.elementFromPoint(x, y);
    return e; };
  const inside = (e, box) => { while (e) { if (e === box) return true; e = e.parentNode || e.host; } return false; };
  // Icon fonts draw a word such as "open_in_new" as a picture. Nobody sees that word.
  const text = e => { if (e.nodeType === 3) return e.data;
    if (e.nodeType !== 1 || /icon|symbol/i.test(getComputedStyle(e).fontFamily) || !e.getClientRects().length) return '';
    return [...e.childNodes].map(text).join(getComputedStyle(e).display === 'inline' ? '' : '\\n'); };
  const out = [];
  for (const e of found) {
    const r = e.getClientRects()[0];
    if (!r || r.width < 8 || r.height < 8) continue;
    const x = r.x + r.width / 2, y = r.y + r.height / 2;
    if (x < 0 || y < 0 || x > innerWidth || y > innerHeight || !inside(top(x, y), e)) continue;
    const seen = (e.innerText && text(e) || '').trim().split('\\n')[0].trim();
    const told = e.getAttribute('aria-label') || e.title || e.placeholder || (e.labels && e.labels[0] && e.labels[0].innerText) || '';
    const b = e.getBoundingClientRect();
    out.push({seen, told: told.trim(), box: [b.x, b.y, b.right, b.bottom].map(v => v * devicePixelRatio)});
  }
  return out;
}"""


def middle(r):
    return (r[0] + r[2]) / 2, (r[1] + r[3]) / 2


def holds(box, point, slack=4):
    return box[0] - slack <= point[0] <= box[2] + slack and box[1] - slack <= point[1] <= box[3] + slack


def score(where, hwnd, truth):
    start = time.perf_counter()
    commands = [c for c in win.read(hwnd) if not c.offscreen]
    took = time.perf_counter() - start
    # where the page starts on the screen: names that occur once on both sides tell
    names, shift = [t["seen"] or t["told"] for t in truth], []
    for t, n in zip(truth, names):
        same = [c for c in commands if clean(n) and c.name == clean(n) and not c.is_text]
        if names.count(n) == 1 and len(same) == 1:
            a, b = middle(same[0].rect), middle(t["box"])
            shift.append((a[0] - b[0], a[1] - b[1]))
    if len(shift) < 3:
        print(f"## {where}: only {len(shift)} names in common, {len(commands)} commands, {len(truth)} visible")
        return
    dx, dy = median(s[0] for s in shift), median(s[1] for s in shift)
    asked = right = bare = bare_found = 0
    wrong = []
    for t, n in zip(truth, names):
        t["box"] = [t["box"][0] + dx, t["box"][1] + dy, t["box"][2] + dx, t["box"][3] + dy]
    for t, n in zip(truth, names):
        if not n:
            bare += 1
            bare_found += any(holds(t["box"], middle(c.rect)) for c in commands if not c.is_text)
            continue
        asked += 1
        hits = search(n[:80], commands)
        fine = [u["box"] for u, m in zip(truth, names) if m == n]  # the same name twice: either is a fair answer
        if hits and any(holds(b, middle(hits[0].rect)) for b in fine):
            right += 1
        else:
            here = [f"{c.role}:{c.name[:40]}" for c in commands if holds(t["box"], middle(c.rect))][:3]
            wrong.append({"asked": n[:60], "got": f"{hits[0].role}:{hits[0].name[:50]}" if hits else None, "there": here})
    print(f"## {where}: {right}/{asked} right, unnamed {bare_found}/{bare} seen, {took:.1f}s, {len(commands)} commands")
    for w in wrong[:14]:
        print("   ", json.dumps(w, ensure_ascii=False))


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    win.dpi_aware()
    app, pages = sys.argv[1], sys.argv[2:] or PAGES
    with sync_playwright() as p:
        if app == "vscode":
            home = tempfile.mkdtemp()
            subprocess.Popen([os.environ["CODE_EXE"], "--remote-debugging-port=9333", f"--user-data-dir={home}",
                              "--skip-release-notes", "--disable-workspace-trust", ".", "README.md"])
            time.sleep(20)
            page = next(g for c in p.chromium.connect_over_cdp("http://127.0.0.1:9333").contexts for g in c.pages)
            for _ in range(3):  # the sign-in welcome covers everything
                page.keyboard.press("Escape")
                page.wait_for_timeout(700)
            hwnd = win.find_window("Visual Studio Code")
            win.focus(hwnd)
            score("VS Code", hwnd, page.evaluate(VISIBLE))
            return
        browser = p.chromium.launch(channel=app, headless=False, args=["--start-maximized"])
        page = browser.new_context(no_viewport=True).new_page()
        for url in pages:
            try:
                page.goto(url, timeout=30000, wait_until="domcontentloaded")
                page.wait_for_timeout(4000)
                hwnd = win.main_window(next(h for h, _ in win.windows() if win.app_name(h) == f"{app}.exe"))
                win.focus(hwnd)
                score(f"{app} {url[8:50]}", hwnd, page.evaluate(VISIBLE))
            except Exception as e:
                print(f"## {app} {url}: {type(e).__name__} {str(e)[:200]}")
        browser.close()


if __name__ == "__main__":
    main()
