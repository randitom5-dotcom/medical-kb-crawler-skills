# -*- coding: utf-8 -*-
"""NMPA 验证进度追踪脚本
管理验证队列，追踪PASS/FAIL/ERROR状态，输出下一批待验证URL。

用法：
  python track.py <队列文件> <结果文件> [--next N] [--report]

示例：
  python track.py _verify_samples.json _results.json --next 4
  python track.py _verify_samples.json _results.json --report
"""

import json, sys, os

def main():
    if len(sys.argv) < 3:
        print("用法: python track.py <队列文件> <结果文件> [--next N] [--report]")
        sys.exit(1)
    
    queue_path = sys.argv[1]
    results_path = sys.argv[2]
    
    queue = json.load(open(queue_path, 'r', encoding='utf-8'))
    
    # Load existing results
    results = {}
    if os.path.exists(results_path):
        try:
            results = json.load(open(results_path, 'r', encoding='utf-8'))
            # Convert from list to dict if needed
            if isinstance(results, list):
                results = {i: r for i, r in enumerate(results)}
        except:
            results = {}
    
    done = set(int(k) for k in results.keys())
    total = len(queue)
    
    args = sys.argv[3:]
    
    if '--report' in args:
        stats = {'PASS': 0, 'FAIL': 0, 'ERROR': 0, 'NOT_FOUND': 0}
        for r in results.values():
            s = r.get('status', 'UNKNOWN')
            stats[s] = stats.get(s, 0) + 1
        
        print(f"总进度: {len(done)}/{total} ({len(done)*100//total}%)")
        print(f"PASS: {stats['PASS']} | FAIL: {stats['FAIL']} | ERROR: {stats.get('ERROR',0)} | NF: {stats.get('NOT_FOUND',0)}")
        return
    
    # Show next N pending
    n = 4
    for i, arg in enumerate(args):
        if arg == '--next' and i + 1 < len(args):
            n = int(args[i + 1])
    
    pending = [i for i in range(len(queue)) if i not in done]
    
    print(f"完成: {len(done)}/{total} | 待验证: {len(pending)}")
    print()
    for idx in pending[:n]:
        s = queue[idx]
        print(f"[{idx}] {s['key']} ({s['file']})")
        print(f"  stored: {s['stored_reg']}")
        print(f"  url: {s['url']}")
        print()


if __name__ == '__main__':
    main()
