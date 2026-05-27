# NMPA 医疗器械爬虫 Skills

本仓库用于保存医疗器械注册知识库采集过程中使用的 OpenClaw / Codex Skills。

当前主要包含两个能力：

| Skill | 说明 |
|---|---|
| `nmpa-device-search` | 药监局医疗器械注册数据抓取。支持搜索关键词、提取列表 URL、抓取详情页字段、断点续爬、空缺补采和结果校验。 |
| `nmpa-verify` | 药监局医疗器械数据验证。用于抽样核对详情页 URL 与注册证编号是否一致，辅助发现 URL 冲突、错配和采集异常。 |

## 目录结构

```text
nmpa-medical-device-crawler/
  README.md
  .gitignore
  skills/
    nmpa-device-search/
      SKILL.md
      scripts/
    nmpa-verify/
      SKILL.md
      references/
      scripts/
```

## 使用说明

每个 Skill 都是独立目录，核心说明写在各自的 `SKILL.md` 中：

```text
skills/nmpa-device-search/SKILL.md
skills/nmpa-verify/SKILL.md
```

脚本放在对应 Skill 的 `scripts/` 目录下。使用前请先阅读对应 `SKILL.md`，确认运行环境、输入文件和输出路径。
