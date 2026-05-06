# Light Claude - 全功能 Agent 框架

一个完整的 Agent 框架，集成工具调用、MCP 协议、子 Agent、团队协作、任务管理和上下文压缩，全部实现在单文件 Python 代码中。

## 功能模块

| 模块 | 说明 |
|------|------|
| **工具调度** | bash、文件读写编辑、TodoWrite、技能加载 |
| **MCP 集成** | JSON-RPC over stdio，自动工具发现，支持网络 MCP |
| **子 Agent** | 生成隔离的探索型/通用型子代理 |
| **团队成员** | 持久化自主工作者，支持空闲/自动认领任务 |
| **任务管理** | 基于文件的任务看板，支持阻塞依赖 |
| **后台任务** | 异步命令执行 + 通知回收 |
| **消息通信** | 基于文件的收件箱/广播机制 |
| **上下文压缩** | 微压缩 + 自动压缩，控制 token 用量 |
| **技能系统** | Markdown 技能文件的加载与自动检测 |
| **关机协议** | request_id 握手式优雅关机 |
| **计划审批** | 提交 → 批准/拒绝 工作流 |

## 快速开始

### 1. 环境搭建

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install openai python-dotenv mcp
```

### 2. 配置环境变量

在项目根目录创建 `.env`：

```env
MODEL_ID=deepseek-v4-pro
OPENAI_API_KEY=your-api-key
OPENAI_BASE_URL=https://api.deepseek.com
```

支持任意 OpenAI 兼容 API（DeepSeek、OpenAI、Moonshot 等）。

### 3. （可选）配置 MCP 服务器

编辑 `mcp.json` 添加 MCP 工具服务器：

```json
{
  "mcpServers": {
    "calculator": {
      "command": "python",
      "args": ["calculator-mcp/server.py"],
      "transport": "stdio"
    }
  }
}
```

### 4. 启动

```bash
python agent/loop.py
```

## REPL 命令

| 命令 | 说明 |
|------|------|
| `/compact` | 手动压缩对话上下文 |
| `/tasks` | 查看任务看板 |
| `/team` | 查看团队成员状态 |
| `/inbox` | 查看主代理收件箱 |
| `q` / `exit` | 退出 |

## 项目结构

```
workspace1/
├── agent/
│   ├── loop.py              # 完整 Agent — REPL + 工具调度 + 代理循环
│   └── mcp.py               # MCP 客户端（协议、握手、工具路由）
├── calculator-mcp/
│   └── server.py            # 示例 MCP 服务器（计算器）
├── skills/
│   ├── agent-builder/       # 技能：构建 Agent
│   ├── code-review/         # 技能：代码审查
│   └── mcp-builder/         # 技能：构建 MCP 服务器
├── mcp.json                 # MCP 服务器配置
├── .env                     # API 密钥与模型配置
├── .tasks/                  # 基于文件的任务看板（自动创建）
├── .team/                   # 团队配置与收件箱（自动创建）
└── .transcripts/            # 压缩后的对话记录（自动创建）
```

## 架构

Agent 每轮执行严格遵循以下循环：

```
用户输入
  → 微压缩（清理旧的工具结果）
  → 自动压缩（token 超过阈值时触发）
  → 回收后台任务通知
  → 检查主代理收件箱
  → 调用 LLM（系统提示词 + 消息列表 + 工具定义）
  → 工具调度（执行所有工具调用）
  → 检查 todo 提醒
  → 重复直到模型输出最终文本
```

### MCP 集成

`mcp.py` 实现了完整的 MCP 客户端生命周期：

1. **加载配置** — 读取 `mcp.json`
2. **启动服务器** — 启动子进程（Windows 上自动检测 npx/cmd 并使用 `shell=True`）
3. **协议握手** — `initialize` → `notifications/initialized`
4. **工具发现** — `tools/list` → 将每个工具注册为独立的 function calling 工具
5. **工具调用** — 将 `tools/call` 请求路由到对应的服务器

## 技能系统

技能是位于 `skills/*/SKILL.md` 的 Markdown 文件，使用 YAML frontmatter：

```markdown
---
name: my-skill
description: 何时使用此技能
---

# 给 Agent 的指令...
```

Agent 会自动检测匹配的技能并通过 `load_skill` 加载。

## 添加 MCP 服务器

1. 创建你的 MCP 服务器（参考 `calculator-mcp/server.py`）
2. 在 `mcp.json` 的 `mcpServers` 下添加条目
3. 重启 `loop.py` — 工具会自动发现和注册

对于基于网络的 MCP 服务器（npx 包），确保已安装 Node.js：

```json
{
  "mcpServers": {
    "amap-maps": {
      "command": "npx",
      "args": ["-y", "@amap/amap-maps-mcp-server"],
      "env": { "AMAP_MAPS_API_KEY": "your-key" }
    }
  }
}
```
