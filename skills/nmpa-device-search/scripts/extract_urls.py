"""
extract_urls.py — Phase 1: 从 NMPA 搜索结果页提取所有条目 URL

用法：
  python extract_urls.py "关键词" [起始页] [结束页]

示例：
  python extract_urls.py "重组" 1 100     # 提取第1-100页（共1000条URL）
  python extract_urls.py "注射用" 1 81    # 提取第1-81页

原理：
  - 通过 Playwright CDP 直连 Chrome，逐页打开 NMPA 搜索结果
  - 每页 10 条记录，读取页面 DOM 获取 URL
  - 输出 _urls_{拼音}_{页码范围}.json

输出格式：
  { "1": [{"row":1, "reg":"...", "id":"...", "url":"..."}, ...], "2": [...] }

依赖：
  - playwright
  - Chrome 必须已启动并开启 CDP：chrome --remote-debugging-port=18800 --remote-allow-origins=*
"""
import json, time, os, sys, io, re
from urllib.parse import quote

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

CDP = os.getenv("NMPA_CDP_URL", "http://127.0.0.1:18800")
SEARCH_URL = "https://www.nmpa.gov.cn/datasearch/search-result.html"

# ====== 输出目录 ======
OUT_ROOT = os.getenv("NMPA_OUT_ROOT", os.path.join(os.getcwd(), "outputs"))

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def pinyin_kw(kw):
    """简单拼音映射，够用就行"""
    from pypinyin import lazy_pinyin
    return ''.join(lazy_pinyin(kw))

def parse_args():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    kw = sys.argv[1]
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    end = int(sys.argv[3]) if len(sys.argv) > 3 else start
    return kw, start, end

def main():
    kw, start_page, end_page = parse_args()
    
    # 拼音作为文件名标识
    try:
        py = pinyin_kw(kw)
    except ImportError:
        py = re.sub(r'[^\w]', '', kw)  # fallback
    
    # 创建输出文件夹
    page_range = f"p{start_page}-{end_page}"
    out_dir = os.path.join(OUT_ROOT, kw, page_range)
    os.makedirs(out_dir, exist_ok=True)
    
    out_file = os.path.join(out_dir, f"_urls_{py}_P{start_page:03d}-{end_page:03d}.json")
    
    log(f"关键词: {kw}")
    log(f"页码范围: {start_page} ~ {end_page}")
    log(f"输出: {out_file}")
    
    from playwright.sync_api import sync_playwright
    
    pw = sync_playwright().start()
    b = pw.chromium.connect_over_cdp(CDP)
    ctx = b.contexts[0]
    
    all_data = {}
    total_urls = 0
    
    for page_num in range(start_page, end_page + 1):
        # 搜索结果页 URL（NMPA 搜索使用 POST 或带参数的 URL）
        # 先打开搜索主页，然后通过 Vue 路由跳转到指定页
        search_url = f"{SEARCH_URL}?searchWord={quote(kw)}&page={page_num}"
        
        log(f"\nPage {page_num}/{end_page}")
        
        try:
            pg = ctx.new_page()
            pg.goto(search_url, timeout=30000, wait_until="domcontentloaded")
            time.sleep(5)  # 等待 Vue 渲染
            
            # 尝试多种方式提取数据
            results = pg.evaluate("""() => {
                var items = [];
                
                // 方式1: 从 DOM 读取搜索结果列表
                var rows = document.querySelectorAll('.el-table__body-wrapper tbody tr, .search-list li, .result-item');
                
                rows.forEach(function(row, idx) {
                    var links = row.querySelectorAll('a[href*="search-info.html"]');
                    if (links.length === 0) {
                        // 尝试其他选择器
                        links = row.querySelectorAll('a');
                    }
                    links.forEach(function(a) {
                        var href = a.getAttribute('href');
                        if (href && href.indexOf('search-info.html') > -1) {
                            var idMatch = href.match(/nmpa=aWQ9([a-f0-9]+)/);
                            var id = idMatch ? idMatch[1] : '';
                            var text = a.textContent.trim();
                            // 尝试提取注册证编号
                            var regMatch = text.match(/([京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤川青藏宁琼]械注[准进许]\\d{11})/);
                            var reg = regMatch ? regMatch[1] : '';
                            items.push({
                                row: items.length + 1,
                                reg: reg,
                                id: id,
                                url: new URL(href, window.location.href).href
                            });
                        }
                    });
                });
                
                // 方式2: 遍历所有 search-info.html 链接
                if (items.length === 0) {
                    var allLinks = document.querySelectorAll('a');
                    allLinks.forEach(function(a) {
                        var href = a.getAttribute('href');
                        if (href && href.indexOf('search-info.html') > -1) {
                            var idMatch = href.match(/nmpa=aWQ9([a-f0-9]+)/);
                            var id = idMatch ? idMatch[1] : '';
                            var fullUrl = new URL(href, window.location.href).href;
                            // 去重
                            if (!items.some(function(i) { return i.url === fullUrl; })) {
                                items.push({
                                    row: items.length + 1,
                                    reg: '',
                                    id: id,
                                    url: fullUrl
                                });
                            }
                        }
                    });
                }
                
                return JSON.stringify(items);
            }""")
            
            items = json.loads(results)
            
            if items:
                all_data[str(page_num)] = items
                total_urls += len(items)
                log(f"  Got {len(items)} URLs")
                # 打印前两条预览
                for it in items[:2]:
                    log(f"    R{it['row']}: {it.get('reg','?')[:20]:20s} {it['url'][:80]}")
            else:
                log(f"  WARN: 0 URLs found on page {page_num} (反爬空壳？)")
                all_data[str(page_num)] = []
            
            pg.close()
            time.sleep(1.5)  # 翻页间隔
            
        except Exception as e:
            log(f"  ERROR: {e}")
            all_data[str(page_num)] = []
            try:
                pg.close()
            except:
                pass
        
        # 每 10 页保存一次
        if page_num % 10 == 0:
            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2)
            log(f"  --- saved checkpoint ({len(all_data)} pages, {total_urls} URLs) ---")
    
    # 最终保存
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)
    
    b.close()
    pw.stop()
    
    log(f"\n{'='*50}")
    log(f"DONE! {len(all_data)} pages, {total_urls} URLs")
    log(f"Output: {out_file}")

if __name__ == "__main__":
    main()
