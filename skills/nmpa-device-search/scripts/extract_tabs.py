"""
Phase 2: Extract detail fields from all open NMPA detail tabs (search-info.html)
Usage: python extract_tabs.py [url_file]

Assumes:
- Detail tabs already opened via openclaw browser open (by the agent)
- Tabs have finished loading (wait 10s+ before running this)

Output: detail/P{page:03d}R{row:02d}.json files
"""
import json, time, os, sys, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

CDP = os.getenv("NMPA_CDP_URL", "http://127.0.0.1:18800")
url_file = sys.argv[1] if len(sys.argv) > 1 else None
if not url_file:
    print("Usage: python extract_tabs.py <url_file.json>")
    sys.exit(1)

# Place checkpoint and output alongside the URL file
BASE_DIR = os.path.dirname(os.path.abspath(url_file))
CKPT_FILE = os.path.join(BASE_DIR, "_extract_ckpt.json")
OUT_DIR = os.path.join(BASE_DIR, "detail")
os.makedirs(OUT_DIR, exist_ok=True)

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

# Load URL map
log(f"Loading URL map from {url_file}...")
with open(url_file, "r", encoding="utf-8") as f:
    url_data = json.load(f)

url_map = {}  # url -> {page, row, reg}
for page_str, items in url_data.items():
    for item in items:
        url_map[item["url"]] = {"page": int(page_str), "row": item["row"], "reg": item["reg"]}

log(f"URL map: {len(url_map)} entries")

# Load checkpoint
done_urls = set()
if os.path.exists(CKPT_FILE):
    with open(CKPT_FILE, "r", encoding="utf-8") as f:
        done_urls = set(json.load(f).get("done_urls", []))
    log(f"Checkpoint: {len(done_urls)} already done")

# Connect CDP
from playwright.sync_api import sync_playwright
pw = sync_playwright().start()
for attempt in range(3):
    try:
        b = pw.chromium.connect_over_cdp(CDP)
        break
    except Exception as e:
        log(f"  CDP attempt {attempt+1}/3: {e}")
        if attempt == 2:
            log("FATAL: CDP connection failed")
            pw.stop()
            sys.exit(1)
        time.sleep(10)

ctx = b.contexts[0]
log(f"CDP OK, {len(ctx.pages)} tabs open")

# Find detail tabs
detail_tabs = [pg for pg in ctx.pages if "search-info.html" in pg.url]
log(f"Found {len(detail_tabs)} detail tabs")

extracted = 0
empties = 0
errors = 0

for dpg in detail_tabs:
    try:
        url = dpg.evaluate("() => window.location.href")
        
        # Match URL
        rec = url_map.get(url)
        if not rec:
            # Try partial match
            for u, r in url_map.items():
                if u in url or url in u:
                    rec = r
                    break
        
        if not rec:
            log(f"  SKIP: unmatched tab {url[:80]}...")
            continue
        
        if url in done_urls or rec["reg"] in done_urls:
            continue
        
        # Extract fields
        result_str = dpg.evaluate("""(page, row) => {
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
                page: page, row: row,
                reg: d['注册证编号'] || '',
                url: window.location.href,
                fields: d,
                filled: Object.values(d).filter(function(v) { return v && v.length > 0; }).length,
                time: new Date().toISOString()
            });
        }""", [rec["page"], rec["row"]])
        
        data = json.loads(result_str)
        reg = data.get("reg", "?")
        filled = data.get("filled", 0)
        
        # Save
        fname = f"P{rec['page']:03d}R{rec['row']:02d}.json"
        fpath = os.path.join(OUT_DIR, fname)
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        status = "OK" if filled >= 10 else ("EMPTY" if filled == 0 else f"LOW({filled})")
        log(f"  P{rec['page']}R{rec['row']} {reg[:25]}: {filled}f {status}")
        
        done_urls.add(url)
        extracted += 1
        if filled == 0:
            empties += 1
    
    except Exception as e:
        log(f"  ERR: {e}")
        errors += 1

# Close tabs
for dpg in detail_tabs:
    try:
        dpg.close()
    except:
        pass

log(f"  Closed {len(detail_tabs)} tabs")

# Update checkpoint
with open(CKPT_FILE, "w", encoding="utf-8") as f:
    json.dump({"done_urls": sorted(done_urls)}, f, ensure_ascii=False)

log(f"\nExtracted: {extracted} | Empty: {empties} | Errors: {errors}")
log(f"Total progress: {len(done_urls)} records")
log(f"Output: {OUT_DIR}")

pw.stop()
