"""
extract_batch.py — Phase 2: 批量提取 NMPA 器械详情数据

用法：
  python extract_batch.py <url_file.json>

策略：
  - 通过 openclaw browser open 逐批打开标签页（每批 5 个）
  - 等待 12s 页面加载后，调用 extract_tabs.py 提取所有标签
  - ckpt 机制：只记录成功 URL，断点续跑
  - 每 10 批自动保存进度

输出：
  - detail/PxxxRxx.json（临时文件，每记录一个）
  - _extract_ckpt.json（断点续跑状态）

依赖：
  - openclaw CLI（browser open）
  - extract_tabs.py（同目录）
  - playwright
"""
import shutil
import subprocess, json, time, os, sys, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# ====== 配置 ======
OC = os.getenv("OPENCLAW_CMD") or shutil.which("openclaw.cmd") or shutil.which("openclaw")
BATCH_SIZE = 5
WAIT_SEC = 12
# ==================

HERE = os.path.dirname(os.path.abspath(__file__))
EXTRACT = os.path.join(HERE, "extract_tabs.py")

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("Usage: python extract_batch.py <url_file.json>")
        sys.exit(1)
    
    url_file = sys.argv[1]
    if not OC:
        log("ERROR: openclaw command not found. Set OPENCLAW_CMD or add openclaw to PATH.")
        sys.exit(1)
    base_dir = os.path.dirname(os.path.abspath(url_file))
    ckpt_file = os.path.join(base_dir, "_extract_ckpt.json")
    
    log(f"URL file: {url_file}")
    
    ud = json.load(open(url_file, "r", encoding="utf-8"))
    
    done = set()
    if os.path.exists(ckpt_file):
        done = set(json.load(open(ckpt_file, "r", encoding="utf-8")).get("done_urls", []))
    
    pending = []
    for ps in sorted(ud, key=int):
        for it in ud[ps]:
            if it["url"] not in done:
                it["page"] = int(ps)
                pending.append(it)
    
    total = len(pending)
    log(f"Starting: {len(done)} done, {total} pending")
    
    if total == 0:
        log("All done, nothing to do!")
        return
    
    batch_count = 0
    i = 0
    
    while i < total:
        batch = pending[i:i+BATCH_SIZE]
        log(f"\n=== Batch {batch_count+1}: {len(batch)} tabs [{i+1}-{i+len(batch)}/{total}] ===")
        
        # Step 1: 打开标签页
        for item in batch:
            url = item["url"]
            try:
                result = subprocess.run(
                    f'"{OC}" browser open "{url}"',
                    shell=True, capture_output=True, encoding='utf-8', errors='replace', timeout=45
                )
                if "opened" not in (result.stdout or ""):
                    log(f"  FAIL open P{item['page']}R{item['row']}: {(result.stdout or '')[:60]}")
            except subprocess.TimeoutExpired:
                log(f"  TIMEOUT P{item['page']}R{item['row']}")
            time.sleep(1.5)
        
        time.sleep(WAIT_SEC)
        
        # Step 2: 调用 extract_tabs.py 提取
        result = subprocess.run(
            ["python", EXTRACT, url_file],
            capture_output=True, encoding='utf-8', errors='replace', timeout=120
        )
        for line in (result.stdout or "").splitlines():
            if any(kw in line for kw in ["OK", "EMPTY", "Extracted:", "LOW"]):
                log(f"  {line.strip()}")
        
        i += len(batch)
        batch_count += 1
        
        # 每 10 批报告进度
        if batch_count % 10 == 0:
            ckpt = json.load(open(ckpt_file, "r", encoding="utf-8"))
            log(f"  --- Progress: {len(ckpt.get('done_urls',[]))} / {total + len(done)} ---")
    
    ckpt = json.load(open(ckpt_file, "r", encoding="utf-8"))
    done_count = len(ckpt.get("done_urls", []))
    log(f"\nDONE! {done_count} records extracted")
    log(f"Output: {os.path.join(base_dir, 'detail/')}")

if __name__ == "__main__":
    main()
