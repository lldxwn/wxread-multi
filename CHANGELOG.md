# 更新日志

本项目的所有重要变更都记录在此文件。

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)：不兼容的配置或行为调整升主版本号，新增功能升次版本号，修复与文档更新升修订号。

## [1.1.5] - 2026-12-26

### 文档

- **补充 GitHub 单 Job 6 小时上限提示**：在 README、使用教程与配置生成器的 `read_num` / `daily_target` 设置处注明这是 GitHub 平台限制，给出换算（每轮约 30 秒，720 轮 = 6 小时），并提醒不要设置超过 6 小时的相关数据：建议 `read_num ≤ 650`（约 5 小时 25 分）、`daily_target ≤ 330` 分钟（5.5 小时），为 0~10 分钟随机启动延迟与依赖安装预留余量。
- 配置生成器在 defaults 或账号生效值超过建议上限时给出提醒（允许继续生成），并注明本地 / Docker 模式不受 GitHub 6 小时限制。

## [1.1.4] - 2026-12-26

### 修复

- **修复固定书籍读取返回空对象 `{}` 的问题**：签名编码改为与浏览器 `encodeURIComponent` 一致（保留字符集 `-_.!~*'()`），避免章节标题 `sm` 含半角括号、单引号、`!`、`*` 时 Python 比浏览器多编码导致签名 `s` 不匹配。此前所有 `read` 请求返回 `{}` 会被误判为固定书籍失效。
- **curl 请求体改用 `shlex` 解析**：章节标题含英文单引号并被 DevTools 转义为 `'\''` 时，正则会在该处截断导致 `ps/pc/pr` 等字段丢失；`shlex` 优先解析，正则仅作兜底。
- 固定书籍读取接口返回空对象时增加明确日志提示（请求字段与签名可能不一致）。

### 新增

- **固定书籍章节自动降级**：`pin_book=true` 时，非鉴权类读取失败连续 2 次后，自动降级为“仍固定 curl 中的书 `b` + 随机章节”，继续完成剩余轮次，并作为 `warning` 推送与记录；降级后仍连续失败 3 次才报错。`-2012/-2013` 等鉴权错误仍走刷新 Cookie 重试，不触发降级。

### 变更

- **移除自定义运行时长限制**：删除 `run` Job 的 `timeout-minutes: 180` 及代码中的 `MAX_ROUNDS = 240`，直接受 GitHub Actions 平台单 Job 上限约束（当前 6 小时）；平台调整上限时无需再改项目。
- **定时调整**：每天北京时间 03:07 → **02:07**（cron `7 18 * * *`）。
- README、使用教程同步固定书籍降级、无轮次上限与新版定时说明。

## [1.1.3] - 2026-12-25

### 变更

- **进一步精简汇总标题**：去掉“汇总”前缀，三类计数改用竖线分隔，如 `2失败|1提醒|4成功`、`7成功`（0 的类别省略），减少标题占位，降低通知卡片截断概率。

## [1.1.2] - 2026-12-25

### 变更

- **精简通知标题**：多账号单条标题改为 `[a1] 失败` / `[a1] 提醒` / `[a1] 成功`，汇总标题改为 `汇总 2失败 1提醒 4成功`（0 的类别省略），避免手机通知卡片截断；旧版单账号模式保留 `微信阅读-失败`。
- **通知正文可读性优化**：汇总正文改为 Markdown 富文本——顶部引用块显示计数，`---` 分隔线分组，按 ❌ 失败 → ⚠️ 提醒 → ✅ 成功 排列的 `###` 标题，账号用加粗行内代码列表项，多行详情保留换行；Telegram 使用纯文本版分隔线分组。单账号多行正文按段落分开。
- **渠道 Markdown 兼容**：PushPlus 请求改用 `template=markdown`，WxPusher 改用 `contentType=3`；Server酱沿用 Markdown 正文。
- 文档与教程更新通知标题、正文排版示例与版本号。

## [1.1.1] - 2026-12-25

### 修复

- 修复 `setup` Job 输出 JSON 数组形式的账号列表时被 GitHub 判定为可能包含 Secret 而丢弃（`Skip output 'accounts' since it may contain secret`），导致 `run` 矩阵 Job 被整体跳过、实际没有执行任何阅读任务的问题。现改为输出逗号分隔的账号列表，并在 `run` Job 的矩阵表达式中还原。
- `digest` Job 会核对本轮应运行的账号是否都上传了事件文件；缺失账号会补入失败事件、输出 `账号事件缺失` 错误并让工作流失败，不再静默显示“没有符合条件的事件”。
- 升级 `actions/upload-artifact@v7`、`actions/download-artifact@v8`，消除 Node.js 20 弃用警告。

## [1.1.0] - 2026-12-25

### 新增

- **顶层通知策略 `notify`**：支持 `mode`（`per_account` 逐条 / `digest` 合并一条 / `off` 关闭）、`levels`（`error` / `warning` / `success` 任意组合）、`accounts`（只通知指定账号，名单外账号照常运行）和单渠道 `notify.push`（未配置回退 `defaults.push`）。
- **合并推送（digest）**：workflow 新增 `digest` Job，各账号把事件写入临时 artifact，全部结束后按策略过滤并合并为一条推送；本地 `run_account.py --all` 同样支持直接汇总发送。
- **推送标题分级**：单账号标题区分 `[a1] 微信阅读-失败` / `[a1] 微信阅读-成功` / `[a1] 微信阅读-提醒`；汇总标题形如 `[汇总] 微信阅读-2 失败 / 1 提醒 / 4 成功`。
- **生成器通知策略面板**：`tools/curl2accounts.html` 新增 02 通知策略，支持模式、级别、账号名单和汇总渠道的编辑、校验、导入回填与反向编辑；`tools/usage.html` 新增「通知策略 notify」章节。

### 变更

- 每个账号每轮只产生一条结果事件：失败=`error`，API Key 失效降级=`warning`（不再重复算成功），正常完成或跳过=`success`；默认仍为 `per_account` + `error`/`warning`，不写 `notify` 时与 v1.0.0 行为一致。
- `push.py` 支持传入事件级别与自定义标题；各渠道按标题发送，Telegram 正文保持不变。
- `config.py` 新增 `parse_document` / `load_document_from_env` 等接口返回 `(accounts, notify)`，原 `parse_accounts` / `load_accounts_from_env` 保持兼容。

### 文档

- `README.md` 与 `tools/usage.html` 补充 `notify` 字段、常见组合、digest 延迟与单渠道限制、免费额度应对和排查步骤。
- 目录结构补充 `digest.py`；Docker 镜像同步包含该文件。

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
