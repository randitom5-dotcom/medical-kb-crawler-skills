---
name: cmde-ltgxwt-scraper
description: CMDE国家药品监督管理局医疗器械技术审评中心共性问题页面抓取。使用DrissionPage自动化浏览器，列表页收集URL→详情页提取：有表格保存xlsx，纯文字保存txt，支持断点续传、3轮递增重试、日期/页码范围筛选。触发词：CMDE、共性问题、医疗器械审评、ltgxwt、技术审评中心、器审中心。
---

# CMDE 共性问题抓取

> 目标：`https://www.cmde.org.cn/splt/ltgxwt/index.html`
> 输出：有表格 → `.xlsx`，纯文字 → `.txt`，合并 → `all_ltgxwt.xlsx`
> 规模：29 列表页 / ~576 条

## 工程位置

脚本位于两处（内容相同）：
- **Skill 内置**: `scripts/cmde_ltgxwt_spider.py`
- **用户项目**: `D:\work\cmde_ltgxwt_spider.py`

运行前 `cd` 到脚本所在目录即可。

## 环境

```bash
pip install DrissionPage beautifulsoup4 openpyxl pandas
```

DrissionPage 自动使用系统 Chrome，**不需要手动启动 Chrome 或 CDP 端口**。

## 运行命令

```bash
cd D:\work

# 全流程
python -u cmde_ltgxwt_spider.py

# 分步
python -u cmde_ltgxwt_spider.py --collect-only
python -u cmde_ltgxwt_spider.py --extract-only
python -u cmde_ltgxwt_spider.py --merge-only

# 筛选
python -u cmde_ltgxwt_spider.py --since 2024
python -u cmde_ltgxwt_spider.py --since 2022-01 --until 2023-12
python -u cmde_ltgxwt_spider.py --page-from 10 --page-to 20
```

## 页面结构

### 列表页 URL 规律

```
Page 1: .../ltgxwt/index.html
Page 2: .../ltgxwt/index_1.html
Page N: .../ltgxwt/index_{N-1}.html
末页(29): .../ltgxwt/index_28.html
```

选择器：`.child-list .list ul li` → `a` 取标题+href，`span` 取日期。

href 转换：`../../splt/ltgxwt/xxx.html` → `https://www.cmde.org.cn/splt/ltgxwt/xxx.html`

### 详情页两种类型

**类型1：纯文字**
```html
<h2 class="title">标题</h2>
<div class="date">发布时间：YYYY-MM-DD</div>
<div class="text"><p>段落...</p></div>
```
→ 输出 `.txt`

**类型2：含表格**
```html
<div class="text">
  <table>
    <tr><td><strong>序号</strong></td>...</tr>  <!-- strong/b 标识表头 -->
    <tr><td>1</td>...</tr>
  </table>
</div>
```
→ 输出 `.xlsx`（Sheet "Data" 含表格，可选 Sheet "Text" 含正文段落）

## 字段提取

- 标题：优先 `h2.title`，其次 `meta[ArticleTitle]`
- 日期：优先 `meta[PubDate]` content 前10位，其次 `div.date`
- 内容：`div.text`
- 表头判断：`strong` 或 `b` 标签
- 段落清洗：`re.sub(r"^[\u3000\s]+", "", p.get_text(strip=True))`

## 输出结构

```
cmde_ltgxwt/
├── urls.json          # 收集到的所有详情页 URL
├── log.csv            # 每条抓取日志
├── empty_final.json   # 3轮重试后仍失败的条目
├── txt/               # 纯文字页面
├── xlsx/              # 含表格页面
└── all_ltgxwt.xlsx    # 合并大表
```

文件命名：`{标题} ({日期}).扩展名`，Windows 非法字符 → `_`，超过150字符截断。

## 断点续传

同时检查 `txt/` 和 `xlsx/` 两个目录，已有文件跳过。中断重跑即可。

## 3轮递增重试

```
主轮 wait 1.5~3.0s/条
 ↓ EMPTY
R1 wait 4.0~7.0s  轮间休息 30s
R2 wait 8.0~14.0s 轮间休息 60s
R3 wait 16.0~28.0s 轮间休息 120s
 ↓ 仍空 → empty_final.json
```

## 故障处理

| 问题 | 原因 | 解决 |
|------|------|------|
| DrissionPage 找不到 Chrome | 未安装或路径不对 | 安装 Chrome |
| 页面加载超时 | 网络慢/反爬 | 自动重试3次，仍失败进RETRY轮 |
| EMPTY 大量出现 | 频率过高 | 增大 CFG wait 区间 |
| txt 内容为空 | 结构不符预期 | 检查 div.text，查看 log.csv |
| xlsx 无表头 | 未用 strong/b | 查看页面结构调整判断逻辑 |
