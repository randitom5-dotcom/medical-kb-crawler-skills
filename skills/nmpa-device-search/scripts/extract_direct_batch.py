"""
extract_direct_batch.py — Batch direct CDP extraction with kept connection
Faster version of extract_direct.py - keeps CDP alive between records.
Usage: python extract_direct_batch.py <url_file.json> --positions P1R1 P2R3 ...
"""
import json, time, os, sys, io, re

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
CDP = os.getenv("NMPA_CDP_URL", "http://127.0.0.1:18800")

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

url_file = sys.argv[1] if len(sys.argv) > 1 else None
if not url_file:
    log("Usage: python extract_direct_batch.py <url_file.json> --positions P1R1 P2R3 ...")
    sys.exit(1)

positions = []
if "--positions" in sys.argv:
    idx = sys.argv.index("--positions")
    for arg in sys.argv[idx+1:]:
        m = re.match(r"P(\d+)R(\d+)", arg)
        if m:
            positions.append((int(m.group(1)), int(m.group(2))))

OUT_DIR = os.path.join(os.path.dirname(url_file), "temp_detail")
os.makedirs(OUT_DIR, exist_ok=True)

ud = json.load(open(url_file, "r", encoding="utf-8"))
url_map = {}
for ps, items in ud.items():
    for it in items:
        url_map[(int(ps), it["row"])] = it["url"]

targets = [(p, r, url_map.get((p, r))) for p, r in positions if (p, r) in url_map]

from playwright.sync_api import sync_playwright

log(f"Direct batch extraction: {len(targets)} records (fast mode)")

pw = sync_playwright().start()
b = pw.chromium.connect_over_cdp(CDP)
ctx = b.contexts[0]

ok_count = 0
empty_count = 0
err_count = 0

for i, (page, row, url) in enumerate(targets):
    log(f"[{i+1}/{len(targets)}] P{page}R{row}")
    
    try:
        pg = ctx.new_page()
        pg.goto(url, timeout=30000, wait_until="domcontentloaded")
        time.sleep(10)
        
        data_str = pg.evaluate("""([page, row]) => {
            var d = {};
            var rows = document.querySelectorAll('table tr');
            for (var i = 0; i < rows.length; i++) {
                var cells = rows[i].querySelectorAll('td');
                if (cells.length >= 2) {
                    var k = cells[0].textContent.trim();
                    var v = cells[1].textContent.trim();
                    if (k) d[k] = v;
                }
            }
            return JSON.stringify({
                page: [page, row],
                reg: d['注册证编号'] || '',
                url: window.location.href,
                fields: d,
                filled: Object.values(d).filter(function(v) { return v && v.length > 0; }).length,
                time: new Date().toISOString()
            });
        }""", [page, row])
        
        data = json.loads(data_str)
        filled = data.get("filled", 0)
        reg = data.get("reg", "?")
        
        fpath = os.path.join(OUT_DIR, f"P{page:03d}R{row:02d}.json")
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        status = "OK" if filled >= 10 else ("EMPTY" if filled == 0 else f"LOW({filled})")
        log(f"  {reg[:25]}: {filled}f {status}")
        
        if filled >= 10: ok_count += 1
        elif filled == 0: empty_count += 1
        
    except Exception as e:
        log(f"  ERR: {e}")
        err_count += 1
    
    try:
        pg.close()
    except:
        pass

b.close()
pw.stop()

log(f"\nDONE! OK={ok_count} EMPTY={empty_count} ERR={err_count}")
log(f"Files in {OUT_DIR}")
