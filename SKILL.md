---
name: streaming-buddy
description: 观影追踪助手。追踪追剧进度、管理观影清单、发现新片推荐。触发词：/stream、观影、追剧、想看、已看、推荐、评分。
---

# streaming-buddy — 观影追踪助手

通过调用 CLI 工具 `sb.py` 管理观影记录。所有命令输出 JSON，可供 Agent 解析后呈现给用户。

## 调用方式

```bash
python3 ~/.codebuddy/skills/streaming-buddy-cli/sb.py <command> [args...]
```

支持两种模式：
- **远程模式**（默认）：`sb.py` 通过 HTTP API 调用 streaming-buddy 服务器
- **本地模式**（可选）：直接调用 `handler.py` 操作本地 SQLite 数据库

配置文件：`~/.config/streaming-buddy/config.json`

## 可用命令

### 状态 & 信息

| 命令 | 说明 | 示例 |
|------|------|------|
| `status` | 观影状态总览 | `python3 sb.py status` |
| `search <关键词>` | 搜索影视作品 | `python3 sb.py search 三体` |
| `info <TMDB_ID> [type]` | 查看作品详情 | `python3 sb.py info 95396` |
| `info <TMDB_ID> movie` | 查看电影详情 | `python3 sb.py info 95396 movie` |
| `help` | 所有命令帮助 | `python3 sb.py help` |

### 追剧操作

| 命令 | 说明 | 示例 |
|------|------|------|
| `watch <TMDB_ID> [service]` | 开始追剧 | `python3 sb.py watch 95396` |
| `progress <SxxExx>` | 更新进度 | `python3 sb.py progress S01E05` |
| `done [TMDB_ID] [评分]` | 标记为已看 | `python3 sb.py done 5` |
| `done <TMDB_ID> <评分>` | 标记指定作品已看 | `python3 sb.py done 95396 4` |
| `delete <TMDB_ID>` | 删除记录 | `python3 sb.py delete 95396` |

### 偏好

| 命令 | 说明 | 示例 |
|------|------|------|
| `like [TMDB_ID] [type]` | 喜欢（默认当前在追） | `python3 sb.py like 95396` |
| `dislike <TMDB_ID> [type]` | 不喜欢 | `python3 sb.py dislike 95396 movie` |

### 发现推荐

| 命令 | 说明 | 示例 |
|------|------|------|
| `suggest [type] [service]` | 智能推荐 | `python3 sb.py suggest tv netflix` |
| `mood <心情>` | 心情推荐 (exciting/relaxing/thoughtful/scary/romantic/funny) | `python3 sb.py mood exciting` |
| `surprise` | 随机推荐 | `python3 sb.py surprise` |
| `why <TMDB_ID>` | 解释为什么推荐这部 | `python3 sb.py why 95396` |
| `refresh` | 刷新推荐快照 | `python3 sb.py refresh` |

### 清单 & 统计

| 命令 | 说明 | 示例 |
|------|------|------|
| `watchlist list` | 想看清单 | `python3 sb.py watchlist list` |
| `watchlist add <ID> [type]` | 加入想看 | `python3 sb.py watchlist add 95396` |
| `watchlist remove <ID>` | 移出想看 | `python3 sb.py watchlist remove 95396` |
| `history [条数]` | 观看历史 | `python3 sb.py history 10` |
| `profile` | 品味画像 | `python3 sb.py profile` |
| `stats` | 观影统计 | `python3 sb.py stats` |

### 配置管理

| 命令 | 说明 | 示例 |
|------|------|------|
| `setup` | 首次配置状态/引导 | `python3 sb.py setup` |
| `setup-complete <lang> <svcs...>` | 完成首次配置 | `python3 sb.py setup-complete zh netflix disney+` |
| `cleanup [--dry-run]` | 清理孤儿标题缓存 | `python3 sb.py cleanup --dry-run` |
| `export` | 配置诊断信息 | `python3 sb.py export` |
| `lang [zh\|en]` | 查看/切换语言 | `python3 sb.py lang zh` |
| `services list` | 查看流媒体平台 | `python3 sb.py services list` |
| `services add <平台>` | 添加平台 | `python3 sb.py services add netflix` |
| `services remove <平台>` | 移除平台 | `python3 sb.py services remove netflix` |
| `config` | 显示当前配置 | `python3 sb.py config` |
| `config set <key> <value>` | 设置配置项 | `python3 sb.py config set api_key abc123` |
| `version` | 显示版本 | `python3 sb.py version` |

## 执行规范

1. **输出解析**：sb.py 输出一行 JSON，解析后向用户呈现关键信息
2. **成功响应**：`{"status": "ok", "data": {...}}` → 提取 data 中的关键信息展示
3. **错误处理**：`{"status": "error", "message": "..."}` → 向用户展示错误信息
4. **401 错误**：提示用户配置 API Key：`sb.py config set api_key <your-key>`
5. **配置优先级**：环境变量 `STREAMING_BUDDY_API_ENDPOINT` / `STREAMING_BUDDY_API_KEY` → 配置文件 `~/.config/streaming-buddy/config.json`

## 环境变量

| 变量 | 说明 |
|------|------|
| `STREAMING_BUDDY_API_ENDPOINT` | API 服务器地址（优先于配置文件） |
| `STREAMING_BUDDY_API_KEY` | API Key（优先于配置文件） |

## 配置文件

路径：`~/.config/streaming-buddy/config.json`

```json
{
  "api_endpoint": "https://www.大米开花.art",
  "api_key": "",
  "timeout": 10,
  "language": "zh",
  "region": "CN"
}
```
