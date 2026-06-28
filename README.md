# streaming-buddy CLI

[![MIT License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](sb.py)

> 观影追踪助手的跨平台 CLI 工具 — 零外部依赖，一行 JSON 输出，与 streaming-buddy HTTP API 通信。

## 架构

```
┌──────────────────────────────────────────────────┐
│              用户 / Agent 平台                     │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │CodeBuddy │  │  Hermas  │  │ OpenClaw │       │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘       │
│       │             │             │              │
│       │  通过 Bash 调 sb.py       │              │
│       └──────────┬──┴─────────────┘              │
│                  ▼                                │
│         ┌───────────────┐                        │
│         │   sb.py       │  通用 CLI (Python 3)     │
│         │  (零外部依赖)   │                        │
│         └───────┬───────┘                        │
│                 │ HTTPS (JSON)                    │
└─────────────────┼────────────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────────┐
│             你的 streaming-buddy 服务器           │
│  ┌──────────────────────────────────────────┐   │
│  │  Nginx (:80/:443)                        │   │
│  │    └─► Gunicorn (:8000)                  │   │
│  │         └─► Flask create_app()           │   │
│  │              ├─ GET /api/*  (只读)        │   │
│  │              ├─ POST/DELETE /api/* (写)  │   │
│  │              └─ TMDB API (代理)           │   │
│  └──────────────────────────────────────────┘   │
│                      │                           │
│               SQLite (streaming.db)              │
└─────────────────────────────────────────────────┘
```

## 快速开始

### 前置要求

- Python 3.9+
- 一个可用的 [streaming-buddy 后端](https://github.com/LuoLuoDev/riceflower) 服务

### 安装

```bash
# 克隆仓库
git clone https://github.com/LuoLuoDev/streaming-buddy-cli.git
cd streaming-buddy-cli

# 运行安装脚本
bash install.sh

# 配置你的后端服务地址
sb.py config set api_endpoint https://你的服务地址

# 测试
sb.py help
```

### 配置

编辑 `~/.config/streaming-buddy/config.json`：

```json
{
  "api_endpoint": "https://你的服务地址",
  "api_key": "",
  "timeout": 10,
  "language": "zh",
  "region": "CN"
}
```

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `api_endpoint` | streaming-buddy 后端地址 | 需要自行配置 |
| `api_key` | API Key（如服务端开启了认证） | （空） |
| `timeout` | HTTP 请求超时（秒） | 10 |
| `language` | 界面语言（zh/en） | zh |
| `region` | TMDB 地区代码 | CN |

### 使用

```bash
# 搜索影视
python3 sb.py search 三体

# 开始追剧
python3 sb.py watch 95396

# 更新进度
python3 sb.py progress S01E05

# 标记已看
python3 sb.py done 5

# 获取推荐
python3 sb.py suggest

# 查看状态
python3 sb.py status

# 查看统计
python3 sb.py stats
```

## 命令快速参考

| 类别 | 命令 | 说明 |
|------|------|------|
| 状态 | `status` | 聚合状态 |
| 搜索 | `search <q>` | TMDB 搜索 |
| 详情 | `info <id> [type]` | 影视详情 |
| 追剧 | `watch <id> [svc]` | 开始追 |
| 进度 | `progress <SxxExx>` | 更新进度 |
| 已看 | `done [id] [rating]` | 标记已看 |
| 推荐 | `suggest [type] [svc]` | 智能推荐 |
| 心情 | `mood <mood>` | 心情推荐 |
| 随机 | `surprise` | 随机推荐 |
| 解释 | `why <id>` | 推荐原因 |
| 刷新 | `refresh` | 刷新推荐 |
| 想看 | `watchlist list/add/remove` | 管理想看 |
| 历史 | `history [N]` | 观看历史 |
| 画像 | `profile` | 品味画像 |
| 统计 | `stats` | 观影统计 |
| 删除 | `delete <id>` | 删除记录 |
| 平台 | `services list/add/remove` | 管理平台 |
| 语言 | `lang [zh\|en]` | 切换语言 |
| 配置 | `config [set ...]` | 管理配置 |
| 诊断 | `export` | 配置诊断 |
| 清理 | `cleanup [--dry-run]` | 清理缓存 |
| 帮助 | `help` | 所有命令 |
| 版本 | `version` | 版本号 |

完整命令参考见 [CLI.md](CLI.md)。

## 环境变量

| 变量 | 说明 | 优先级 |
|------|------|--------|
| `STREAMING_BUDDY_API_ENDPOINT` | API 服务器地址 | 高于配置文件 |
| `STREAMING_BUDDY_API_KEY` | API Key | 高于配置文件 |

## CodeBuddy 集成

将此目录克隆到 `~/.codebuddy/skills/streaming-buddy-cli/`，然后在项目 `.codebuddy/skills/streaming-buddy/SKILL.md` 中使用：

```markdown
## 调用方式
python3 ~/.codebuddy/skills/streaming-buddy-cli/sb.py <command> [args...]
```

详见 [SKILL.md](SKILL.md)。

## 许可证

MIT License — 详见 [LICENSE](LICENSE)。
