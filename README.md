# wxread-multi 多账号版（GitHub Actions 矩阵并行）

[![version](https://img.shields.io/github/v/release/lldxwn/wxread-multi?label=version)](https://github.com/lldxwn/wxread-multi/releases) [![workflow](https://github.com/lldxwn/wxread-multi/actions/workflows/deploy.yml/badge.svg)](https://github.com/lldxwn/wxread-multi/actions/workflows/deploy.yml) [![Changelog](https://img.shields.io/badge/CHANGELOG-view-blue)](CHANGELOG.md)

基于 [findmover/wxread](https://github.com/findmover/wxread) 改造（仓库名 `wxread-multi`），在保留原单账号功能（本地 / Docker 环境变量模式）的基础上，新增**多账号集中配置 + 每个账号独立 Job 并行运行**。同时提供两个离线网页小工具，用来生成和配置多账号 JSON。

> 🔗 **在线使用**：配置生成器 <https://lldxwn.github.io/wxread-multi/tools/curl2accounts.html> ｜ 使用教程 <https://lldxwn.github.io/wxread-multi/tools/usage.html>（也可下载到本地离线使用，见下文）

> ⚠️ **风险提示**：本项目通过对微信读书网页接口的抓包与签名重放来增加阅读时长，属于非官方用法，可能违反用户协议，存在时长不计入、Cookie 失效或账号被风控的风险。请自行评估并承担使用后果，建议仅用于学习交流，并优先使用官方提供的阅读数据接口。

---

## 功能特性

- **多账号集中配置**：所有账号写在一份 JSON 里，存进单个 GitHub Secret `WXREAD_ACCOUNTS_JSON`；新增 / 删除账号只改这份 JSON，不用在 GitHub 页面逐个填 Secret。
- **defaults 继承**：`read_num`、`daily_target`、`pin_book`、`push` 可放在 `defaults` 共享，账号只写要覆盖的字段；`curl`、`api_key` 只能按账号配置。
- **每账号独立 Runner 并行**：workflow 通过 `setup` Job 读取 Secret 生成动态矩阵，每个账号一个 Job（独立虚拟机与出口 IP），`fail-fast: false` 保证一个账号失败不影响其他账号；定时触发时每个 Job 随机延迟 0~10 分钟启动，避免同一秒齐发。
- **失败推送带账号代号**：失败时推送内容带 `[a3]` 这样的代号；成功默认静默，只在 Actions 的 Job Summary 里记录结果；每个 Job 的日志与推送都做了脱敏，不会输出 Cookie、整份 JSON 或推送 Token。
- **可配置通知策略 `notify`**：顶层 `notify` 支持逐条推送 / 合并成 1 条 / 关闭，按事件级别（`error`、`warning`、`success`）和账号名单过滤，digest 模式可单独指定单渠道汇总推送。
- **今日时长智能补差**：配置官方 Skill API Key 后查询今日已读，只补差额，每 5 轮校准一次；未配置时沿用 `read_num` 固定次数逻辑（与旧版一致）。
- **固定书籍（可选）**：`pin_book: true` 时优先只读 curl 里的书和章节；解析不到 `b/c` 会报错。若章节连续读取失败 2 次（非鉴权类），自动降级为“仍读这本书 + 随机章节”并推送 warning；降级后仍连续失败 3 次才报错。
- **Cookie 自动续期**：沿用原版 `renewal` 逻辑，每个账号独立维护自己的 Cookie，互不污染。
- **本地小工具**：`tools/curl2accounts.html` 与 `tools/usage.html`，见下方专门介绍。

---

## 本地小工具（放在 `tools/` 目录）

两个页面都是**纯静态单文件 HTML**，不联网、不上传任何数据，也不依赖 Python / Node 环境；直接下载到本地，用浏览器打开即可。

| 文件 | 用途 |
| --- | --- |
| `tools/curl2accounts.html` | **curl → accounts.json 生成器**：把浏览器复制出来的多行 curl 自动合并为一行并完成 JSON 转义，按账号填写可选字段，实时预览并导出整份 JSON，同时显示体积占 GitHub 48 KB Secret 上限的比例；支持**导入已导出的 `accounts.json` 反向编辑**（逐账号修改 curl / 字段后重新导出） |
| `tools/usage.html` | **详细使用教程**：从抓包、设置 defaults、添加账号、导出，到写入 GitHub Secret 的完整图文步骤，以及字段规则、推送说明和常见问题 |

### 在线直接使用（已启用 GitHub Pages）

不用下载，直接在浏览器打开即可（建议收藏，手机上可“添加到主屏幕”）：

- **生成器**：<https://lldxwn.github.io/wxread-multi/tools/curl2accounts.html>
- **使用教程**：<https://lldxwn.github.io/wxread-multi/tools/usage.html>

> 说明：Pages 站点公开可访问，但两个页面都是纯前端、不联网，粘贴的 curl 只留在你自己的浏览器里，不会上传到 GitHub 或任何服务器。你可以把仓库 Fork 或克隆到自己名下另开一套，但 GitHub Pages 属于仓库设置、不会随代码一起复制，需要在自己的仓库 Settings → Pages 中重新启用。

### 本地离线使用

1. 把 `tools/` 目录下的两个文件保存到本地同一目录（必须同目录，生成器右上角的“使用教程”才能跳转）。
2. 用浏览器打开 `curl2accounts.html`（手机、电脑的布局均已适配）。
3. 按 `usage.html` 的步骤抓取每个账号的 curl，粘贴进生成器 → 点“加入 accounts” → 复制或下载 `accounts.json`。
4. 生成的 JSON 直接写入 GitHub Secret `WXREAD_ACCOUNTS_JSON`。
5. 后续需要修改（例如某个账号 cookie 过期）：打开生成器 → 点右上角 **导入 JSON** 选择之前下载的 `accounts.json` → 在“生成结果”下方点击账号代号 → 替换该账号的 curl 或修改其他字段 → 点 **保存修改** → 逐个切换其他账号编辑 → 重新复制或下载 JSON 更新 Secret。详细步骤见 [`tools/usage.html`](tools/usage.html)。

> 网页里已经预填了推荐默认值：`read_num = 120`（约 1 小时）、`pin_book = false`，其余字段不设。工具会校验 curl 是否属于 `weread.qq.com/web/book/read`、账号代号格式、推送参数是否完整等。
>
> 🔒 **隐私**：curl 里包含 `wr_vid`、`wr_skey` 等登录凭证，页面只在本机浏览器内处理，不会发往任何服务器；但不要把含真实 curl 的截图、文件或 `accounts.json` 发到公开渠道。

---

## 可选配置获取指南（推送通知 / 官方 API Key）

下面这些是**可选配置**，不配也能运行；需要时按步骤拿 Token / Key 即可。

### 1. 推送通知配置（可选）

多账号模式下默认**成功静默、失败立即推送**；推哪些消息、哪些账号、是否合并成一条由顶层 `notify` 控制（见下文「通知策略 `notify`」）。失败消息的标题和正文都会带 `[a1]` 这样的账号代号（如标题 `[a1] 失败`）。不配推送不影响阅读任务，只是失败时只能自己去 Actions 页面看红叉。支持 4 种渠道，填在账号或 `defaults` 的 `push` 对象里：

| `method` | `token` 填什么 | `chat_id` | 获取地址 / 说明 |
| --- | --- | --- | --- |
| `pushplus` | PushPlus 的 token | 不需要 | <https://www.pushplus.plus/uc.html>（微信扫码登录 → 「一对一推送」页面里的 token） |
| `wxpusher` | WxPusher 的 appToken 或 SPT | 不需要 | <https://wxpusher.zjiecode.com/docs/#/?id=获取spt>（文档里有“获取 SPT”步骤；也可以在 <https://wxpusher.zjiecode.com/admin/> 建应用后拿 appToken） |
| `telegram` | Bot Token（BotFather 给的） | **必填**，目标会话 / 群的 chat_id | 机器人创建与 chat_id 获取：<https://www.nodeseek.com/post-22475-1> |
| `serverchan` | Server酱 SendKey（`SCT` 开头 Turbo、`scx-` 开头 Max，或 `sctp{uid}t...` 开头旧 Server酱³，自动识别） | 不需要 | Turbo（推微信）：<https://sct.ftqq.com/sendkey>；Max（推 App）：<https://max.ft07.com>；旧 Server酱³（`sctp`）已公告 2027 Q1 停运 |
| `none` | — | — | 显式关闭该账号推送（不继承 `defaults.push`） |

JSON 写法（`push` 是对象）：

| 渠道 | 写法 |
| --- | --- |
| pushplus | `{ "method": "pushplus", "token": "xxxxxxxx" }` |
| wxpusher | `{ "method": "wxpusher", "token": "AT_xxxxxxxx" }` |
| telegram | `{ "method": "telegram", "token": "123456:ABC-DEF...", "chat_id": "-1001234567890" }` |
| serverchan | `{ "method": "serverchan", "token": "SCTxxxxxxxx" }`、`{ "method": "serverchan", "token": "scx-1024-xxxxxxxxxxxxxxxxxxxxxxxx" }` 或 `{ "method": "serverchan", "token": "sctp1txxxxxxxx" }` |
| 不推送 | `{ "method": "none" }` |

最省事的配法：在 `defaults.push` 里放一个渠道，所有账号共用，失败消息中的 `[aN]` 帮你区分是哪个号：

```json
"defaults": {
  "push": { "method": "pushplus", "token": "你的 PushPlus token" }
}
```

如果渠道免费额度有限（例如 Server酱每天 5 条），再在顶层加 `notify` 合并整轮结果：

```json
"notify": {
  "mode": "digest",
  "levels": ["error", "warning"]
}
```

注意：

- 推送**触发时机**：默认（`notify` 未配置）在账号失败（curl 失效、配置错误、连续失败等）时立即推送；`api_key` 失效降级时推一条 ⚠️ 提醒；成功默认不推送。可配 `notify.levels` / `notify.accounts` / `notify.mode` 调整，见「通知策略 `notify`」。
- 想**验证推送是否通**：临时把某个账号的 `curl` 改坏（如删掉末尾一个字符）手动触发一次，收到 `[aX]` 失败消息后改回即可。
- **Server酱三种 SendKey**：`SCT` 开头是 Server酱 Turbo，消息推到微信服务号；`scx-{uid}-...` 开头是 Server酱 Max，消息推到 SCMax App（需安装 App 并登录）；`sctp{uid}t...` 开头是旧 Server酱³，也推到 App，但官方已公告 2027 Q1 停运，建议改用 `SCT` 或 `scx-`。三种 Key 的账号体系相互独立、不能混用，脚本按前缀自动选择接口（`sctapi.ftqq.com`、`{uid}.max.ft07.com`、`{uid}.push.ft07.com`）。`scx-` Key 区分大小写，请原样粘贴。Turbo 免费版每天 5 条（失败请求也计数），想在微信里直接接收用 `SCT`；想用独立 App 接收用 `scx-`（额度以 Max 控制台为准）。7 个账号同时失败可能超过 5 条，可把 `notify.mode` 设为 `digest` 合并成 1 条，或改用 WxPusher / Telegram 等渠道。
- 推送标题和正文都会带账号代号（标题按事件类型为 `[a1] 失败`、`[a1] 提醒`、`[a1] 成功`，正文以 `[a1] ...` 开头；PushPlus / Server酱 / WxPusher 摘要均生效）；合并推送标题为 `2失败|1提醒|4成功`，正文按 ❌ 失败 → ⚠️ 提醒 → ✅ 成功 分组，用引用块、`---` 分隔线、`###` 标题、列表与加粗账号代号排版，多行详情保留换行。Server酱 / PushPlus / WxPusher 使用 Markdown 渲染，Telegram 使用纯文本分隔线。
- 配置错误在**加载 JSON 时**就会被拦下（method 不支持、缺 token、telegram 缺 `chat_id`、Server酱 Key 前缀格式不对），记 warning 且该账号不发任何推送请求，不会等到运行时才报错。
- 旧版单账号模式（本地 / Docker）的对应关系：`PUSH_METHOD` ↔ `method`，`PUSHPLUS_TOKEN` / `WXPUSHER_SPT` / `TELEGRAM_BOT_TOKEN`（加 `TELEGRAM_CHAT_ID`）/ `SERVERCHAN_SPT` ↔ `token`（及 `chat_id`）。

### 2. 官方 Skill API Key（可选，用于“今日目标时长”）

- **获取方式**：微信读书 App「我 → 设置 → 微信读书 Skill」，或打开 <https://weread.qq.com/r/weread-skills>，生成后形如 `wrk-xxxx`。
- **每个账号一个 Key**，只能填在账号节点（`accounts.a1.api_key`），**不要放 `defaults`**（放了会被忽略并记 warning）。
- 只配 `api_key` 不配 `daily_target` 不会改变行为；要按“今日累计时长补差”必须同时给该账号设 `daily_target > 0`。
- 官方接口只提供阅读数据查询，**不提供上报阅读时长**，刷时长仍靠 curl 里的 Cookie。
- 有效期与失效降级规则见下文「字段与继承规则」。

### 3. 原版视频教程

原项目的抓包 / Action 配置演示（单账号版；多账号只是把多条 curl 写进同一份 JSON，抓包和 Secret 思路相同）：<https://www.bilibili.com/video/BV1kJ6gY3En3/>

---

## 多账号快速开始（GitHub Actions）

### 0. 前提

- 仓库已替换为本改造版本并推送到 GitHub。
- 仓库设为 **Public**：公开仓库的标准 GitHub-hosted Runner 不计分钟费，7 个账号每天各跑 1 小时也能 0 成本运行；私有仓库免费额度仅 2,000 分钟/月，需要付费或自建 Runner。
- 每个账号各自有一条有效的 `read` 接口 curl（建议各账号用独立浏览器配置/设备抓包，`pin_book: true` 时在目标书籍页面抓包）。
- 可选：一个推送渠道的 Token（PushPlus / WxPusher / Telegram / Server酱），用于接收失败提醒；申请方法见上一节「可选配置获取指南」。

### 1. 抓包（获取每个账号的 curl）

对每个账号分别操作：

1. 用该账号登录 [微信读书网页版](https://weread.qq.com/)，搜索并打开一本书（原教程以《三体》为例；若要 `pin_book: true`，就打开你想固定的那本书）。
2. 按 `F12` 打开开发者工具 → **Network** → 过滤 `read`。
3. 在阅读页点「下一页」触发请求，找到 `POST https://weread.qq.com/web/book/read`；点开看 **Response**，应返回类似 `{"succ": 1, "synckey": 564589834}`（有 `succ: 1` 和 `synckey` 说明请求有效）。
4. 右键该请求 → **Copy** → **Copy as cURL (bash)**（必须是 bash；cmd / PowerShell 格式脚本识别不了）。
5. 把多行内容原样粘贴到生成器的 curl 输入框，不需要手动处理换行和引号转义。

更详细的抓包说明和截图式步骤见 [`tools/usage.html`](tools/usage.html)。

### 2. 生成 `accounts.json`

用浏览器打开 `tools/curl2accounts.html`：

1. 在页面最上方 **01 默认配置 defaults** 中确认默认值（已预填 `read_num=120`、`pin_book=false`）。
2. 在 **02 通知策略 notify** 中按需设置推送模式、级别、账号范围和汇总渠道；不改则默认逐条推送 `error` + `warning`、全部账号参与。
3. 在 **03 添加账号** 中填账号代号（如 `a1`）、粘贴 curl，按需覆盖 `read_num`、`daily_target`、`pin_book`、`api_key`、`push`。
4. 点 **加入 accounts**，代号自动顺延到下一个账号。
5. 全部添加后，在右侧 **04 生成结果** 点 **复制 JSON** 或 **下载 accounts.json**。页面顶部会显示账号数与体积占 48 KB 的比例。
6. 后续新增或修改账号可直接在页面继续操作；要修改已导出的配置，点右上角 **导入 JSON** 导入之前的 `accounts.json`，再点击账号代号逐项编辑即可，导入不会丢失其他账号的配置，`notify` 也会一并回填。

JSON 结构与示例（除 `curl` 外全部可选）：

```json
{
  "defaults": {
    "read_num": 120,
    "pin_book": false,
    "push": { "method": "wxpusher", "token": "AT_xxxxxxxx" }
  },
  "notify": {
    "mode": "per_account",
    "levels": ["error", "warning"],
    "accounts": ["a1", "a2"]
  },
  "accounts": {
    "a1": {
      "curl": "curl 'https://weread.qq.com/web/book/read' -H '...' --data-raw '{...}'"
    },
    "a2": {
      "curl": "curl '...'",
      "read_num": 120,
      "daily_target": 60,
      "pin_book": true,
      "api_key": "wrk-xxxxxxxx",
      "push": { "method": "telegram", "token": "123456:AAA", "chat_id": "12345678" }
    },
    "a3": {
      "curl": "curl '...'",
      "push": { "method": "none" }
    }
  }
}
```

> `accounts.json` 含登录凭证，**不要提交到仓库**（`.gitignore` 已加入 `accounts.json`），本地留一份作为唯一真源。

### 3. 字段与继承规则

**继承顺序**：`账号字段 → defaults → 脚本内置默认值`。

| 字段 | 必填 | 可放 defaults | 内置默认 | 说明 |
| --- | --- | --- | --- | --- |
| `curl` | **是** | 否 | 无 | 该账号的 `read` 请求。缺失 / 解析不到 cookie 时，仅该账号失败并告警，其他账号照常运行 |
| `read_num` | 否 | 是 | `40` | 固定轮数，每轮约 30 秒（120 ≈ 60 分钟）；受 GitHub 单 Job 6 小时限制，建议不超过 `650` |
| `daily_target` | 否 | 是 | `0` | 今日目标分钟数；`0` / 缺省 = 不启用；受 GitHub 单 Job 6 小时限制，建议不超过 `330` |
| `pin_book` | 否 | 是 | `false` | `true` = 只读 curl 里的书；`false` = 原随机书籍/章节逻辑 |
| `api_key` | 否 | **否** | `""` | 官方 Skill API Key（`wrk-` 开头），仅账号级；误放 defaults 会被忽略并警告 |
| `push` | 否 | 是 | 不推送 | 推送对象 `{ method, token, chat_id? }`；`{"method":"none"}` 显式关闭该账号推送 |
| `notify` | 否 | —（顶层） | 逐条 `error`+`warning` | 通知策略对象，与 `defaults` / `accounts` 同级，控制哪些结果、哪些账号、是否合并推送；见下方说明 |

**容错规则**：

- 除 `curl` 外的数字/布尔字段缺失、为空串、为 `null` 或非法值时，按顺序继续向下一级取值并记 warning，不会让程序崩掉。
- `push` 不写 / `null` / 空串 / `{}` → 继承 `defaults.push`；`{"method":"none"}` → 完全不推送且不继承；配置错误（method 不支持、缺 token、telegram 缺 `chat_id`）→ **在加载配置时就判为无效**，记 warning，该账号本次不发送任何推送。
- 未知字段（如拼错的 `readnum`）、`defaults.api_key` 会记 warning 并忽略。
- `accounts` 的 key 仅允许 1~20 位字母、数字、下划线（如 `a1`、`user_2`），它会出现在 Actions 的 Job 名和推送里，**不要用微信昵称**。

**通知策略 `notify`（顶层可选）**

`notify` 与 `defaults`、`accounts` 同级；不写时默认 `mode=per_account`、`levels=["error","warning"]`、全部账号，行为与 v1.0.0 一致。它只决定“推什么、怎么合并”，从哪个渠道发仍由 `push` 决定，支持全部四种渠道。

```json
"notify": {
  "mode": "digest",
  "levels": ["error", "warning", "success"],
  "accounts": ["a1", "a2"],
  "push": { "method": "wxpusher", "token": "AT_xxxxxxxx" }
}
```

| 字段 | 可选值 | 默认 | 说明 |
| --- | --- | --- | --- |
| `mode` | `per_account` / `digest` / `off` | `per_account` | 逐条推送 / 等本轮所有账号结束后合并成 1 条 / 完全不推送（仍写 Actions Summary） |
| `levels` | `error`、`warning`、`success` 的任意数组（可为空数组） | `["error","warning"]` | 每账号每轮只产生 1 条事件：失败=`error`；API Key 失效降级=`warning`（不再重复算成功）；正常完成或今日已达标跳过=`success` |
| `accounts` | 账号代号数组 | 不写 = 全部 | 只有这些账号的结果进入通知；**名单外账号照常运行、照常写日志和 Summary，只是不发通知**；空数组 = 不通知任何账号 |
| `push` | 单个 push 对象 | 回退 `defaults.push` | 仅 `digest` 使用；只支持单个渠道，不支持同时推送多个渠道 |

- `per_account`：推送仍在每个账号自己的 Job 内发出，失败可立即收到；账号级 `push` > `defaults.push` 的继承规则不变。
- `digest`：每个账号把自己的事件写入 artifact，等所有矩阵 Job 结束后由新增的 `digest` Job 汇总，按 `notify.accounts` 和 `notify.levels` 过滤后合并成一条，通过 `notify.push`（未配则 `defaults.push`）发送；账号级 `push` 在 digest 模式下不参与。因为要等所有账号跑完（含随机延迟和 1 小时阅读），提醒会延迟到整轮结束。标题保持紧凑（如 `2失败|1提醒|4成功`，0 的类别省略），正文顶部用引用块显示计数，下面按失败、提醒、成功分组并在组间加 `---` 分隔线；每个账号一条列表项，多行详情保留换行。
- `off`：完全不推送，只写 Actions 日志与 Summary。
- 配置错误（mode/levels 非法、push 缺 token 等）在加载 JSON 时记 warning 并按默认值或“不推送”处理；汇总模式无可用渠道时只记日志，不影响阅读与退出码。

> ⚠️ **GitHub 平台单 Job 最长 6 小时，请勿把轮次 / 时长设得超过 6 小时**：每个账号对应一个独立的 Job，各自受 GitHub Actions 托管 Runner 的 **6 小时硬上限**约束（这是平台限制，项目没有另设更短的限制）。每轮约 30 秒，**720 轮 = 6 小时**；定时触发时每个 Job 还会先随机等待 0~10 分钟，再加上检出代码、安装依赖等准备时间，实际可阅读时间不足 6 小时。因此建议 `read_num` **不超过 650**（约 5 小时 25 分）、`daily_target` **不超过 330 分钟**（5.5 小时），给启动延迟和准备步骤留出约 30 分钟余量。设置更大不会让脚本报错，但 Job 跑到 6 小时会被平台强制终止，未完成的轮次不会执行、也不会自动续跑；`digest` 模式下该账号还会被补记为“账号事件缺失”。GitHub 以后若调整平台上限，项目会自动跟随，无需改代码。

**`read_num` / `daily_target` / `api_key` 的运行规则**（与原项目语义一致）：

| 配置组合 | 实际行为 |
| --- | --- |
| `daily_target` 未设或为 `0` | 不看 `api_key`，按 `read_num` 轮执行；没有“时长封顶”，`read_num` 设多少就跑多少（代码不设轮次上限，实际受 GitHub 单 Job 6 小时硬上限约束） |
| `daily_target > 0` 且该账号有 `api_key` | 查询今日已读，只补差额；每 5 轮重新校准，达标提前结束；此时 `read_num` 不参与；代码不设轮次上限，受 GitHub 单 Job 6 小时硬上限约束 |
| `daily_target > 0`、有 `api_key`，但查询失败（Key 失效/过期/网络异常） | 记 warning 并发一条提醒推送，**本次降级为按 `read_num` 固定轮数继续阅读**，不再校准、不判断目标是否达标；其余账号不受影响 |
| `daily_target > 0` 但没有 `api_key` | 记 warning，回退为 `read_num` 固定轮数，目标不生效 |
| 只配 `api_key`，`daily_target` 为 0 | 不查询官方接口，行为与不配 `api_key` 完全一致 |
| 三个都不配 | 使用内置默认 `read_num=40`（约 20 分钟），不推送 |

**关于 `api_key` 有效期**：官方未规定固定到期时间，通常长期有效；但修改微信密码、触发安全保护、在设置页重置 Key / 撤销授权、或平台基于安全原因暂停时会失效。失效后，脚本在启动查询今日时长失败时会**降级按 `read_num` 执行本次阅读**，并推送一条带账号代号的 ⚠️ 提醒（日志里也会出现 warning），阅读不会中断；重新获取 Key 后替换 JSON 中对应账号的 `api_key` 即可恢复正常的目标补差逻辑。想靠 `daily_target` 精确控制时长，`api_key` 必须配置，否则目标不会生效。

**`pin_book` 说明**：默认 `false` 走原随机书籍/章节逻辑；设为 `true` 后每次请求使用该账号 curl 里的 `b`、`c` 等字段。若 curl 解析不到 `b/c`，启动即报错推送。**章节降级**：固定书籍读取时，非鉴权类失败（如返回空对象）连续 2 次仍失败，会自动降级为“仍固定 curl 里的书 `b` + 随机章节”，继续完成剩余轮次并推送一条 `warning`；`-2012/-2013` 鉴权错误仍走刷新 Cookie 重试，不触发降级；降级后仍连续失败 3 次才报错。多账号建议每个号都设为 `true` 并各自绑定真实在读的书，避免所有账号都读同一本书。

### 4. 写入 GitHub Secret

**网页方式**：仓库 → **Settings → Secrets and variables → Actions → Repository secrets → New repository secret**

- Name：`WXREAD_ACCOUNTS_JSON`
- Secret：粘贴整份 `accounts.json` 内容

**命令行方式**（避免粘贴出错）：

```bash
gh secret set WXREAD_ACCOUNTS_JSON --repo <owner>/<repo> < accounts.json
```

注意：

- Secret 保存后**无法回看**，只能整体覆盖更新；本地 `accounts.json` 请妥善保存。
- 多账号版只读取 `WXREAD_ACCOUNTS_JSON`。旧版的单账号 Secrets（`WXREAD_CURL_BASH`、`WEREAD_API_KEY`、`PUSH_METHOD`、各推送 Token）与 Variables（`READ_NUM`、`DAILY_TARGET_MINUTES`、`PIN_BOOK`）不再被 workflow 使用，可以删除，避免以后混淆。
- 体积上限：单条 Secret 为 48 KB。实测每个账号约 2.8 KB（主要来自 curl 中的 `x-wrpa-0` 和 cookie，**这两项不能删**），7 个账号约 20 KB、10 个约 29 KB、14 个约 40 KB，大约 15~16 个会接近上限；超过时可按实际情况减少无关请求头，或把 JSON 拆成 `WXREAD_ACCOUNTS_JSON_1`、`_2` 两个 Secret 并在 setup 阶段合并（需要自行扩展 workflow）。

### 5. 启用 workflow 并验证

1. Fork 或首次推送后，打开仓库 **Actions** 页面，启用 `wxread-multi` workflow（fork 仓库的定时任务默认不会自动启用；若出现提示，点 “I understand my workflows, go ahead and enable them”）。
2. 点 **Run workflow**，在 `account` 输入框填 `a1` 只跑一个账号验证（填 `all` 或留空 = 全部账号）。
3. 检查：
   - 日志里只出现账号代号，不应出现 Cookie / 整份 JSON / 推送 Token；
   - 运行结束后 Actions 的 Job Summary 会显示每个账号的成功 / 失败摘要；
   - 微信读书里对应账号阅读时长增加；
   - 故意配错一个账号（如删除 curl）时，该账号失败并推送 `[aX] ...`，其余账号照常完成。
4. 验证通过后等待每天定时运行。手动在 Actions 页面点 **Re-run jobs** 也可以单独补跑某个账号。

### 6. 运行机制与限制

- **定时**：每天北京时间 02:07（workflow 里是 UTC `7 18 * * *`）；GitHub 定时触发在高峰期可能有几分钟到几十分钟延迟，属于正常现象。需要改时间时改 `.github/workflows/deploy.yml` 里的 cron（UTC = 北京时间 − 8 小时）。
- **矩阵**：`setup` Job 用 Python 读取 Secret，校验 JSON 与账号代号，输出带引号、逗号分隔的账号列表与 `notify_mode`（全程不打印 Secret）；`run` Job 用 `fromJSON(format('[{0}]', ...))` 还原为数组生成矩阵，每个账号一个独立 Job。账号列表输出不带 `[` `]`，是因为 GitHub 会把含方括号的 Job output 判定为可能包含 Secret 并丢弃，导致整个矩阵被静默跳过。
- **启动错峰**：定时触发时每个 Job 会在执行前随机 `sleep 0~600` 秒（`START_JITTER_SECONDS`），避免同一秒一起请求；手动触发不延迟。
- **超时与失败隔离**：`fail-fast: false`，单账号失败不影响其他账号；项目**不设置**自定义 `timeout-minutes` 与代码轮次上限，直接使用 GitHub 平台默认上限（**当前单 Job 最长 6 小时**）。达到上限的 Job 会被平台强制终止，未完成轮次不会自动续跑；GitHub 以后调整平台上限时项目会自动跟随，无需改代码。据此换算：**720 轮 = 6 小时**（每轮约 30 秒），请勿将 `read_num` / `daily_target` 设到超过 6 小时，建议 `read_num ≤ 650`、`daily_target ≤ 330` 分钟，为 0~10 分钟随机启动延迟与依赖安装预留余量。
- **并发**：`concurrency` 使用 workflow 名分组且 `cancel-in-progress: false`，重叠触发会排队而不是互相取消。GitHub Free 账户最多同时运行 20 个 Job、单次 workflow 最多 256 个矩阵 Job，所以 7 个账号完全无压力。
- **推送策略**：默认**成功静默，失败立即推送**（标题和正文都带 `[aN]` 前缀与错误原因）；推哪些级别 / 账号、逐条还是合并由 `notify` 控制（见「通知策略 `notify`」）。推送重试已缩短为 2 次、间隔 5 秒，不会像原版（5 次 × 180~360 秒）那样把 Job 拖到超时；推送失败本身不影响任务退出码。
- **汇总 Job**：仅当 `notify.mode=digest` 时运行。各账号把事件写入 `notify-events/<账号>.json` 并上传临时 artifact（保留 1 天），`digest` Job 下载全部事件、过滤后用 `digest.py` 发送一条汇总；`per_account` / `off` 模式下该 Job 自动跳过。若某个应运行的账号没有上传事件，`digest` 会为该账号补一条失败事件、输出 `账号事件缺失` 错误并将工作流标记为失败，避免“任务没跑却显示成功”。
- **推送配置**：`push.method` 支持 `pushplus`、`wxpusher`、`telegram`、`serverchan`、`none`。
  - `pushplus` / `wxpusher` / `serverchan`：填 `token`（PushPlus token / WxPusher appToken 或 SPT / Server酱 SendKey，Server酱兼容 `SCT`、`scx-` 和 `sctp{uid}t...`）。
  - `telegram`：额外填 `chat_id`。
  - 所有账号可共用 `defaults.push` 一个渠道，失败消息里的 `[aN]` 用于区分账号；某个账号想不接收推送就写 `{"method":"none"}`。
- **Keepalive**：保留 `keepalive` Job，防止公开仓库 60 天无活动导致定时任务被禁用。
- **账号数量参考**：7 个左右最舒服；Secret 容量约 15~16 个；超过后需拆分 Secret 并接受多批排队。数量越多，风控关联与 Cookie 维护成本越高。

### 7. 目录结构

```text
.
├── config.py        # 配置模型：多账号 JSON 解析、defaults 继承、旧版环境变量加载
├── VERSION          # 项目版本号（唯一来源）
├── version.py       # 版本号读取
├── CHANGELOG.md     # 更新日志
├── reader.py        # 阅读核心：签名、请求、synckey 修复、时长补差
├── runner.py        # 单账号执行编排：日志、通知策略、GitHub Step Summary
├── digest.py        # digest 模式汇总通知：收集事件、过滤、单条推送
├── run_account.py   # 多账号 CLI 入口（Actions 每个 Job 调用一个账号）
├── main.py          # 旧版单账号入口（本地 / Docker 环境变量模式）
├── push.py          # 推送（按账号配置创建 notifier，短重试）
├── readdata.py      # 官方阅读统计接口查询
├── log_utils.py     # 日志与进度输出
├── scheduler.py     # 本地定时调度（旧版 Docker 使用）
├── tools/
│   ├── curl2accounts.html   # curl → accounts.json 生成器
│   └── usage.html           # 工具使用教程 / 多账号配置说明
├── .github/workflows/
│   ├── deploy.yml           # 多账号矩阵 workflow
│   └── docker-publish.yml   # 镜像构建（原样保留）
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

---

## 本地与 Docker：旧版单账号模式（继续兼容）

原有单账号环境变量方式全部保留，适用于本地电脑 / 自己服务器 / Docker 部署；多账号请用上面的 GitHub Actions 方式。

### 环境变量一览（旧版单账号）

| 变量 | 填什么 | 必填 | 说明与获取方式 |
| --- | --- | --- | --- |
| `WXREAD_CURL_BASH` | `read` 接口的 curl | **是** | 抓包方法同上文「1. 抓包」；Docker 中用 `\|` 多行写法原样粘贴 |
| `READ_NUM` | 阅读次数（每轮约 30 秒） | 否 | 默认 40（约 20 分钟）；未启用目标时长时按它执行 |
| `WEREAD_API_KEY` | `wrk-` 开头的 Key | 否 | 官方 Skill Key；获取见「可选配置获取指南」，需配合 `DAILY_TARGET_MINUTES` |
| `DAILY_TARGET_MINUTES` | 分钟数 | 否 | `0` = 不启用；大于 0 时按今日累计时长补差 |
| `PIN_BOOK` | `0` / `1` | 否 | `0` = 随机书籍（默认）；`1` = 只读 curl 里的书 |
| `PUSH_METHOD` | `pushplus` / `wxpusher` / `telegram` / `serverchan` | 否 | 不填 = 不推送；**需要推送时此项必填** |
| `PUSHPLUS_TOKEN` | PushPlus token | 按渠道 | `PUSH_METHOD=pushplus` 时必填，获取地址见上文 |
| `WXPUSHER_SPT` | WxPusher SPT | 按渠道 | `PUSH_METHOD=wxpusher` 时必填 |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | Bot Token / 会话或群 id | 按渠道 | `PUSH_METHOD=telegram` 时必填 |
| `SERVERCHAN_SPT` | Server酱 SendKey | 按渠道 | `PUSH_METHOD=serverchan` 时必填 |
| `CRON_SCHEDULE` | Cron 表达式 | 否 | 默认 `0 1 * * *`（每天 01:00，容器时区 `Asia/Shanghai`） |

> 说明：表格中的 6 小时上限、`read_num ≤ 650` / `daily_target ≤ 330` 是针对 **GitHub Actions 托管 Runner** 的。本地 / 自己服务器 / Docker 部署不受 GitHub 平台 6 小时限制，按机器实际运行时长填写即可。

### 方式 A：Docker（服务器）

**步骤 1：创建 `docker-compose.yml`**（仓库根目录已附完整模板，可直接修改使用）

```yaml
services:
  wxread:
    image: ghcr.io/lldxwn/wxread-multi:latest
    container_name: wxread-multi
    restart: unless-stopped

    environment:
      TZ: "Asia/Shanghai"

      # 阅读次数（每次 30 秒），默认 40 为 20 分钟
      READ_NUM: 40

      # 官方 Skill API Key（可选）；配合 DAILY_TARGET_MINUTES 使用
      WEREAD_API_KEY: ""
      # 今日目标阅读时长（分钟），0=不启用
      DAILY_TARGET_MINUTES: 0
      # 只读抓包里的书：0=随机（默认），1=只读 curl 里的书
      PIN_BOOK: 0

      # 微信读书 curl bash 命令（必需）
      # 使用 | 表示多行字符串，下一行开始粘贴完整的 curl 命令
      WXREAD_CURL_BASH: |
        curl 'https://weread.qq.com/web/book/read' \
        -H 'accept: application/json, text/plain, */*' \
        .....（这里粘贴从浏览器复制的完整 curl）
      
      # 定时任务时间（Cron 表达式）
      CRON_SCHEDULE: "0 1 * * *"

      # 可选配置：推送方式 (pushplus/wxpusher/telegram/serverchan)
      PUSH_METHOD: ""
      PUSHPLUS_TOKEN: ""
      TELEGRAM_BOT_TOKEN: ""
      TELEGRAM_CHAT_ID: ""
      WXPUSHER_SPT: ""
      SERVERCHAN_SPT: ""
```

`CRON_SCHEDULE` 常用写法：

- `0 1 * * *`：每天凌晨 1 点（默认）
- `0 */6 * * *`：每 6 小时
- `30 8 * * *`：每天早上 8:30
- `0 12 * * *`：每天中午 12 点

**步骤 2：启动容器**

```bash
docker-compose up -d
```

**步骤 3：查看日志与测试**

```bash
# 查看日志
docker-compose logs -f

# 测试运行一次
docker-compose exec wxread python /app/main.py
```

Docker 说明：

- 镜像地址 `ghcr.io/lldxwn/wxread-multi:latest`，由仓库的 `Build and Push Docker Image` workflow 自动构建，支持 `linux/amd64` 和 `linux/arm64`；推送到 `main` 分支后自动更新。
- `.env.example` 里每一项都有注释，可复制为 `.env` 对照填写。
- 想用 Docker 跑多账号：挂载 `accounts.json`，并把启动命令覆盖为 `python run_account.py --accounts-file /app/accounts.json --all`（本地顺序执行，不是并行）。
- Dockerfile 已包含 `reader.py`、`runner.py`、`run_account.py` 等新模块，并移除了镜像里之前未启用、且缺少 cron 依赖的 cron 配置文件写入。

### 方式 B：本地直接运行

1. 安装依赖：`pip install requests`（本地单次运行只需它；若用 `scheduler.py` 定时调度还需要 `pip install apscheduler`。Docker 镜像中已装好）。
2. 复制 `.env.example` 为 `.env` 并填写，或直接修改 `config.py` 里的 `headers` / `cookies` / `data`（原项目用法，仍然支持）。
3. 运行：

```bash
python main.py
```

本地定期执行可用系统 cron，例如 `0 1 * * * cd /path/to/wxread && python main.py`（等价于容器里的 `CRON_SCHEDULE`）。

### 本地跑多账号（不经过 GitHub Actions）

```bash
# 查看账号代号
python run_account.py --accounts-file accounts.json --list

# 只跑一个账号
python run_account.py --accounts-file accounts.json --account a1

# 依次跑全部账号（单个失败不中断，最后有失败则退出码为 1）
python run_account.py --accounts-file accounts.json --all
```

> 注意：本地 `--all` 是**顺序执行**，每个账号完整跑完再跑下一个；只有 GitHub Actions 的矩阵模式才是并行。`--jitter N` 可在启动前随机等待 0~N 秒。旧版单账号模式下仍保留“成功也会推送”（与原项目一致）；多账号模式由 `notify` 控制（默认成功静默、失败推送）。本地运行 `notify.mode=digest` 时，会在全部选中账号结束后由同一进程直接发送汇总；Actions 中则由独立的 `digest` Job 发送。

---

## 使用建议（沿用原项目经验）

- **只签到不刷时长**：如果只是完成阅读挑战赛的“保持天数”，可把 `read_num` 调小（如 `2`，约 1 分钟），没必要跑满 1 小时；多账号时也更省时间、少暴露。
- **阅读时长没有增加 / 增加不对等**：建议开启 `pin_book: true`（原项目 `PIN_BOOK=1`），保留 curl 中原始的 `data` 字段，用真实在读书目测试；原项目经验是默认《三体》最稳，其他书需自行验证是否计入。
- **Cookie 失效判断**：返回 `-2012` / `-2013` 属于登录态过期，需要重新抓包替换该账号的 `curl`；`renewal` 续期只能延寿，不能救活已失效的登录态。
- **GitHub Actions 部署**：公开仓库才不计分钟费；Fork 或首次推送后必须到 Actions 页面手动启用一次 workflow（否则定时任务不会跑）；每次修改 `accounts.json` 都要重新写入 Secret 才会生效。
- **推送**：原项目曾反馈 PushPlus 偶发失败（疑似 Action 环境问题），所以保留重试机制；已缩短为 2 次 × 5 秒，不会拖垮 Job。多账号建议直接共用 `defaults.push` 一个渠道。
- **多账号风控**：各账号尽量用不同设备 / 浏览器 profile 抓包，`pin_book` 绑定各自真实在读的书，不要让所有号都读同一本书、用同一个 UA。

---

## 常见问题

- **setup 失败：缺少 Secret / JSON 非法 / 账号不存在**
  按错误提示检查 `WXREAD_ACCOUNTS_JSON` 是否已保存、是否为合法 JSON、手动输入 `account` 是否存在于 `accounts` 的 key 中。提示中不会输出 Secret 内容。
- **某个账号失败会拖累其他账号吗？**
  不会。矩阵设置 `fail-fast: false`，各账号是独立 Job，失败只影响该账号自己的 Job 状态与推送；Job Summary 会列出各账号结果。
- **提示 `curl 中未解析到 cookie` 或运行时报 `-2012` / `-2013`**
  说明 curl 复制不完整或登录态已失效。重新登录该账号网页版 → 抓取新的 `read` curl → 用生成器右上角 **导入 JSON** 导入之前的 `accounts.json` → 点击该账号代号 → 用新 curl 替换旧 curl 并 **保存修改** → 重新复制 / 下载 JSON → 更新 GitHub Secret。其他账号的配置不受影响。
- **`daily_target` 配了，但阅读时长没有按目标停**
  先看是否有“已降级为按 read_num 执行”的 ⚠️ 推送或日志 warning：这通常说明该账号的 `api_key` 已失效，本次只按 `read_num` 跑了（不会中途校准）；重新获取 Key 并更新 JSON 即可恢复。若从未配置 `api_key`，则按原项目语义只按 `read_num` 执行。
- **配置了 `pin_book: true` 但启动报错**
  curl 的 `--data-raw` 里没有 `b` / `c`，或抓包时不在目标书页面。回到那本书的阅读页重新翻页抓 `read` 请求。
- **收到“固定书籍章节连续 2 次读取失败，已降级为随机章节”的警告**
  说明固定章节暂时读不了（例如章节字段失效、接口返回空对象且两次重试仍失败），但书仍固定为 curl 里的 `b`，脚本已自动改用随机章节继续完成剩余阅读；这是 warning 提醒，不是账号失败。降级后仍连续失败 3 次才会报错。
- **推送没收到 / 推送 Token 泄露风险**
  先看日志里是否有 `push 配置无效` 或 `推送失败` 的 warning；检查 token、chat_id 或渠道设置。代码已避免在日志里输出完整推送 URL / Token；若你自己在别处（群聊、在线工具）粘贴过含 Token 或 Cookie 的内容，请重新生成 / 重置。
- **配了 `notify.mode=digest` 一直没收到汇总消息？**
  先确认本轮所有账号的 Job 已结束（含随机延迟，可能超过 1 小时），再看 `Notify digest` Job 日志：① `notify.levels` 是否包含实际发生的级别；② `notify.accounts` 是否排除了这些账号；③ 是否有可用推送渠道（`notify.push` 未配时回退 `defaults.push`）；④ 没有符合过滤条件的事件时不会发消息；⑤ 是否出现 `账号事件缺失` 错误——这表示对应账号的 `Run` Job 没有产出事件（被跳过、提前失败或 artifact 上传失败），需要点开该账号 Job 查看原因。可先用 `per_account` 验证同一渠道本身能收到推送。
- **7 个账号同时失败，免费渠道只收到 5 条？**
  这是渠道额度限制（如 Server酱 Turbo 每天 5 条）。把 `notify.mode` 设为 `digest` 把所有结果合并为 1 条，或更换 WxPusher / PushPlus / Telegram 等渠道。
- **为什么 Actions 里找不到单独的账号启动时间？**
  当前采用单 cron 全量触发 + 每个 Job 随机延迟 0~10 分钟，新增账号只需改 JSON，不用改 workflow；如果确实需要让不同账号在早 / 晚不同时段启动，需要另行扩展 workflow 的时段槽位。

---

## 版本与更新日志

当前版本：**v1.1.5**（以 [`VERSION`](VERSION) 为准）。完整变更记录见 [`CHANGELOG.md`](CHANGELOG.md)，历史版本见 [GitHub Releases](https://github.com/lldxwn/wxread-multi/releases)。

版本号遵循[语义化版本](https://semver.org/lang/zh-CN/)：

| 变化类型 | 版本号变化 | 示例 |
| --- | --- | --- |
| 不兼容的配置或行为调整 | 主版本号 +1 | `1.0.0 → 2.0.0` |
| 向后兼容的新功能 | 次版本号 +1 | `1.0.0 → 1.1.0` |
| 修复、文档与工具小改动 | 修订号 +1 | `1.0.0 → 1.0.1` |

每次发版的同步项：根目录 `VERSION`、`CHANGELOG.md`、Git tag 与 GitHub Release、README 顶部版本徽章。运行时日志开头和 Actions 的 Job Summary 底部也会打印 `wxread-multi v1.1.5`，便于确认当前跑的是哪个版本。

升级已有部署只需把仓库更新到新版本（`git pull` 或重新下载源码），配置 Secret 不需要跟着改，除非更新日志里特别说明。

---

## 原项目说明（节选保留）

这个脚本最初是为微信读书阅读挑战赛“保持天数、刷时长”编写的：作者偶尔忘记签到导致入场费打水漂，于是通过抓包和 JS 逆向实现了无需模拟器的自动化方案。

**原版视频教程**：<https://www.bilibili.com/video/BV1kJ6gY3En3/>（抓包与 Action 配置演示，多账号思路相同）

**固定书籍 / 换书**：多账号版默认由 `defaults.pin_book` 或账号字段控制（默认 `false` 随机书籍/章节，与原版一致）；设 `true` 后书籍完全来自该账号 curl 的请求 body，想换书就打开目标书重新抓一条 `read` 请求并更新 JSON。

> 官方 Skill API Key 的获取方式、推送 Token 的获取方式见上文「可选配置获取指南」。

---

## 附录：`read` 请求字段解释

| 字段 | 示例值 | 解释 |
| --- | --- | --- |
| `appId` | `"wbxxxxxxxxxxxxxxxxxxxxxxxx"` | 应用 / 客户端标识符（多账号版会优先沿用各自 curl 里的值） |
| `b` | `"ce032b305a9bc1ce0b0dd2a"` | 书籍或章节的唯一标识符 |
| `c` | `"0723244023c072b030ba601"` | 内容的唯一标识符，可能是页面或具体段落 |
| `ci` | `60` | 章节或部分的索引 |
| `co` | `336` | 内容的具体位置或页码 |
| `sm` | `"[插图]威慑纪元61年，执剑人在一棵巨树"` | 当前阅读的内容描述或摘要 |
| `pr` | `65` | 页码或段落索引 |
| `rt` | `88` | 阅读时长或阅读进度 |
| `ts` | `1727580815581` | 时间戳（毫秒级） |
| `rn` | `114` | 随机数或请求编号 |
| `sg` | `"bfdf7de2..."` | 安全签名 |
| `ct` | `1727580815` | 时间戳（秒级） |
| `ps` | `"xxxxxxxx..."` | 用户标识符或会话标识符（多账号版优先沿用各自 curl 里的值） |
| `pc` | `"xxxxxxxx..."` | 设备标识符或客户端标识符（多账号版优先沿用各自 curl 里的值） |
| `s` | `"fadcb9de"` | 请求校验哈希 |
