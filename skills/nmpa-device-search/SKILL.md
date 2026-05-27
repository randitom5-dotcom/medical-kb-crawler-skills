---
name: nmpa-device-search
description: NMPA（国家药监局）器械注册数据全自动爬取。搜索关键词→列表页提取URL→详情页提取字段→校验合并。支持断点续传、反爬重试、空缺补刀。触发词：NMPA爬虫、器械注册、datasearch、search-info、提取注册数据。
updated: 2026-05-20
---

# NMPA 器械注册数据爬取 Skill

> 目标页：`https://www.nmpa.gov.cn/datasearch/search-result.html`
> 输出：每个关键词 → `detail_Pxxx.json`（每页 10 条记录，17+ 字段）
> 规模：取决于关键词，例：「重组」~560 页 / 5600+ 条

---

## 四阶段流程

```
Phase 1: 提取 URL       Phase 2: 提取详情        Phase 3: 修复空缺       Phase 4: 合并整理
┌──────────────────┐   ┌──────────────────┐   ┌──────────────────┐   ┌──────────────────┐
│ CDP 逐页翻搜索    │   │ 批量开标签 →      │   │ 查空缺 →          │   │ detail/PxRy.json │
│ 结果页 → 读 DOM  │ → │ extract_tabs.py  │ → │ extract_direct   │ → │ → detail_Pxxx    │
│ 每页 10 条 URL   │   │ 提取表格字段      │   │ 逐条 CDP 补刀     │   │ → 清理临时文件   │
│                  │   │ ckpt 断点续跑     │   │                   │   │ → validate 校验  │
└──────────────────┘   └──────────────────┘   └──────────────────┘   └──────────────────┘
```

---

## 环境准备

### 1. 启动 Chrome CDP

```powershell
Start-Process "chrome" -ArgumentList `
  "--remote-debugging-port=18800",
  "--remote-allow-origins=*",
  "--no-first-run","--no-default-browser-check"
```

> ⚠️ `--remote-allow-origins=*` 必须带，否则 WebSocket 被 Chrome 拒绝（403）

### 2. 依赖

```bash
pip install playwright openpyxl pypinyin
playwright install chromium
```

---

## 快速开始

### 一键全流程

```bash
cd C:\Users\Administrator\.openclaw\plugin-skills\nmpa-device-search
python run.py all "重组" 1 50
```

### 分步执行

```bash
# Step 1: 提取 URL（每页 10 条）
python run.py phase1 "重组" 1 50

# Step 2: 批量提取详情
python run.py phase2 D:\work\爬虫\claw\result\end\重组\p1-50\_urls_chongzu_P001-050.json

# Step 3: 检查空缺
python run.py check D:\work\爬虫\claw\result\end\重组\p1-50\_urls_chongzu_P001-050.json

# Step 4: 补空缺（按 check 输出的 --positions 参数）
python run.py fill D:\work\爬虫\claw\result\end\重组\p1-50\_urls_chongzu_P001-050.json --positions P1R3 P5R7 ...
python run.py fill-fast ...  # 加速版（批量直连 CDP，~10s/条）

# Step 5: 合并整理
python run.py merge D:\work\爬虫\claw\result\end\重组\p1-50

# Step 6: 校验
python run.py validate D:\work\爬虫\claw\result\end\重组\p1-50

# 查看状态
python run.py status D:\work\爬虫\claw\result\end\重组\p1-50
```

---

## 存储规范

```
D:\work\爬虫\claw\result\end\
├── {关键词}/
│   └── p{start}-{end}/                 # 页码范围由实际文件名决定
│       ├── _urls_{拼音}_Pxxx-xxx.json   # Phase 1: URL 总表
│       ├── detail/                      # Phase 2: 临时文件
│       │   ├── P001R01.json
│       │   └── ...
│       ├── temp_detail/                 # Phase 3: 补刀临时文件
│       ├── _extract_ckpt.json           # 断点续跑状态
│       └── detail_P001.json ~ Pxxx.json # Phase 4: 最终输出
```

### URL 文件格式 (`_urls_*.json`)

```json
{
  "1": [
    {
      "row": 1,
      "reg": "湘械注准20252141043",
      "id": "fff1fb819490ea162c1a6a0ac4454e37",
      "url": "https://www.nmpa.gov.cn/datasearch/search-info.html?nmpa=aWQ9..."
    }
  ]
}
```

### 最终输出格式 (`detail_Pxxx.json`)

```json
{
  "P51R1_湘械注准20252141043": {
    "_page": "51",
    "_row": "1",
    "_status": "ok",
    "_filled": 17,
    "_time": "2026-05-14 03:26:00",
    "_url": "https://www.nmpa.gov.cn/datasearch/search-info.html?...",
    "_search_url": "https://www.nmpa.gov.cn/datasearch/search-result.html",
    "fields": {
      "注册证编号": "湘械注准20252141043",
      "注册人名称": "湖南萨妍生物科技有限公司",
      "注册人住所": "...",
      "生产地址": "...",
      "产品名称": "医用重组胶原蛋白冻干敷料",
      "管理类别": "第二类",
      "型号规格": "...",
      "结构及组成/主要组成成分": "...",
      "适用范围/预期用途": "...",
      "产品储存条件及有效期": "",
      "附件": "产品技术要求",
      "其他内容": "其他内容",
      "备注": "...",
      "审批部门": "湖南省药品监督管理局",
      "批准日期": "2025-12-31",
      "有效期至": "2030-12-30",
      "变更情况": ""
    }
  }
}
```

---

## 脚本清单

```
nmpa-device-search/
├── SKILL.md                    # 本文档
├── run.py                      # 一键入口（推荐使用）
└── scripts/
    ├── extract_urls.py         # Phase 1: CDP 翻搜索页 → 提取 URL
    ├── extract_batch.py        # Phase 2: 批量开标签 → extract_tabs.py 提取
    ├── extract_tabs.py         # Phase 2 引擎: CDP 读已开标签页的 table
    ├── extract_direct.py       # Phase 3: 逐条 CDP 直提（绕过 URL 重定向）
    ├── extract_direct_batch.py # Phase 3 加速版: 保持 CDP 连接批量补刀
    ├── merge_to_pages.py       # Phase 4: 合并 PxRy.json → detail_Pxxx.json
    └── validate.py             # 校验: 完整性、空记录、字段覆盖率
```

---

## 各阶段详解

### Phase 1 — 提取 URL

```
extract_urls.py "关键词" 起始页 结束页
```

- 通过 CDP 逐页打开 NMPA 搜索结果页
- 等待 Vue 渲染完成后读取 DOM 获取 10 条 URL
- 每 10 页自动保存 checkpoint
- 输出 `_urls_{拼音}_Pxxx-xxx.json`

### Phase 2 — 提取详情

```
extract_batch.py <url_file.json>
```

- 每批打开 5 个标签页 → 等待 12s → 调用 `extract_tabs.py` 读取
- ckpt 只记录成功 URL，失败自动重试
- 输出 `detail/PxxxRxx.json`（每条一个文件）

### Phase 3 — 修复空缺

```
# 查空缺
python run.py check <url_file.json>

# 逐条补刀（稳定但慢）
extract_direct.py <url_file.json> --positions P51R6 P51R7 ...

# 批量补刀（快，~10s/条）
extract_direct_batch.py <url_file.json> --positions P51R6 P51R7 ...
```

- `extract_direct.py`：通过 `openclaw browser open` 开标签 → CDP 提取 → 关标签
- `extract_direct_batch.py`：保持 CDP 连接，`new_page()` → `goto()` → 提取 → 关页面
- 两者都**不依赖 URL 精确匹配**，直接定位 `search-info.html` 标签页

### Phase 4 — 合并整理

```
merge_to_pages.py <detail_dir> [output_dir]
```

- 自动检测页码范围
- 合并为 `detail_Pxxx.json`
- 记录 `_status` / `_filled` / `_time` 等元数据
- 手动删除 `detail/` 临时目录和 `_extract_ckpt.json`

---

## 工具选择速查

| 场景 | 工具 | 说明 |
|------|------|------|
| 新关键词全流程 | `run.py all` | 一键 Phase 1→4 |
| 已有 URL 文件 | `run.py phase2` | 从 Phase 2 开始 |
| 少量空缺 (<20条) | `run.py fill ...` | extract_direct.py 逐条 |
| 大量空缺 (>20条) | `run.py fill-fast ...` | extract_direct_batch.py 批量 |
| 查看状态 | `run.py status <folder>` | 综合状态报告 |

---

## 反爬知识库

| 方法 | 结果 | 说明 |
|------|------|------|
| **CDP + openclaw browser open** | ✅ | Phase 2 主方案，开标签等待 |
| **CDP page.goto()** | ✅ | Phase 1/3 用 playwright CDP 直连 |
| Playwright 独立浏览器 | ❌ 400/412 | TLS 指纹被瑞数识别 |
| Python requests | ❌ 412 | HTTP 指纹被识别 |
| 浏览器同 tab 导航 | ⚠️ 可能失败 | NMPA search-info.html 会重定向 |

### 反爬节奏

- 每页间隔 ≥ 1.5s
- 每批 5 标签 + 12s 等待
- 200+ 次操作后建议重启浏览器

---

## 关键经验教训

1. **NMPA 详情页会重定向**：`search-info.html` 的 `id` 参数会变，`extract_tabs.py` 的 URL 精确匹配可能失败。用 `extract_direct.py` 绕过
2. **浏览器定期清标签**：200+ 次操作后 CDP 可能卡死，重启浏览器解决
3. **逐条比批处理可靠**：空记录单独逐条补，用 `extract_direct.py`
4. **ckpt 是断点续跑关键**：只记录成功 URL，支持中断后续跑
5. **页码范围由实际文件名决定**：不可硬编码，merge 时自动检测
6. **⚠️ 绝不擅自删除数据文件**：补刀完先备份，验证无误后由用户清理

---

## 已完成任务

| 关键词 | 页码范围 | 记录数 | 状态 | 输出位置 |
|--------|----------|--------|------|----------|
| 注射用 | P1-81 | 809 条 | ✅ | `注射用\p1-81\` |
| 重组 | P51-100 | 500 条 | ✅ | `重组\p51-100\` |
| 重组 | P101-150 | 500 条 | ✅ | `重组\p101-150\` |
| 重组 | P151-200 | 500 条 | ✅ | `重组\p151-200\` |
| 重组 | P201-250 | 500 条 | ✅ | `重组\p201-250\` |
| 重组 | P251-300 | 500 条 | ✅ | `重组\p251-300\` |
| 重组 | P301-350 | 500 条 | ✅ | `重组\p301-350\` |
| 重组 | P351-400 | 500 条 | ✅ | `重组\p351-400\` |
| 重组 | P401-450 | 500 条 | ✅ | `重组\p401-450\` |
| 重组 | P451-500 | 500 条 | ✅ | `重组\p451-500\` |
| 重组 | P500-564 | 646 条 | ✅ | `重组\p501-550\` + `重组\p551-564\` |
| 聚四氟乙烯 | P1-57 | 566 条 | ✅ | `聚四氟乙烯\p1-57\` |
| 软组织 | P1-50 | 500 条 | ✅ | `软组织\p1-50\` |
| 软组织 | P51-100 | 500 条 | ✅ | `软组织\p51-100\` |
| 软组织 | P101-150 | 500 条 | ✅ | `软组织\p101-150\` |
| 软组织 | P151-200 | 500 条 | ✅ | `软组织\p151-200\` |
| 软组织 | P201-250 | 500 条 | ✅ | `软组织\p201-250\` |
| 软组织 | P251-278 | 277 条 | ✅ | `软组织\p251-278\` |

---

## 故障处理

| 问题 | 原因 | 解决 |
|------|------|------|
| CDP WebSocket 403 | Chrome 缺少 `--remote-allow-origins=*` | 重启 Chrome 加参数 |
| `extract_tabs.py` 大量 SKIP/EMPTY | URL 重定向导致匹配失败 | 改用 `extract_direct.py` 补刀 |
| 浏览器卡死 | 200+ 标签积压内存泄漏 | 重启 Chrome |
| `openclaw browser open` 超时 | openclaw CLI 响应慢 | 改用 `extract_direct_batch.py` |
| 大量空白记录 | 反爬间歇空壳 | 自动进入重试，或 4s 间隔慢速补刀 |
| 文件路径中文乱码 | Windows GBK 编码 | 所有脚本已设 `utf-8` stdout |
