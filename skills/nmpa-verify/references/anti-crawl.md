# NMPA 反爬模式参考

## 已验证的反爬行为

### 空壳页面
页面能打开，`document.querySelectorAll('table tr')` 返回空或数据行为空。
- 触发条件: CDP直连Runtime.evaluate、非浏览器tool的CDP连接
- 表现: eval返回 `NOT_FOUND` 或空字符串
- 处理: 该条目标记为NOT_FOUND，跳过

### 同tab导航空壳
同一tab连续navigate到不同NMPA详情页，第8-9条开始返回空壳。
- 触发条件: browser.navigate复用tab超过~8次
- 表现: eval返回空值
- 处理: 绝不复用tab，每次open新tab

### 批量开tab被杀
同时打开5个以上NMPA详情tab，部分tab会被NMPA主动关闭。
- 触发条件: 单轮同时打开5+个详情页tab
- 表现: 后1-2个tab返回 "tab not found"
- 处理: 每批控制在4个详情tab以内

### 会话级限流
同一浏览器会话连续请求约30分钟后，全部tab返回NOT_FOUND。
- 触发条件: 持续请求超过阈值
- 表现: 所有tab的eval返回NOT_FOUND
- 处理: browser.stop → 等待30秒 → browser.start

## 最佳实践

1. 每批4个详情tab，加1个cookie tab，共5个open
2. 每2-3批（约8-12条）关闭全部tab重建cookie
3. 每5-6批（约20条）重启浏览器
4. eval和close分两轮执行，绝不同轮
5. 跳过空壳条目，全部完成后统一补验
