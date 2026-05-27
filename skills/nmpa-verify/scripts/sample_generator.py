# -*- coding: utf-8 -*-
"""NMPA 数据抽样脚本 v2
从指定目录的 detail_P*.json 文件中每文件随机抽取 N 条记录，
生成验证队列 JSON 文件。

兼容两种数据格式：
  A) 字典格式: {"P1R1_xxx": {"_url": "...", "fields": {"注册证编号": "..."}}}
  B) 数组格式: [{"url": "...", "reg": "...", "fields": {"注册证编号": "..."}}]

用法：
  python sample_generator.py <目录路径> [每文件抽样数] [随机种子]

示例：
  python sample_generator.py "D:\\data\\硅橡胶" 2 42
  # 输出: _verify_samples.json
"""

import json, os, random, sys

def _get_url(item):
    """兼容 _url 和 url 两种字段名"""
    return item.get('_url') or item.get('url') or ''

def _get_reg(item):
    return item.get('fields', {}).get('注册证编号', '')

def main():
    if len(sys.argv) < 2:
        print("用法: python sample_generator.py <目录路径> [每文件抽样数=2] [随机种子=42]")
        sys.exit(1)
    
    base_dir = sys.argv[1]
    sample_per_file = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 42
    
    random.seed(seed)
    
    all_files = []
    for sub in sorted(os.listdir(base_dir)):
        sub_path = os.path.join(base_dir, sub)
        if not os.path.isdir(sub_path):
            continue
        for jf in sorted(os.listdir(sub_path)):
            if jf.startswith('detail_P') and jf.endswith('.json'):
                all_files.append((sub, jf, os.path.join(sub_path, jf)))
    
    samples = []
    for sub, jf, fp in all_files:
        with open(fp, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        entries = []  # list of (key, item_with_url_and_reg)
        
        if isinstance(data, dict):
            # 格式A: 字典
            for k, v in data.items():
                if isinstance(v, dict) and _get_url(v):
                    entries.append((k, v))
        elif isinstance(data, list):
            # 格式B: 数组
            for item in data:
                if isinstance(item, dict) and _get_url(item):
                    # 用 page/row/reg 构造 key
                    pg = item.get('page', '?')
                    rw = item.get('row', '?')
                    rg = item.get('reg', '?')
                    key = f"P{pg}R{rw}_{rg}"
                    entries.append((key, item))
        
        if not entries:
            continue
        
        n = min(sample_per_file, len(entries))
        for key, item in random.sample(entries, n):
            samples.append({
                'sub': sub,
                'file': jf,
                'key': key,
                'url': _get_url(item),
                'stored_reg': _get_reg(item)
            })
    
    out_path = os.path.join(os.path.dirname(base_dir) or '.', '_verify_samples.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(samples, f, ensure_ascii=False, indent=2)
    
    print(f"抽样完成: {len(samples)} 条 (来自 {len(all_files)} 个文件)")
    print(f"每文件抽样: {sample_per_file} 条")
    print(f"输出: {out_path}")


if __name__ == '__main__':
    main()
