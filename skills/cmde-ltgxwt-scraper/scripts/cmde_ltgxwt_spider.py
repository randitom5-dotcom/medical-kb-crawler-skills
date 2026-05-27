"""
cmde_ltgxwt_spider.py  CMDE 共性问题页面抓取
Target: https://www.cmde.org.cn/splt/ltgxwt/index.html
Total:  29 pages / 576 items

Usage:
  python -u cmde_ltgxwt_spider.py                         # full crawl
  python -u cmde_ltgxwt_spider.py --since 2024            # date range
  python -u cmde_ltgxwt_spider.py --page-from 1 --page-to 5
  python -u cmde_ltgxwt_spider.py --collect-only          # step 1 only
  python -u cmde_ltgxwt_spider.py --extract-only          # step 2 only
  python -u cmde_ltgxwt_spider.py --merge-only            # step 3 only
"""

import argparse, csv, json, os, random, re, sys, time
from datetime import datetime
from urllib.parse import urljoin

try:
    from DrissionPage import ChromiumPage
    from bs4 import BeautifulSoup
    import openpyxl
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    raise ImportError(f"Missing: {e}\npip install DrissionPage beautifulsoup4 openpyxl")

# ── Config ────────────────────────────────────────────────────────────────────
CFG = {
    "base_url":      "https://www.cmde.org.cn",
    "start_url":     "https://www.cmde.org.cn/splt/ltgxwt/index.html",
    "url_prefix":    "https://www.cmde.org.cn/splt/ltgxwt",
    "total_pages":   29,      # confirmed from source: index_28.html = last page
    "total_items":   576,     # for reference
    "data_dir":      "cmde_ltgxwt",
    "urls_file":     "cmde_ltgxwt/urls.json",
    "log_file":      "cmde_ltgxwt/log.csv",
    "out_dir":       "cmde_ltgxwt/xlsx",
    "merged":        "cmde_ltgxwt/all_ltgxwt.xlsx",
    "page_wait":     (2.5, 4.5),
    "item_wait":     (1.5, 3.0),
    "inter_wait":    (0.5, 1.2),
    "retry_wait":    (4.0, 7.0),
    "max_retries":   3,
    "restart_every": 30,
    "skip_existing": True,
}

# ── Helpers ───────────────────────────────────────────────────────────────────
def safe_name(s, max_len=150):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", (s or "unnamed").strip())
    s = re.sub(r"\s+", "_", s)
    return (s[:max_len] if len(s) > max_len else s) or "unnamed"

def norm_date(s, end=False):
    import calendar
    if not s: return s
    parts = s.split("-")
    if len(parts) == 1:
        return f"{parts[0]}-12-31" if end else f"{parts[0]}-01-01"
    if len(parts) == 2:
        if end:
            last = calendar.monthrange(int(parts[0]), int(parts[1]))[1]
            return f"{parts[0]}-{parts[1]}-{last:02d}"
        return f"{parts[0]}-{parts[1]}-01"
    return s

def page_url(n):
    """
    Page 1 -> index.html
    Page 2 -> index_1.html
    Page N -> index_{N-1}.html
    """
    if n == 1:
        return CFG["start_url"]
    return f"{CFG['url_prefix']}/index_{n-1}.html"

def done_xlsx_names():
    d = CFG["out_dir"]
    if not os.path.isdir(d): return set()
    return {os.path.splitext(f)[0] for f in os.listdir(d) if f.endswith(".xlsx")}

def load_urls():
    if not os.path.exists(CFG["urls_file"]): return []
    with open(CFG["urls_file"], encoding="utf-8") as f:
        return json.load(f)

def save_urls(items):
    with open(CFG["urls_file"], "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(items)} URLs -> {CFG['urls_file']}")

# ── Parse list page HTML ──────────────────────────────────────────────────────
def parse_list_html(html: str, base_url: str) -> list:
    """
    Extract items from list page.
    Structure confirmed from source:
      .child-list .list ul li
        a[href]  -> detail URL
        span     -> (date)
    """
    soup = BeautifulSoup(html, "html.parser")
    items = []
    seen  = set()

    # confirmed selector from source HTML
    for li in soup.select(".child-list .list ul li"):
        a = li.find("a", href=True)
        if not a: continue
        href = a["href"].strip()
        if not href or href == "#" or href.startswith("javascript"): continue

        # build full URL
        if href.startswith("http"):
            full_url = href
        elif href.startswith("../../"):
            full_url = CFG["base_url"] + "/" + href[6:]
        elif href.startswith("/"):
            full_url = CFG["base_url"] + href
        else:
            full_url = urljoin(base_url, href)

        if full_url in seen: continue
        seen.add(full_url)

        title = a.get_text(strip=True)

        # date from <span>(2026-05-13)</span>
        span = li.find("span")
        pub_date = ""
        if span:
            m = re.search(r"(\d{4}-\d{2}-\d{2})", span.get_text())
            if m: pub_date = m.group(1)

        if title:
            items.append({"title": title, "url": full_url, "publish_date": pub_date})

    return items

# ── Parse detail page HTML ────────────────────────────────────────────────────
def extract_detail(html: str, url: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")

    # title
    title = ""
    for tag in ("h1", "h2", "h3"):
        t = soup.find(tag)
        if t:
            title = t.get_text(strip=True)
            break
    if not title:
        t = soup.find("title")
        if t: title = t.get_text(strip=True)

    # publish date - try meta first, then div.date, then regex
    pub_date = ""
    meta = soup.find("meta", attrs={"name": "PubDate"})
    if meta:
        pub_date = (meta.get("content") or "")[:10]
    if not pub_date:
        date_div = soup.find(class_=re.compile(r"^date$", re.I))
        if date_div:
            m = re.search(r"(\d{4}-\d{2}-\d{2})", date_div.get_text())
            if m: pub_date = m.group(1)
    if not pub_date:
        m = re.search(r"(\d{4}-\d{2}-\d{2})", html[:2000])
        if m: pub_date = m.group(1)

    # find all tables - pick the one with most rows
    tables_data = []
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if len(rows) < 1: continue

        header    = []
        data_rows = []

        for row in rows:
            cells = row.find_all(["td", "th"])
            # join multiple spans inside a cell (e.g. "I型胶原" split across spans)
            texts = [c.get_text(separator="", strip=True) for c in cells]
            if not any(texts): continue

            is_header = (
                all(c.name == "th" for c in cells) or
                (not header and any(c.find(["strong", "b"]) for c in cells))
            )
            if is_header and not header:
                header = texts
            else:
                if header and len(texts) < len(header):
                    texts += [""] * (len(header) - len(texts))
                data_rows.append(texts)

        if data_rows or header:
            tables_data.append({
                "header":    header,
                "rows":      data_rows,
                "row_count": len(data_rows),
            })

    # body text fallback
    text_area = soup.find(class_=re.compile(r"text|content|article", re.I))
    body_text  = text_area.get_text("\n", strip=True)[:3000] if text_area else ""

    return {
        "url":       url,
        "title":     title,
        "pub_date":  pub_date,
        "tables":    tables_data,
        "body_text": body_text,
    }

# ── Excel writer ──────────────────────────────────────────────────────────────
HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(name="SimSun", size=11, bold=True, color="FFFFFF")
TITLE_FONT  = Font(name="SimSun", size=13, bold=True)
DATE_FONT   = Font(name="SimSun", size=10, color="595959")
DATA_FONT   = Font(name="SimSun", size=10)
CENTER      = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT        = Alignment(horizontal="left",   vertical="center", wrap_text=True)
THIN        = Side(style="thin", color="BFBFBF")
BORDER      = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
ROW_COLORS  = ["FFFFFF", "EFF3FF"]

def write_sheet(ws, info: dict, table: dict):
    header    = table["header"]
    data_rows = table["rows"]
    col_count = max(len(header), max((len(r) for r in data_rows), default=1), 1)

    # row 1: title
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=col_count)
    c = ws.cell(1, 1, info["title"])
    c.font = TITLE_FONT; c.alignment = CENTER
    ws.row_dimensions[1].height = 30

    # row 2: date + url
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=col_count)
    c = ws.cell(2, 1, f"Date: {info['pub_date']}    URL: {info['url']}")
    c.font = DATE_FONT; c.alignment = LEFT
    ws.row_dimensions[2].height = 16

    data_start = 3
    # row 3: header
    if header:
        for ci, h in enumerate(header, 1):
            c = ws.cell(3, ci, h)
            c.font = HEADER_FONT; c.fill = HEADER_FILL
            c.alignment = CENTER; c.border = BORDER
        ws.row_dimensions[3].height = 20
        data_start = 4

    # data rows
    for ri, row in enumerate(data_rows, data_start):
        fill = PatternFill("solid", fgColor=ROW_COLORS[(ri - data_start) % 2])
        ws.row_dimensions[ri].height = 16
        for ci, val in enumerate(row, 1):
            c = ws.cell(ri, ci, val)
            c.font = DATA_FONT; c.fill = fill; c.border = BORDER
            c.alignment = CENTER if ci == 1 else LEFT

    # auto column width
    col_widths = [max(len(str(h)) * 2 + 2, 8) for h in (header or [""] * col_count)]
    for row in data_rows:
        for ci, val in enumerate(row):
            if ci < len(col_widths):
                col_widths[ci] = max(col_widths[ci], min(len(str(val)) * 1.8 + 2, 50))
    for ci, w in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(ci)].width = w

    ws.freeze_panes = f"A{data_start}"


def save_xlsx(info: dict) -> str:
    os.makedirs(CFG["out_dir"], exist_ok=True)
    date_tag = f" ({info['pub_date']})" if info.get("pub_date") else ""
    filename = safe_name(f"{info['title']}{date_tag}") + ".xlsx"
    filepath = os.path.join(CFG["out_dir"], filename)

    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    tables = info.get("tables", [])
    if not tables:
        # no table: write body text
        ws = wb.create_sheet("Content")
        ws.merge_cells("A1:D1")
        c = ws.cell(1, 1, info["title"])
        c.font = TITLE_FONT; c.alignment = CENTER
        ws.cell(3, 1, info.get("body_text", "No content found"))
        ws.column_dimensions["A"].width = 80
    else:
        for idx, table in enumerate(tables, 1):
            name = f"Table{idx}" if len(tables) > 1 else "Data"
            ws   = wb.create_sheet(name)
            write_sheet(ws, info, table)

    wb.save(filepath)
    return filepath

# ── Phase 1: collect URLs ─────────────────────────────────────────────────────
def collect_urls(page_from=1, page_to=None, since=None, until=None):
    os.makedirs(CFG["data_dir"], exist_ok=True)
    total  = CFG["total_pages"]
    eff_to = min(page_to, total) if page_to else total
    print(f"\n[Phase 1] Collecting URLs: page {page_from}~{eff_to} (total {total} pages)")
    if since or until:
        print(f"  Date filter: {since or 'earliest'} ~ {until or 'latest'}")

    existing = {it["url"] for it in load_urls()}
    page = ChromiumPage()
    new_items = []

    for page_no in range(page_from, eff_to + 1):
        url      = page_url(page_no)
        wait_sec = random.uniform(*CFG["page_wait"])
        print(f"  [P{page_no}/{eff_to}] {url}", end="  ", flush=True)

        try:
            page.get(url)
            page.wait.doc_loaded(timeout=20)
            time.sleep(wait_sec)
            html  = page.html
            items = parse_list_html(html, url)
        except Exception as e:
            print(f"ERR: {e}")
            time.sleep(random.uniform(*CFG["inter_wait"]))
            continue

        if not items:
            print("empty")
            time.sleep(random.uniform(*CFG["inter_wait"]))
            continue

        # filter by date and deduplicate
        page_dates = [it["publish_date"] for it in items if it.get("publish_date")]
        in_range   = [
            it for it in items
            if (not since or it.get("publish_date", "") >= since)
            and (not until or it.get("publish_date", "") <= until)
            and it["url"] not in existing
        ]
        new_items.extend(in_range)
        existing.update(it["url"] for it in in_range)
        print(f"{len(in_range)} new / {len(items)} total  ({wait_sec:.1f}s)")

        # auto-stop: oldest date on page is before --since
        if since and page_dates and min(page_dates) < since:
            print(f"  [auto-stop] oldest={min(page_dates)} < since={since}")
            break

        time.sleep(random.uniform(*CFG["inter_wait"]))

    try: page.quit()
    except: pass

    # merge with existing, deduplicate
    all_items = load_urls() + new_items
    seen, deduped = set(), []
    for it in all_items:
        if it["url"] not in seen:
            seen.add(it["url"])
            deduped.append(it)

    save_urls(deduped)
    print(f"\nPhase 1 done. Total URLs: {len(deduped)}  New: {len(new_items)}")
    return deduped

# ── Phase 2: extract detail pages → Excel ────────────────────────────────────
def extract_all(since=None, until=None):
    all_items = load_urls()
    if not all_items:
        print("No URLs. Run --collect-only first.")
        return

    # date filter
    if since or until:
        all_items = [
            it for it in all_items
            if (not since or it.get("publish_date", "") >= since)
            and (not until or it.get("publish_date", "") <= until)
        ]
        print(f"Date filter: {len(all_items)} items")

    # skip already done (resume)
    done_names = done_xlsx_names()
    remaining  = [
        it for it in all_items
        if safe_name(f"{it['title']} ({it['publish_date']})" if it.get("publish_date")
                     else it["title"]) not in done_names
    ]
    total = len(all_items)
    print(f"\n[Phase 2] Total: {total}  Done: {total-len(remaining)}  Remaining: {len(remaining)}")
    if not remaining:
        print("All done!")
        return

    os.makedirs(CFG["out_dir"], exist_ok=True)
    log_exists = os.path.isfile(CFG["log_file"])
    log_f  = open(CFG["log_file"], "a", newline="", encoding="utf-8")
    writer = csv.writer(log_f)
    if not log_exists:
        writer.writerow(["time", "url", "title", "pub_date", "tables", "rows", "status"])

    page    = ChromiumPage()
    empty_q = []
    ok_cnt  = 0

    for idx, item in enumerate(remaining, 1):
        print(f"\n  [{idx}/{len(remaining)}] {item.get('title','?')[:50]}", flush=True)

        # periodic browser restart
        if idx > 1 and idx % CFG["restart_every"] == 0:
            print("  [browser restart]")
            try: page.quit()
            except: pass
            time.sleep(3)
            page = ChromiumPage()

        # load page with retries
        html = ""
        for attempt in range(1, CFG["max_retries"] + 1):
            try:
                page.get(item["url"])
                page.wait.doc_loaded(timeout=30)
                time.sleep(random.uniform(*CFG["item_wait"]))
                html = page.html
                break
            except Exception as e:
                print(f"  load failed ({attempt}/{CFG['max_retries']}): {e}")
                time.sleep(4 * attempt)

        if not html or len(html) < 300:
            print("  EMPTY -> queued for retry")
            empty_q.append(item)
            # real-time write empty log
            writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                             item["url"], item.get("title",""), item.get("publish_date",""),
                             0, 0, "empty"])
            log_f.flush()
            time.sleep(random.uniform(*CFG["inter_wait"]))
            continue

        info = extract_detail(html, item["url"])
        # fill from index if page parse missed
        if not info["pub_date"] and item.get("publish_date"):
            info["pub_date"] = item["publish_date"]
        if not info["title"] and item.get("title"):
            info["title"] = item["title"]

        tables     = info.get("tables", [])
        total_rows = sum(t["row_count"] for t in tables)

        if not tables:
            print(f"  No tables -> saving body text")

        filepath = save_xlsx(info)
        print(f"  -> {len(tables)} table(s), {total_rows} rows  [{os.path.basename(filepath)}]")

        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                         item["url"], info["title"], info["pub_date"],
                         len(tables), total_rows, "ok"])
        log_f.flush()
        ok_cnt += 1
        time.sleep(random.uniform(*CFG["inter_wait"]))

    log_f.close()
    try: page.quit()
    except: pass
    print(f"\nPhase 2 done: {ok_cnt} ok, {len(empty_q)} empty")

    # 3-round escalating retry for empty items
    if empty_q:
        retry_empty(empty_q)

# ── 3-round retry ─────────────────────────────────────────────────────────────
def retry_empty(empty_q):
    MAX_ROUNDS  = 3
    MULTIPLIER  = 2.0
    ROUND_BREAK = [30, 60, 120]
    pending     = empty_q

    log_f  = open(CFG["log_file"], "a", newline="", encoding="utf-8")
    writer = csv.writer(log_f)

    for round_no in range(1, MAX_ROUNDS + 1):
        if not pending: break
        lo, hi = CFG["retry_wait"]
        r_lo = lo * (MULTIPLIER ** (round_no - 1))
        r_hi = hi * (MULTIPLIER ** (round_no - 1))
        print(f"\n  [RETRY Round {round_no}/{MAX_ROUNDS}] "
              f"{len(pending)} items  wait={r_lo:.1f}~{r_hi:.1f}s")

        page        = ChromiumPage()
        still_empty = []

        for idx, item in enumerate(pending, 1):
            print(f"  R{round_no} [{idx}/{len(pending)}] {item.get('title','?')[:45]}", end="  ")
            wait_sec = random.uniform(r_lo, r_hi)
            html = ""
            try:
                page.get(item["url"])
                page.wait.doc_loaded(timeout=30)
                time.sleep(wait_sec)
                html = page.html
            except Exception as e:
                print(f"ERR: {e}")

            if not html or len(html) < 300:
                print(f"still empty ({wait_sec:.1f}s)")
                still_empty.append(item)
                writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                 item["url"], item.get("title",""), item.get("publish_date",""),
                                 0, 0, f"retry_{round_no}_empty"])
            else:
                info = extract_detail(html, item["url"])
                if not info["pub_date"] and item.get("publish_date"):
                    info["pub_date"] = item["publish_date"]
                if not info["title"] and item.get("title"):
                    info["title"] = item["title"]
                fp     = save_xlsx(info)
                tables = info.get("tables", [])
                rows   = sum(t["row_count"] for t in tables)
                print(f"OK {len(tables)} tables ({wait_sec:.1f}s)")
                writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                 item["url"], info["title"], info["pub_date"],
                                 len(tables), rows, f"retry_{round_no}_ok"])
            log_f.flush()
            time.sleep(random.uniform(*CFG["inter_wait"]))

        try: page.quit()
        except: pass

        recovered = len(pending) - len(still_empty)
        print(f"  Round {round_no}: recovered {recovered}, still empty {len(still_empty)}")
        if not still_empty:
            print("  All recovered!")
            break
        pending = still_empty
        if round_no < MAX_ROUNDS:
            print(f"  Waiting {ROUND_BREAK[round_no-1]}s...")
            time.sleep(ROUND_BREAK[round_no - 1])

    log_f.close()
    if pending:
        ef = os.path.join(CFG["data_dir"], "empty_final.json")
        with open(ef, "w", encoding="utf-8") as f:
            json.dump(pending, f, ensure_ascii=False, indent=2)
        print(f"Final empty: {len(pending)} -> {ef}")

# ── Phase 3: merge all Excel ──────────────────────────────────────────────────
def merge_all():
    try:
        import pandas as pd
    except ImportError:
        print("pandas not installed, skipping merge. pip install pandas")
        return

    files = [f for f in os.listdir(CFG["out_dir"]) if f.endswith(".xlsx")]
    print(f"\n[Phase 3] Merging {len(files)} files...")
    if not files:
        print("No files to merge")
        return

    dfs = []
    for fn in sorted(files):
        path = os.path.join(CFG["out_dir"], fn)
        try:
            wb = openpyxl.load_workbook(path, data_only=True)
            for sheet in wb.sheetnames:
                ws   = wb[sheet]
                rows = list(ws.iter_rows(values_only=True))
                if len(rows) < 4: continue
                # row 0=title, row 1=date/url, row 2=header, row 3+=data
                header = [str(c or "") for c in rows[2]]
                data   = [[str(c or "") for c in r] for r in rows[3:] if any(r)]
                if not data: continue
                df = pd.DataFrame(data, columns=header if any(header) else None)
                m  = re.search(r"\((\d{4}-\d{2}-\d{2})\)", fn)
                df["_date"]   = m.group(1) if m else ""
                df["_source"] = fn
                dfs.append(df)
        except Exception as e:
            print(f"  Skip {fn}: {e}")

    if not dfs:
        print("No data extracted from Excel files")
        return

    merged = pd.concat(dfs, ignore_index=True)
    merged.sort_values("_date", ascending=False, inplace=True)
    merged.fillna("", inplace=True)
    merged.to_excel(CFG["merged"], index=False)
    print(f"Merged: {len(merged)} rows -> {CFG['merged']}")

# ── Entry point ───────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(description="CMDE Common Issues scraper")
    ap.add_argument("--collect-only", action="store_true")
    ap.add_argument("--extract-only", action="store_true")
    ap.add_argument("--merge-only",   action="store_true")
    ap.add_argument("--since",        help="Start date (YYYY / YYYY-MM / YYYY-MM-DD)")
    ap.add_argument("--until",        help="End date   (YYYY / YYYY-MM / YYYY-MM-DD)")
    ap.add_argument("--page-from",    type=int, default=1,    dest="page_from")
    ap.add_argument("--page-to",      type=int, default=None, dest="page_to")
    args = ap.parse_args()

    since = norm_date(args.since, end=False) if args.since else None
    until = norm_date(args.until, end=True)  if args.until else None

    os.makedirs(CFG["data_dir"], exist_ok=True)

    if args.merge_only:
        merge_all()
    elif args.collect_only:
        collect_urls(args.page_from, args.page_to, since, until)
    elif args.extract_only:
        extract_all(since, until)
        merge_all()
    else:
        collect_urls(args.page_from, args.page_to, since, until)
        extract_all(since, until)
        merge_all()

if __name__ == "__main__":
    main()