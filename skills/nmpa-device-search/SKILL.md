---
name: nmpa-device-search
description: NMPA（国家药监局）医疗器械注册数据采集 Skill。用于按关键词抓取 datasearch 列表页 URL、批量提取 search-info 详情页字段、断点续跑、空缺补抓、合并 detail_Pxxx.json 并做完整性校验。触发词：NMPA 爬虫、器械注册、药监局数据、注册证抓取、datasearch。
updated: 2026-05-27
---

# NMPA 医疗器械注册数据采集

## 适用场景

当用户需要从国家药监局数据查询页面批量采集医疗器械注册证信息时使用本 Skill。

目标页面：

- 列表页：`https://www.nmpa.gov.cn/datasearch/search-result.html`
- 详情页：`https://www.nmpa.gov.cn/datasearch/search-info.html`

核心产物：

- `_urls_*.json`：列表页 URL 清单
- `detail/PxxxRxx.json`：单条详情临时结果
- `detail_Pxxx.json`：按页合并后的最终结果
- `_extract_ckpt.json`：断点续跑状态

## 环境要求

先启动带 CDP 的 Chrome：

```powershell
Start-Process "chrome" -ArgumentList "--remote-debugging-port=18800","--remote-allow-origins=*","--no-first-run","--no-default-browser-check"
```

安装依赖：

```bash
pip install -r requirements.txt
playwright install chromium
```

可选环境变量：

- `NMPA_CDP_URL`：Chrome CDP 地址，默认 `http://127.0.0.1:18800`
- `NMPA_OUT_ROOT`：采集结果根目录，默认当前目录下 `outputs`
- `OPENCLAW_CMD`：`openclaw` 命令路径；不配置时从 `PATH` 查找

## 推荐入口

在本 Skill 目录运行：

```bash
cd skills/nmpa-device-search
python run.py phase1 "重组" 1 50 --out-root D:\work\nmpa-output
python run.py phase2 D:\work\nmpa-output\重组\p1-50\_urls_chongzu_P001-050.json
python run.py check D:\work\nmpa-output\重组\p1-50\_urls_chongzu_P001-050.json
python run.py fill-fast D:\work\nmpa-output\重组\p1-50\_urls_chongzu_P001-050.json
python run.py merge D:\work\nmpa-output\重组\p1-50
python run.py validate D:\work\nmpa-output\重组\p1-50
```

也可以执行全流程：

```bash
python run.py all "重组" 1 50 --out-root D:\work\nmpa-output
```

## 流程判断

- 新关键词首次采集：先 `phase1`，再 `phase2`，最后 `merge` 和 `validate`
- 已有 `_urls_*.json`：从 `phase2` 开始
- 存在空记录或缺失记录：先 `check`，再 `fill` 或 `fill-fast`
- 少量补抓：用 `fill`
- 大量补抓：用 `fill-fast`
- 只看结果质量：用 `validate` 或 `status`

## 反爬注意

- `phase2` 依赖 `openclaw browser open` 打开详情页，再由 `extract_tabs.py` 读取已打开标签页
- `fill-fast` 直连 CDP，速度更快，但遇到空壳页时应降低批量或重启浏览器
- 若出现 `NOT_FOUND`、空字段、tab 被关闭，先暂停 30 秒并重启 Chrome CDP
- 不要把采集产物提交到 Git，仓库 `.gitignore` 已忽略常见输出文件

## 脚本说明

- `run.py`：统一入口，推荐使用
- `scripts/extract_urls.py`：列表页 URL 抽取
- `scripts/extract_batch.py`：批量打开详情页并提取
- `scripts/extract_tabs.py`：读取已打开详情标签页
- `scripts/extract_direct.py`：逐条补抓
- `scripts/extract_direct_batch.py`：批量补抓
- `scripts/merge_to_pages.py`：合并为 `detail_Pxxx.json`
- `scripts/validate.py`：完整性校验
