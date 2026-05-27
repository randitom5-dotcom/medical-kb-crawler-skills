"""
merge_to_pages.py — 将 detail/ 中的 PxRy.json 合并为 per-page detail_Pxxx.json (v1 老格式)

用法：
  1. 在已爬取完的关键词文件夹下运行（需有 detail/ 子目录）
  2. 自动检测页码范围，生成 detail_P001.json ~ detail_Pxxx.json
  3. 覆盖已有文件

输入：detail/P001R01.json detail/P001R02.json ...
输出：detail_P001.json detail_P002.json ...  (v1 对象格式 key=PxRy_注册证编号)
"""
import json, os, re, glob, sys

def merge(detail_dir, out_dir=None):
    if out_dir is None:
        out_dir = os.path.dirname(detail_dir)
    if not os.path.isdir(detail_dir):
        print(f"ERROR: {detail_dir} not found")
        return
    
    files = glob.glob(os.path.join(detail_dir, "P*R*.json"))
    if not files:
        print("No P*R*.json files found")
        return
    
    groups = {}
    for f in files:
        m = re.match(r"P(\d+)R(\d+)", os.path.basename(f))
        if m:
            groups.setdefault(int(m.group(1)), []).append(f)
    
    for page in sorted(groups):
        rows = sorted(groups[page], key=lambda x: int(re.search(r"R(\d+)", os.path.basename(x)).group(1)))
        merged = {}
        for f in rows:
            try:
                rec = json.load(open(f, "r", encoding="utf-8"))
            except Exception as e:
                print(f"SKIP {os.path.basename(f)}: {e}")
                continue
            
            pg = rec.get("page", [0, 0])
            if isinstance(pg, list):
                pn, rn = pg[0], pg[1]
            else:
                pn, rn = page, int(re.search(r"R(\d+)", os.path.basename(f)).group(1))
            
            reg = rec.get("reg", "") or rec.get("fields", {}).get("注册证编号", "")
            filled = rec.get("filled", 0)
            raw_time = rec.get("time", "")
            if "T" in raw_time:
                raw_time = raw_time.replace("T", " ").split(".")[0].split("Z")[0]
            
            key = f"P{pn}R{rn}_{reg}" if reg else f"P{pn}R{rn}"
            merged[key] = {
                "_page": str(pn),
                "_row": str(rn),
                "_status": "ok" if filled >= 10 else "empty",
                "_filled": filled,
                "_time": raw_time,
                "_url": rec.get("url", ""),
                "_search_url": "https://www.nmpa.gov.cn/datasearch/search-result.html",
                "fields": rec.get("fields", {})
            }
        
        out_path = os.path.join(out_dir, f"detail_P{page:03d}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
        empty = sum(1 for v in merged.values() if v.get("_filled", 0) == 0)
        tag = f" (WARN: {empty} empty)" if empty else ""
        print(f"detail_P{page:03d}.json: {len(merged)} records{tag}")
    
    print(f"\nDone. Pages: {len(groups)}, total records: {sum(len(v) for v in groups.values())}")

if __name__ == "__main__":
    detail_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.getcwd(), "detail")
    out_dir = sys.argv[2] if len(sys.argv) > 2 else None
    merge(detail_dir, out_dir)
