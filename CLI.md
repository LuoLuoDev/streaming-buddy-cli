# streaming-buddy CLI — 命令完整参考

> 版本：1.0.0 | 零外部依赖 | 所有输出为一行 JSON

## 安装

### 一键安装

```bash
curl -fsSL https://raw.githubusercontent.com/LuoLuoDev/streaming-buddy-cli/main/install.sh | bash
```

### 手动安装

```bash
git clone https://github.com/LuoLuoDev/streaming-buddy-cli.git
cd streaming-buddy-cli
bash install.sh
```

### 配置

编辑 `~/.config/streaming-buddy/config.json`：

```json
{
  "api_endpoint": "https://your-server.com",
  "api_key": "your-key-here",
  "timeout": 10,
  "language": "zh",
  "region": "CN"
}
```

也可通过环境变量配置：

```bash
export STREAMING_BUDDY_API_ENDPOINT="https://your-server.com"
export STREAMING_BUDDY_API_KEY="your-key-here"
```

### 配置优先级

1. 环境变量 `STREAMING_BUDDY_API_ENDPOINT`（最高优先）
2. 环境变量 `STREAMING_BUDDY_API_KEY`
3. 配置文件 `~/.config/streaming-buddy/config.json`
4. 配置文件 `~/.config/streaming-buddy/config.json`（最低优先）

## 输出格式

所有命令输出一行 JSON：

```json
{"status": "ok", "data": {...}}
```

错误：

```json
{"status": "error", "message": "错误描述"}
```

## 命令参考

### 只读命令

#### `status`

聚合状态总览（watching + done + watchlist + stats + profile）。

```bash
python3 sb.py status
```

输出：`{"status": "ok", "data": {"watching": [...], "done": [...], "watchlist": [...], "stats": {...}, "profile": {...}}}`

#### `search <关键词>`

搜索影视作品（TMDB 搜索，q 限制 1-200 字符）。

```bash
python3 sb.py search 三体
python3 sb.py search "Breaking Bad"
```

输出：`{"status": "ok", "data": {"results": [{"id", "title", "type", "year", "rating", "overview", "poster"}, ...]}}`

#### `info <TMDB_ID> [type]`

查看影视详情。

```bash
python3 sb.py info 95396         # TV show
python3 sb.py info 95396 movie   # 指定类型
```

输出：`{"status": "ok", "data": {"id", "title", "originalTitle", "type", "year", "rating", "overview", "genres", ...}}`

#### `history [条数]`

观看历史，可选截取最近 N 条。

```bash
python3 sb.py history
python3 sb.py history 10
```

输出：`{"status": "ok", "data": [...]}`

#### `profile`

观影品味画像。

```bash
python3 sb.py profile
```

#### `stats`

观影统计（总数、时长、评分分布、类型分布等）。

```bash
python3 sb.py stats
```

### 写入命令

#### `watch <TMDB_ID> [service]`

开始追剧。

```bash
python3 sb.py watch 95396
python3 sb.py watch 95396 netflix
```

#### `progress <SxxExx>`

更新观看进度。

```bash
python3 sb.py progress S01E05
```

#### `done [TMDB_ID] [评分]`

标记已看。

```bash
python3 sb.py done            # 标记当前在追作品
python3 sb.py done 4          # 当前在追 + 评分 4
python3 sb.py done 95396      # 指定作品
python3 sb.py done 95396 4    # 指定作品 + 评分 4
```

#### `like [TMDB_ID] [type]`

喜欢一部作品（默认类型 tv）。

```bash
python3 sb.py like             # 喜欢当前在追
python3 sb.py like 95396       # 喜欢指定作品
python3 sb.py like 95396 movie # 喜欢指定电影
```

#### `dislike <TMDB_ID> [type]`

不喜欢一部作品。

```bash
python3 sb.py dislike 95396
python3 sb.py dislike 95396 movie
```

#### `delete <TMDB_ID>`

删除观看记录。

```bash
python3 sb.py delete 95396
```

### 推荐命令

#### `suggest [type] [service]`

智能推荐（基于偏好 + 平台过滤）。

```bash
python3 sb.py suggest
python3 sb.py suggest tv
python3 sb.py suggest movie netflix
```

#### `mood <心情> [type]`

心情推荐。

```bash
python3 sb.py mood exciting
python3 sb.py mood relaxing movie
```

支持的心情：`exciting`、`relaxing`、`thoughtful`、`scary`、`romantic`、`funny`

#### `surprise`

随机推荐。

```bash
python3 sb.py surprise
```

#### `why <TMDB_ID> [type]`

解释为什么推荐某部作品。

```bash
python3 sb.py why 95396
python3 sb.py why 95396 movie
```

#### `refresh`

刷新推荐快照。

```bash
python3 sb.py refresh
```

### 配置命令

#### `setup`

查看首次配置状态。

```bash
python3 sb.py setup
```

#### `setup-complete <lang> <services...>`

完成首次配置。

```bash
python3 sb.py setup-complete zh netflix disney+ hbo
```

#### `cleanup [--dry-run]`

清理孤儿标题缓存。

```bash
python3 sb.py cleanup
python3 sb.py cleanup --dry-run
```

#### `export`

输出配置诊断信息。

```bash
python3 sb.py export
```

#### `watchlist list|add|remove [ID] [type]`

管理想看清单。

```bash
python3 sb.py watchlist list
python3 sb.py watchlist add 95396
python3 sb.py watchlist add 95396 movie
python3 sb.py watchlist remove 95396
```

#### `services list|add|remove [name]`

管理流媒体平台。

```bash
python3 sb.py services list
python3 sb.py services add netflix
python3 sb.py services remove netflix
```

#### `lang [zh|en]`

查看或切换语言。

```bash
python3 sb.py lang
python3 sb.py lang zh
python3 sb.py lang en
```

#### `config`

显示当前配置。

```bash
python3 sb.py config
```

输出：`{"status": "ok", "data": {"api_endpoint": "...", "api_key": "abcd****wxyz", ...}}`

#### `config set <key> <value>`

设置配置项。

```bash
python3 sb.py config set api_key abc123def456
python3 sb.py config set language zh
python3 sb.py config set timeout 15
python3 sb.py config set region CN
```

支持的可配置 key：`api_endpoint`、`api_key`、`timeout`、`language`、`region`

### 工具命令

#### `help`

显示所有命令帮助。

```bash
python3 sb.py help
```

#### `version`

显示版本号。

```bash
python3 sb.py version
```

## 错误处理

| 场景 | 输出 |
|------|------|
| 网络不可达 | `{"status": "error", "message": "API server unreachable"}` |
| HTTP 400 | `{"status": "error", "message": "<服务器返回的error>"}` |
| HTTP 401 | `{"status": "error", "message": "Authentication required"}` |
| HTTP 404 | `{"status": "error", "message": "<服务器返回的error>"}` |
| HTTP 5xx | 自动重试 1 次，仍失败 → `{"status": "error", "message": "Server error"}` |
| 超时 (10s) | `{"status": "error", "message": "API server unreachable"}` |
| JSON 解析失败 | `{"status": "error", "message": "Invalid response from server"}` |

### 401 特殊处理

收到 401 时，运行以下命令配置 API Key：

```bash
python3 sb.py config set api_key <your-api-key>
```

## 故障排查

### 连接失败

```bash
# 检查网络
curl -v https://your-server.com/api/status

# 确认 endpoint
python3 sb.py config
```

### API Key 问题

```bash
# 查看当前 key 状态
python3 sb.py export

# 设置 key
python3 sb.py config set api_key <your-key>
```

### 查看完整诊断

```bash
python3 sb.py export
```

## 平台支持

- **Linux**: ✅ 完全支持
- **macOS**: ✅ 完全支持
- **Windows**: ✅ WSL / Git Bash 下可用
- **CodeBuddy**: ✅ 通过 Bash 工具调用
- **Hermas**: ✅ 直接作为命令使用
