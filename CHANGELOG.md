# 更新日志

本项目的所有重要变更都记录在此文件。

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)：不兼容的配置或行为调整升主版本号，新增功能升次版本号，修复与文档更新升修订号。

## [1.0.0] - 2026-12-25

首个正式版本：基于 [findmover/wxread](https://github.com/findmover/wxread) 改造的多账号版本，保留旧版单账号（本地 / Docker 环境变量）模式。

### 新增

- **多账号集中配置**：所有账号写入一份 JSON，存放在单个 GitHub Secret `WXREAD_ACCOUNTS_JSON`；`defaults` 共享默认值，账号字段按“账号 → `defaults` → 代码默认值”三层继承。
- **动态矩阵运行**：`deploy.yml` 的 `setup` Job 校验 Secret 并输出账号列表，`run` Job 为每个账号生成独立矩阵 Job（独立运行环境与出口 IP），`fail-fast: false` 隔离单个账号失败；定时触发时每个 Job 随机延迟 0~10 分钟启动。
- **定时与手动触发**：北京时间每天 03:07 自动运行，支持 `workflow_dispatch` 运行全部账号或指定账号代号；保留 `keepalive` Job 防止定时任务被禁用。
- **今日时长补差与降级**：配置官方 Skill API Key 后查询今日已读时长，只补差额并每 5 轮校准；API Key 失效时记录 warning、按 `read_num` 继续运行并推送提醒，不再中断任务。
- **多推送渠道与账号标识**：支持 PushPlus、WxPusher、Telegram、Server酱；推送标题与正文均带 `[aN]` 账号代号，成功默认静默，失败立即推送；重试缩短为 2 次 × 5 秒。
- **Server酱全版本兼容**：自动识别 Turbo `SCT...`、Server酱³ `sctp{uid}t...`、Server酱 Max `scx-{uid}-...` 三种 SendKey，并在加载配置时校验格式。
- **离线网页工具**：`tools/curl2accounts.html` 支持多行 curl 合并、字段校验、`defaults` 预填、导入已导出的 JSON 反向编辑单个账号、复制 Toast 提示、体积占 48 KB Secret 上限比例；`tools/usage.html` 提供完整图文步骤与 FAQ；两页均可通过 GitHub Pages 在线访问。
- **运行版本可见**：根目录 `VERSION` 文件作为版本号唯一来源，运行日志和 Job Summary 底部显示当前版本。

### 修复

- WxPusher 极简推送改走 `POST /api/send/message/simple-push`，修复正文含 `/` 时 URL 编码后返回 HTTP 400 的问题。
- 修复推送方式下拉框与 token 输入框在填入内容后不对齐的问题。
- 修复“复制 JSON”没有成功/失败提示的问题。

### 安全

- 运行日志不再打印 `wr_skey` 前缀；不输出 cookie、整份 JSON 或推送 token。
- `accounts.json`、`accounts*.json` 已加入 `.gitignore`，避免误提交。

### 文档

- `README.md` 增补多账号 JSON 字段说明、推送渠道与官方 API Key 获取步骤、旧版环境变量与 Docker 用法、更新日志与版本说明。
- `tools/usage.html` 增补默认推送、导入反向编辑、cookie 失效处理与隐私安全说明。
