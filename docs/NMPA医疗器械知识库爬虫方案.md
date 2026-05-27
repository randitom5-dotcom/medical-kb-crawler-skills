# NMPA 医疗器械知识库爬虫方案

## 1. 建设目标

本爬虫项目用于采集、整理和校验国家药品监督管理局及相关公开渠道中的医疗器械注册知识库数据，为后续 MySQL 结构化查询、RAGFlow 知识库检索和智能体问答提供可靠数据基础。

项目目标包括：

1. 采集医疗器械注册产品、注册证、批件公告、审评报告、指导原则、共性问题、交流园地、征求意见稿等公开资料。
2. 保留数据来源 URL、采集时间、页面编号、记录编号、附件关系等可追溯信息。
3. 对抓取结果进行去重、清洗、字段标准化和质量校验。
4. 将结构化数据写入 MySQL，将法规、指导原则、审评报告等非结构化文档导入 RAGFlow。
5. 支持后续增量采集、断点续爬、失败重试和数据审计。

## 2. 数据范围

当前规划的数据类型如下：

| 数据类型 | 典型文件 | 入库方式 | 用途 |
|---|---|---|---|
| 药监局数据查询 | `detail_*.json`、URL 清单 | MySQL | 注册证、产品、注册人、批准日期等精确查询 |
| 批件发布-医疗器械 | `.xlsx` | MySQL / 元数据表 | 批件列表、公告批次、结构化筛选 |
| 医疗器械批准注册产品公告 | `.txt`、`.doc`、`.docx`、`.pdf` | RAGFlow + 元数据 | 公告正文召回、来源引用 |
| 指导原则文本库 | `.txt`、`.doc`、`.docx` | RAGFlow | 法规依据、申报要求、技术审查要求 |
| 审评报告 | `.pdf`、`.txt` | RAGFlow | 同类产品审评关注点、报告引用 |
| 共性问题 | `.txt` | RAGFlow | 问答知识召回 |
| 交流园地 | `.txt`、`.docx` | RAGFlow | 审评经验、沟通材料 |
| 征求意见稿 | `.txt`、`.doc`、`.docx`、压缩包 | RAGFlow / 附件登记 | 政策更新、草案依据 |
| 临床评价路径推荐 | `.xlsx`、`.doc`、`.txt` | MySQL + RAGFlow | 临床评价路径判断 |

## 3. 目录规划

建议爬虫项目仓库命名：

```text
nmpa-medical-device-crawler
```

建议目录结构：

```text
nmpa-medical-device-crawler/
  README.md
  requirements.txt
  .env.example
  .gitignore
  configs/
    crawler.yaml
    categories.yaml
  crawlers/
    nmpa_data_query.py
    nmpa_registration_notice.py
    cmde_guideline.py
    cmde_review_report.py
    cmde_common_question.py
  processors/
    normalize_json.py
    normalize_documents.py
    deduplicate.py
    validate_urls.py
  outputs/
    raw/
    cleaned/
    reports/
  docs/
    crawler_plan.md
```

原始抓取数据应与代码仓库分离保存，避免将大体积 PDF、DOCX、XLSX、JSON 数据直接提交到 Git。

## 4. 采集流程

整体流程：

```text
配置采集任务
-> 获取列表页 URL
-> 解析详情页 URL
-> 抓取详情字段和附件
-> 保存原始快照
-> 写入进度文件
-> 失败重试
-> 生成采集报告
```

关键要求：

1. 每个详情页必须保存原始 URL。
2. 每条记录必须保存采集时间、页码、行号、关键词或分类。
3. 附件必须记录来源页面、附件名称、本地文件路径和下载状态。
4. 爬虫必须支持断点续爬，避免中断后重复抓取。
5. 请求失败、空页面、反爬页面、下载失败要单独记录，不直接丢弃。

## 5. 数据清洗策略

### 5.1 结构化数据

针对 `detail_*.json` 等注册证数据，清洗字段包括：

```text
注册证编号
产品名称
注册人名称
注册人住所
生产地址
管理类别
型号规格
结构及组成
适用范围/预期用途
审批部门
批准日期
生效日期
有效期至
变更情况
来源 URL
```

清洗规则：

1. 去除空白、不可见字符和异常换行。
2. 日期统一为 `YYYY-MM-DD`。
3. 使用注册证编号作为主要业务键。
4. 注册证编号缺失时，使用来源 URL 或内容 hash 作为备用键。
5. 重复记录保留字段更完整的一条，同时记录重复数量。

### 5.2 非结构化文档

法规、指导原则、审评报告、公告正文等文档先做基础清洗：

1. 按数据来源分类。
2. 生成文件 hash，识别物理重复文件。
3. 保留标题、发布日期、来源 URL、附件关系等元数据。
4. 按分类导入不同 RAGFlow Dataset。

建议 Dataset：

```text
mdr_guidelines
mdr_review_reports
mdr_common_questions
mdr_exchange
mdr_draft_comments
mdr_registration_announcements
mdr_clinical_evaluation
```

## 6. 入库方案

### 6.1 MySQL

MySQL 存储结构化数据和文档元数据：

```text
medical_device_registration_records
medical_device_kb_files
medical_device_kb_ingest_runs
```

用途：

1. 精确查询注册证编号、产品名称、注册人、批准日期。
2. 统计不同分类、不同企业、不同管理类别的数据。
3. 追踪文件来源、hash、入库状态和清洗批次。

### 6.2 RAGFlow

RAGFlow 存储非结构化文档：

```text
指导原则
审评报告
共性问题
交流园地
征求意见稿
注册产品公告
临床评价材料
```

第一阶段可以使用 RAGFlow 默认解析和切分策略；后续根据召回效果，对重点类型做专用切分：

| 文档类型 | 后续优化策略 |
|---|---|
| 指导原则 | 按章节、条款切分 |
| 审评报告 | 按产品概述、审评关注点、结论切分 |
| 共性问题 | 按一问一答切分 |
| 公告正文 | 标题、日期、正文、附件元数据绑定 |
| 表格文件 | 优先转结构化表或 Markdown 表格 |

## 7. 质量校验

每次采集和入库后生成校验报告：

```text
summary.json
file_inventory.csv
content_unit.csv
missing_url.csv
duplicate_url.csv
url_conflict.csv
missing_file.csv
orphan_attachment.csv
unreadable_file.csv
blank_content.csv
schema_variant.csv
```

重点检查：

1. URL 是否缺失。
2. 同一 URL 是否对应多个不同注册证。
3. 附件是否下载成功。
4. 本地附件是否能反向关联到来源页面。
5. JSON schema 是否发生变化。
6. 是否存在空文件、损坏文件、重复文件。

## 8. 增量更新

增量采集建议使用以下标识判断是否需要更新：

```text
source_url
registration_certificate_number
file_size
mtime
sha256
content_hash
```

增量策略：

1. 已存在且 hash 不变：跳过。
2. URL 存在但内容变化：保留历史版本，写入更新记录。
3. 新 URL：新增记录。
4. 抓取失败：写入失败队列，后续重试。

## 9. Git 管理建议

Git 仓库只保存代码、配置模板和文档，不保存大规模原始数据。

建议 `.gitignore`：

```gitignore
.env
outputs/
data/
raw/
cleaned/
reports/
*.log
__pycache__/
*.pyc
.venv/
```

建议仓库 Description：

```text
NMPA medical device data crawler, cleaner, and knowledge-base ingestion toolkit.
```

## 10. 当前状态

当前已经完成：

1. 药监局数据查询 JSON 清洗。
2. 结构化注册数据写入 MySQL。
3. RAGFlow Dataset 分类设计。
4. RAGFlow 文档入库脚本初版。
5. 工程目录运行产物清理。

后续待完成：

1. 修复 RAGFlow 大批量 `content.txt` 重名上传问题。
2. 全量上传非结构化文档到 RAGFlow。
3. 分批触发 RAGFlow 解析，避免队列阻塞。
4. 建立 RAGFlow 解析状态巡检脚本。
5. 增加端到端验证用例，检查召回质量和引用准确性。
