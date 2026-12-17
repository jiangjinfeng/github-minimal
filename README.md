# GitHub 极简版

> 每天刷一批 GitHub 新项目的极简「能力流」：**是什么 → 在哪用 → 怎么给 → 得到什么**，看过的不再推。

一个单文件网页 + 一个 Python 采集脚本，没有任何后端、数据库和账号体系。数据全部在你自己的电脑上。

![预览](docs/preview.png)

## 它解决什么问题

- GitHub 的 star 榜是为「收藏」设计的，不是为「使用」——你真正想知道的是：这项目**是干啥的、效果如何、我怎么用上**。
- 所以每张卡片只保留四样东西：**名称简介 → 使用环境 → 你给它什么 / 它给你什么（配真实效果截图）→ 一键复制给 Agent**。
- 中文标题和「输入 → 产出」例子全部从项目 README 真实内容提炼——**输入和产出图必须真正对应，配不上图不放图，绝不瞎编**。
- 看过的仓库永久不再推（`seen.json`）；渗透/越狱类攻击工具进屏蔽名单（`blocked.json`）永不收录。

## 快速开始

```bash
# 1. 克隆
git clone https://github.com/jiangjinfeng/github-minimal.git
cd github-minimal

# 2. GitHub CLI 登录（采集用；token 只存在系统钥匙串，不进代码）
gh auth login

# 3. 采集：最近 30 天的新星项目（star≥20，只收带演示媒体的 30 个）
python3 ingest.py

# 4. 双击 feed.html（或扔到任意静态服务上），开始刷
```

依赖：Python 3 标准库 + [GitHub CLI](https://cli.github.com/)（只需要它管好 token）。`feed.html` 零依赖，双击即用。

## 交互

| 操作 | 效果 |
|---|---|
| `J` / `K` 或方向键 | 上一张 / 下一张（高亮框线标记当前卡） |
| `C` | 复制「体验这个项目」指令，粘给你的 AI Agent 即可 |
| `回车` | 打开仓库 |
| 点击产出图 | 放大查看（Esc 关闭） |
| 左侧分类导航 | 按功能过滤：软件工具 / AI Agent / 操作系统 / 游戏 / 学习… |

## 内容层（这个产品的灵魂）

每张卡的内容由两层 JSON 维护，`ingest.py` 每次采集自动合入。**质量口径**：

- `titles_zh.json` —— 中文一句话标题：动词开头、说效果、大白话，一眼看出项目做啥
- `capability_zh.json` —— 每个项目一条：
  - `env`：在什么环境下用（「arm64 安卓手机」「Python 3 环境」）
  - `examples[].input / output`：真实输入 → 具体产出（从 README 的命令和截图说明提炼）
  - `examples[].img`：必须是「这个输入真的跑出来的那张图」；配不上就不放图
  - `cat`：功能分类（app / agent / model / os / game / learn / sec）

新仓库进入 feed 但还没补内容层时，会先以「演示图 + 例子整理中」的降级卡出现，不冒充完整卡片。

## 自动化（可选）

crontab 每天 8 点自动采集：

```
0 8 * * * cd /path/to/github-minimal && python3 ingest.py
```

## 隐私与内容立场

- 无账号、无上传、无遥测；你看过什么只存在你自己的 `seen.json` 里
- 攻击性工具（渗透 / 越狱 / 免杀 / 注入类）永久屏蔽，不收录不推广
- 内容层的中文提炼面向中文读者；英文不好的项目会如实标注「无中文」

## License

[MIT](LICENSE)
