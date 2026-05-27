"""
extract_direct.py — 逐条直接 CDP 提取（绕过 URL 重定向匹配问题）

用法：
  python extract_direct.py <url_file.json> [--positions P1R1 P2R3 ...]
  
特点：
  - 不依赖 URL 精确匹配（NMPA 会重定向 search-info.html）
  - 每次重建 CDP 连接，避免标签积压
  - 提取后自动关闭标签
  - 适合修复 extract_batch.py 跑完后残留的空记录

依赖：
  - playwright
"""
import shutil
import subprocess, json, time, os, sys, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

OC = os.getenv("OPENCLAW_CMD") or shutil.which("openclaw.cmd") or shutil.which("openclaw")
CDP = os.getenv("NMPA_CDP_URL", "http://127.0.0.1:18800")

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

# Parse args
url_file = sys.argv[1] if len(sys.argv) > 1 else None
if not url_file:
    log("Usage: python extract_direct.py <url_file.json> [--positions P1R1 P2R3 ...]")
    sys.exit(1)
if not OC:
    log("ERROR: openclaw command not found. Set OPENCLAW_CMD or add openclaw to PATH.")
    sys.exit(1)

positions = []
if "--positions" in sys.argv:
    idx = sys.argv.index("--positions")
    for arg in sys.argv[idx+1:]:
        import re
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

# Build target list
if positions:
    targets = [(p, r, url_map.get((p, r))) for p, r in positions if (p, r) in url_map]
else:
    targets = [(int(ps), it["row"], it["url"]) for ps, items in sorted(ud.items(), key=lambda x: int(x[0])) for it in items]

from playwright.sync_api import sync_playwright

log(f"Direct extraction: {len(targets)} records")

for i, (page, row, url) in enumerate(targets):
    log(f"[{i+1}/{len(targets)}] P{page}R{row}")
    
    try:
        result = subprocess.run(
            f'"{OC}" browser open "{url}"',
            shell=True, capture_output=True, encoding='utf-8', errors='replace', timeout=45
        )
    except subprocess.TimeoutExpired:
        log(f"  TIMEOUT")
        continue
    
    if "opened" not in (result.stdout or ""):
        log(f"  FAIL")
        continue
    
    time.sleep(12)
    
    pw = sync_playwright().start()
    b = pw.chromium.connect_over_cdp(CDP)
    
    pages = [pg for pg in b.contexts[0].pages if "search-info.html" in pg.url]
    if not pages:
        log(f"  No detail tab")
        b.close(); pw.stop()
        continue
    
    detail = pages[-1]
    
    try:
        data_str = detail.evaluate("""([page, row]) => {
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
        
    except Exception as e:
        log(f"  ERR: {e}")
    
    try:
        detail.close()
    except:
        pass
    
    b.close()
    pw.stop()

log(f"\nDONE! Files in {OUT_DIR}")
