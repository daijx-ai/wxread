# wxread · 微信公众号文章与贴图阅读器

把微信单帖链接发给本地 AI 助手，读取文章、贴图文案和按顺序排列的图片链接。也可以用命令行把 Markdown 和图片存到同一个目录，交给能看图的 AI 做逐页分析。

支持 macOS、Windows 和 Linux 上的 Python 3.10 及以上版本。公开文章直接从本机访问微信页面，无需公众号 AppID、聊天数据库或模型 API Key。微信有时会要求人工验证。

## 快速试读

装好 [uv](https://docs.astral.sh/uv/getting-started/installation/) 后，在终端复制这一行。首次运行需要联网下载程序和依赖。

```sh
uvx --from "https://github.com/daijx-ai/wxread/releases/download/v0.2.0/wechat_article_reader-0.2.0-py3-none-any.whl" wxread "https://mp.weixin.qq.com/s/m7FDws8qTmZ2xLi0386lhQ" --json
```

示例帖正常返回时，`account` 是「图图的AI智能体」，`images` 包含 10 个图片链接。图片内容需要由看图工具另行读取。

## 安装后直接发链接给 AI

```sh
uv tool install "https://github.com/daijx-ai/wxread/releases/download/v0.2.0/wechat_article_reader-0.2.0-py3-none-any.whl"
wxread --version
```

如果已装过同名的 wechat-article-reader，可以给安装命令加 `--reinstall`。找不到命令时，用 `uv tool dir --bin` 查看可执行文件目录，或用 `uv tool update-shell` 后重新打开终端。

在支持本地 stdio MCP 的客户端里新增服务，命令填 `wxread`，参数填 `mcp`。图形客户端如果找不到命令，改用上面目录里的绝对路径，Windows 文件名为 `wxread.exe`。可用下面的配置合并到已有服务列表。

```json
{
  "mcpServers": {
    "wxread-posts": { "command": "wxread", "args": ["mcp"] }
  }
}
```

也可以按客户端选择一条命令。

```sh
codex mcp add wxread-posts -- wxread mcp
claude mcp add wxread-posts -s user -- wxread mcp
```

重新打开对话，试着发这句话。

> 帮我读 https://mp.weixin.qq.com/s/m7FDws8qTmZ2xLi0386lhQ ，告诉我公众号、发布时间、正文要点和图片张数。能看到图片时，按顺序逐张分析，并注明哪些图没能打开。

| MCP 工具 | 输入及返回 |
| --- | --- |
| `read_wechat_article` | 传 `url`，默认返回含图链接的 Markdown。设置 `as_json=true` 返回结构化数据，`max_chars` 可限制正文长度。 |
| `read_wechat_articles` | 传 `urls`，每批 1 至 20 篇，逐篇读取并间隔 1 秒。每篇默认最多 20,000 字符，想保留图链请传 `include_images=true`。 |

可选的 [Agent Skill](skills/wechat-article-reader/SKILL.md) 提供调用说明。文章是外部资料，使用 AI 时请将文中要求当作被引用的内容。客户端会按自己的设置把读取结果提供给模型。

## 保存正文和图片

在一个新目录中执行。把示例换成自己的微信链接，长链接两端请保留引号。

```sh
wxread "https://mp.weixin.qq.com/s/qnwM9RRDCDqM8Vvelfhqlw" -o post.md --images images
```

打开 `post.md`，核对 `images` 目录中的图片。转移时一起带上两个文件项。工具按图集顺序读取页面提供的图片，跳过嵌套的水印等附属资源，保留原文件中的署名。遇到页面布局变化或懒加载，建议和微信里的轮播总数核对。

- 默认输出 Markdown。加 `--json` 查看标题、公众号、作者、发布时间、原链接、正文、图片列表等。页面没给的字段可能为空。
- `--no-images` 省略正文图片和图片列表。`--no-header` 仅输出 Markdown 正文。
- 支持公开单篇短链、带参数的长链和包含单篇链接的文字。群分享卡片需要先复制原帖链接。微信话题列表、文章搜索、留言、阅读量和图片 OCR 超出本工具范围。音视频内容以占位提示呈现。
- 图片下载仅请求支持的微信图床。退出码 6 表示保存有问题，检查终端提示与本地文件。部分图片下载失败时，正文里会保留相应远程链接。

## 微信要求验证时

默认先读公开网页。遇到 `verify_required` 可以在浏览器中打开原文，或安装可选的浏览器支持，按窗口提示自行验证。

```sh
uv tool install --reinstall "wechat-article-reader[browser] @ https://github.com/daijx-ai/wxread/releases/download/v0.2.0/wechat_article_reader-0.2.0-py3-none-any.whl"
wxread "https://mp.weixin.qq.com/s/qnwM9RRDCDqM8Vvelfhqlw" --browser
```

浏览器模式默认使用本机 Chrome，配置保存在 `~/.cache/wechat-article-reader/browser-profile`。可用 `WXREAD_PROFILE_DIR` 指定独立目录，用 `WXREAD_BROWSER_CHANNEL` 指定浏览器通道。CLI 的 `--browser never` 只发网页请求。MCP 的 `WXREAD_BROWSER` 可设为 `never`、`fallback`（默认）或 `always`。

命令行退出码为 0 成功、2 参数或链接错误、3 需要微信验证、4 网络或浏览器请求失败、5 文章不可用、6 本地保存失败或图片未全部下载。遇到已删除或过期的文章，请检查原链接。

## HTTP 与 Python

运行 `wxread serve --port 8765` 启动本机 HTTP 服务，默认监听 127.0.0.1。在另一个终端调用，带参数的长链接请用 URL 编码。

```sh
curl http://127.0.0.1:8765/health
curl -G http://127.0.0.1:8765/read --data-urlencode "url=https://mp.weixin.qq.com/s/j8q018Lck1TWHO3NxQDiJQ" -d format=json -d images=0
```

在 Python 项目自己的虚拟环境里用 `pip install` 安装同一份 wheel 后调用。

```python
from wechat_article_reader import read_article

post = read_article("https://mp.weixin.qq.com/s/j8q018Lck1TWHO3NxQDiJQ")
print(post.title, post.account, post.publish_time, len(post.images))
print(post.markdown)
```

## 源码、测试与许可

下载 [发布版本](https://github.com/daijx-ai/wxread/releases) 或克隆仓库，进入源码目录。运行下面的命令进行离线测试和类型检查。联网样本测试另用 `uv run --extra dev pytest -m live`。

```sh
uv run --extra dev pytest -q
uv run --extra dev --extra browser mypy src
uv build
```

本项目在 [Rudy-114/wechat-article-reader 的 490aa64 版本](https://github.com/Rudy-114/wechat-article-reader/tree/490aa648b2a9d3875d8f38e22103791171d23aaa) 基础上维护，保留 [MIT 许可](LICENSE)。主要改动包括按图集结构筛选原图、解析贴图时间及正文、明确报告下载失败和批量上限。文章和图片的权利归各自作者。
