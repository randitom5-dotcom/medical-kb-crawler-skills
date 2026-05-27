---
name: nmpa-verify
description: NMPA（国家药监局）医疗器械数据URL与注册证编号一致性验证。使用浏览器逐条打开详情页核对注册号。用于已采集的NMPA数据质量检查、抽样验证。触发词：NMPA验证、URL一致性、注册证编号核对、药监局数据验真。
---

# NMPA 数据验证 Skill

## 适用场景

已通过NMPA skill采集了detail_P*.json数据文件后，验证URL是否与注册证编号一致。

## ⚠️ 唯一可行方法：浏览器 tool

| 方法 | 结果 |
|------|------|
| **浏览器 tool** chrome + browser.open + browser.act(evaluate) | ✅ 唯一可行 |
| Python CDP直连 (websockets, playwright, raw CDP) | ❌ Runtime.evaluate返回空壳 |
| 同tab navigate | ❌ 8-9条后空壳 |

**任何非浏览器 tool 的CDP连接都会被NMPA反爬拦截。**

## 验证流程

### 准备工作

1. 用Python读取目标目录下所有detail_P*.json文件
2. 每文件随机抽取2条记录（`random.seed()`固定种子以确保可复现）
3. 生成抽样队列，每条包含：`key`, `stored_reg`, `url`, `file`
4. 保存队列JSON备用

参考：`scripts/sample_generator.py`

### 浏览器验证（每批4条）

```
轮1: browser.open(nmpa.gov.cn) + open(URL1) + open(URL2) + open(URL3) + open(URL4) + browser.act(wait, 5000)
轮2: browser.act(evaluate, fn=提取JS, targetId=T1) × 4
```

每批结束后：close所有tab → 重复轮1

### 提取JS（已验证可用）

```javascript
()=>{const rows=document.querySelectorAll('table tr');for(const row of rows){const c=row.querySelectorAll('td,th');if(c.length>=2){const k=c[0].textContent.trim().replace(/[\s\r\n]+/g,' ');if(k==='注册证编号'){return c[1].textContent.trim().replace(/[\s\r\n]+/g,' ');}}}return'NOT_FOUND';}
```

### 结果判定

- `actual === stored` → PASS
- `actual !== stored` → FAIL
- `NOT_FOUND` → 反爬空壳，跳过，后续补验
- `tab not found` → 反爬杀tab，跳过，后续补验

## 反爬应对（严格遵循，不可自作主张）

### 必须遵守
- **必须**每批先 open nmpa.gov.cn 建立cookie
- **禁止**同tab navigate（8-9条后必空壳）
- **禁止**使用CDP直连
- **禁止**在eval同轮执行close（close会先于eval杀死tab）
- eval和close必须分两轮执行

### 反爬信号与处理
| 信号 | 含义 | 处理 |
|------|------|------|
| eval返回 `NOT_FOUND` | 页面空壳 | 该条跳过，整批继续 |
| eval返回 `tab not found` | NMPA主动杀tab | 该条跳过，记录待补 |
| 连续2批出现空壳 | 反爬升级 | 重启浏览器：stop → 等30s → start |
| 第4-5个tab频繁死 | tab超限 | 减少到3条/批 |

### 浏览器重启
```
browser.stop → 等待30秒 → browser.start
```
重启后成功率恢复。

## 常见错误（严禁重犯）

1. **URL来源与stored_reg来源不一致** — 抽样时必须从同一个JSON文件读取URL和注册号，禁止交叉混合不同采样文件的数据
2. **eval与close同轮** — 会导致close先杀掉eval目标tab
3. **忘开cookie** — 必须先open nmpa.gov.cn

## 进度追踪

使用 `scripts/track.py` 管理验证进度，记录每条的PASS/FAIL/ERROR状态及actual值。每10条输出一次进度百分比。
