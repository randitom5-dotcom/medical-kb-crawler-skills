"""
validate.py — 检查爬取结果完整性 (兼容 v1 老格式)

用法：
  python validate.py <关键词文件夹>

输出：
  - 总记录数、空记录数
  - 各字段缺失统计
  - 页码范围是否连续
"""
import json, os, glob, sys

def validate(folder):
    files = sorted(glob.glob(os.path.join(folder, "detail_P*.json")))
    if not files:
        print("No detail_P*.json files found")
        return
    
    total = 0
    empty = 0
    field_counts = {}
    pages = []
    
    for f in files:
        data = json.load(open(f, "r", encoding="utf-8"))
        pages.append(int(os.path.basename(f).replace("detail_P", "").replace(".json", "")))
        
        # v1 format: dict keyed by "PxRy_reg"; v2 format: list
        records = data.values() if isinstance(data, dict) else data
        
        for rec in records:
            total += 1
            filled = rec.get("_filled", rec.get("filled", 1))
            if filled == 0:
                empty += 1
            for k, v in rec.get("fields", {}).items():
                if v and v.strip():
                    field_counts[k] = field_counts.get(k, 0) + 1
    
    print(f"Folder: {folder}")
    print(f"Pages: {len(files)} (P{pages[0]:03d}-P{pages[-1]:03d})")
    print(f"Total records: {total}")
    print(f"Empty records: {empty} ({100*empty/total:.1f}%)" if total else "")
    print(f"Complete rate: {100*(total-empty)/total:.1f}%" if total else "")
    
    # Page continuity
    expected = list(range(pages[0], pages[-1]+1))
    missing = set(expected) - set(pages)
    if missing:
        print(f"MISSING PAGES: {sorted(missing)}")
    
    # Field coverage (top 5 missing)
    if field_counts:
        print(f"\nField coverage (records with non-empty values):")
        for k, v in sorted(field_counts.items(), key=lambda x: x[1])[:10]:
            pct = 100*v/total if total else 0
            if pct < 100:
                print(f"  {k}: {v}/{total} ({pct:.0f}%)")

if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    validate(folder)
