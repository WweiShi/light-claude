"""MCP Client - Agent MCP 工具调用客户端

实现 MCP 协议（JSON-RPC over stdio），让 agent 能够：
1. 读取 mcp.json 配置
2. 启动 MCP server 子进程
3. 完成协议握手与工具发现
4. 将 MCP 工具注册为 agent 可用的 function calling 工具
5. 转发工具调用请求并返回结果
"""

import json
import os
import subprocess
import threading
from pathlib import Path


class MCPServer:
    """单个 MCP Server 的连接管理"""

    def __init__(self, name: str, command: str, args: list = None,
                 env: dict = None, transport: str = "stdio", cwd: str = None,
                 connect_timeout: int = 60, call_timeout: int = 60):
        self.name = name
        self.command = command
        self.args = args or []
        self.env = env
        self.transport = transport
        self.cwd = cwd
        self.connect_timeout = connect_timeout
        self.call_timeout = call_timeout
        self._proc = None
        self.tools = []
        self._request_id = 0
        self._pending = {}
        self._lock = threading.Lock()
        self.active = False

    def _next_id(self) -> int:
        self._request_id += 1
        return self._request_id

    def _send(self, method: str, params: dict = None,
              is_notification: bool = False, timeout: int = None) -> dict | None:
        """发送 JSON-RPC 请求。notification 不等待响应。"""
        if timeout is None:
            timeout = self.call_timeout
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params

        # 检查子进程是否仍然存活
        if self._proc and self._proc.poll() is not None:
            raise RuntimeError(f"MCP server '{self.name}' has exited (code {self._proc.returncode})")

        if is_notification:
            line = json.dumps(msg) + "\n"
            try:
                self._proc.stdin.write(line.encode())
                self._proc.stdin.flush()
            except (OSError, BrokenPipeError, ValueError) as e:
                raise RuntimeError(f"Failed to send notification: {e}")
            return None

        req_id = self._next_id()
        msg["id"] = req_id

        event = threading.Event()
        result_box = [None]
        error_box = [None]

        self._pending[req_id] = (event, result_box, error_box)
        line = json.dumps(msg) + "\n"
        try:
            self._proc.stdin.write(line.encode())
            self._proc.stdin.flush()
        except (OSError, BrokenPipeError, ValueError) as e:
            self._pending.pop(req_id, None)
            raise RuntimeError(f"Failed to send request: {e}")

        event.wait(timeout=timeout)
        self._pending.pop(req_id, None)

        if not event.is_set():
            raise RuntimeError(f"MCP request timed out after {timeout}s: {method}")

        if error_box[0]:
            raise RuntimeError(f"MCP error: {error_box[0]}")
        return result_box[0]

    def _read_loop(self):
        """后台线程：逐行读取 stdout 并分发 JSON-RPC 响应"""
        try:
            for raw_line in self._proc.stdout:
                line = raw_line.decode("utf-8").strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                req_id = msg.get("id")
                if req_id and req_id in self._pending:
                    event, result_box, error_box = self._pending[req_id]
                    if "error" in msg:
                        error_box[0] = msg["error"]
                    else:
                        result_box[0] = msg.get("result", {})
                    event.set()
        except Exception:
            pass

    def _stderr_drain(self):
        """后台线程：消费 stderr 防止阻塞子进程"""
        try:
            while self._proc.stderr.read(4096):
                pass
        except Exception:
            pass

    def connect(self) -> bool:
        """启动 MCP server 子进程并完成初始化握手"""
        cmd_env = os.environ.copy()
        if self.env:
            cmd_env.update(self.env)

        # Windows 上 .cmd/.bat 脚本（如 npx.cmd）必须通过 shell 才能执行
        use_shell = os.name == "nt" and not self.command.endswith((".py", ".exe"))
        cmd_args = [self.command] + self.args
        if use_shell:
            cmd_str = self.command + " " + " ".join(self.args)
        else:
            cmd_str = None

        try:
            self._proc = subprocess.Popen(
                cmd_str if use_shell else cmd_args,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=cmd_env,
                cwd=self.cwd,
                shell=use_shell,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" and not use_shell else 0,
            )
        except Exception as e:
            print(f"  [MCP] Failed to start '{self.name}': {e}")
            return False

        # 等待子进程启动就绪（npx 等需要下载包的命令可能较慢）
        import time
        startup_delay = 2 if use_shell else 0.5
        time.sleep(startup_delay)

        # 检查子进程是否已退出（启动失败）
        if self._proc.poll() is not None:
            stderr_out = ""
            try:
                stderr_out = self._proc.stderr.read().decode("utf-8", errors="replace")[:500]
            except Exception:
                pass
            print(f"  [MCP] '{self.name}' exited immediately (code {self._proc.returncode}): {stderr_out}")
            return False

        # 启动后台读取线程
        threading.Thread(target=self._read_loop, daemon=True).start()
        threading.Thread(target=self._stderr_drain, daemon=True).start()

        # 步骤 4：初始化握手（网络 MCP 首次下载包可能较慢）
        try:
            self._send("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "clientInfo": {"name": "Agent", "version": "1.0.0"},
            }, timeout=self.connect_timeout)
            self._send("notifications/initialized", is_notification=True)
        except Exception as e:
            print(f"  [MCP] Handshake failed for '{self.name}': {e}")
            self.close()
            return False

        # 步骤 5：工具发现
        try:
            result = self._send("tools/list", {}, timeout=self.connect_timeout)
            self.tools = result.get("tools", [])
            self.active = True
            print(f"  [MCP] Connected '{self.name}': {len(self.tools)} tools")
            for t in self.tools:
                print(f"    - {t['name']}: {t.get('description', '')[:60]}")
            return True
        except Exception as e:
            print(f"  [MCP] tools/list failed for '{self.name}': {e}")
            self.close()
            return False

    def call_tool(self, tool_name: str, arguments: dict) -> str:
        """调用 MCP 工具（步骤 7）"""
        if not self.active:
            return f"Error: MCP server '{self.name}' is not active"
        try:
            result = self._send("tools/call", {
                "name": tool_name,
                "arguments": arguments,
            })
            # 提取文本内容
            contents = result.get("content", [])
            texts = []
            for c in contents:
                if isinstance(c, dict) and c.get("type") == "text":
                    texts.append(c["text"])
                elif isinstance(c, str):
                    texts.append(c)
            return "\n".join(texts) if texts else json.dumps(result, indent=2)
        except Exception as e:
            return f"Error calling {self.name}.{tool_name}: {e}"

    def close(self):
        """关闭子进程"""
        self.active = False
        if self._proc:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=5)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass


class MCPManager:
    """MCP 管理器：配置加载、多 server 管理、工具注册与路由"""

    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.servers: dict[str, MCPServer] = {}
        # full_name -> (server_name, tool_name)
        self.tool_map: dict[str, tuple[str, str]] = {}

    def load_config(self) -> dict:
        """步骤 1：读取 mcp.json 配置"""
        if not self.config_path.exists():
            return {}
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("mcpServers", {})
        except Exception as e:
            print(f"  [MCP] Failed to load config: {e}")
            return {}

    def connect_all(self):
        """步骤 2-5：校验配置、启动所有 server、握手、发现工具"""
        config = self.load_config()
        if not config:
            return

        workdir = str(self.config_path.parent)
        for name, sc in config.items():
            command = sc.get("command", "")
            if not command:
                print(f"  [MCP] Skipping '{name}': no command")
                continue

            server = MCPServer(
                name=name,
                command=command,
                args=sc.get("args", []),
                env=sc.get("env", {}),
                transport=sc.get("transport", "stdio"),
                cwd=workdir,
                connect_timeout=120 if not command.endswith((".py", ".exe")) else 60,
            )
            if server.connect():
                self.servers[name] = server
                for tool in server.tools:
                    full_name = f"mcp_{name}_{tool['name']}"
                    self.tool_map[full_name] = (name, tool["name"])

        total = len(self.tool_map)
        if total:
            print(f"  [MCP] Total: {len(self.servers)} server(s), {total} tool(s)")

    def get_tool_definitions(self) -> list:
        """将 MCP 工具转为 OpenAI function calling 格式"""
        defs = []
        for full_name, (sname, tname) in self.tool_map.items():
            server = self.servers[sname]
            tool_def = next((t for t in server.tools if t["name"] == tname), None)
            if not tool_def:
                continue
            defs.append({
                "type": "function",
                "function": {
                    "name": full_name,
                    "description": f"[MCP:{sname}] {tool_def.get('description', '')}",
                    "parameters": tool_def.get("inputSchema", {"type": "object", "properties": {}}),
                }
            })
        return defs

    def call_tool(self, full_name: str, arguments: dict) -> str:
        """步骤 7：路由并调用 MCP 工具"""
        mapping = self.tool_map.get(full_name)
        if not mapping:
            return f"Error: Unknown MCP tool '{full_name}'"
        sname, tname = mapping
        server = self.servers.get(sname)
        if not server or not server.active:
            return f"Error: MCP server '{sname}' is not active"
        return server.call_tool(tname, arguments)

    def close_all(self):
        """清理所有连接"""
        for server in self.servers.values():
            server.close()
        self.servers.clear()
        self.tool_map.clear()
