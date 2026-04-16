#!/usr/bin/env python3
"""
HTTP 文件服务器 - 参考 AYA 项目
用于在设备和我们电脑之间传输文件
"""

import os
import threading
import socket
from pathlib import Path
from typing import Optional, Callable
from http.server import HTTPServer, SimpleHTTPRequestHandler
import logging

logger = logging.getLogger(__name__)


class FileServerHandler(SimpleHTTPRequestHandler):
    """自定义文件服务器处理器"""

    def __init__(self, *args, directory: str = None, **kwargs):
        self.server_directory = directory
        super().__init__(*args, directory=directory, **kwargs)

    def log_message(self, format, *args):
        """重写日志方法"""
        logger.info(f"{self.client_address[0]} - {format % args}")

    def do_GET(self):
        """处理 GET 请求"""
        # 安全检查：只允许访问指定目录
        if self.server_directory:
            safe_path = os.path.abspath(os.path.join(
                self.server_directory,
                self.path.lstrip('/')
            ))
            if not safe_path.startswith(os.path.abspath(self.server_directory)):
                self.send_error(403, "Forbidden")
                return
        super().do_GET()


class LocalFileServer:
    """本地文件服务器（参考 AYA 的 HttpFileServer）"""

    def __init__(self, port: int = 9001, directory: str = None):
        """
        初始化文件服务器

        Args:
            port: 端口号
            directory: 服务目录
        """
        self.port = port
        self.directory = directory or str(Path.cwd())
        self.server: Optional[HTTPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.running = False

    def start(self) -> dict:
        """
        启动文件服务器

        Returns:
            dict: 启动结果
        """
        if self.running:
            return {"success": False, "error": "服务器已在运行"}

        # 尝试绑定端口
        for attempt_port in range(self.port, self.port + 100):
            try:
                self.server = HTTPServer(
                    ('127.0.0.1', attempt_port),
                    lambda *args, **kwargs: FileServerHandler(
                        *args, directory=self.directory, **kwargs
                    )
                )
                self.port = attempt_port
                break
            except OSError:
                continue
        else:
            return {"success": False, "error": "无法找到可用端口"}

        self.running = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        return {
            "success": True,
            "port": self.port,
            "directory": self.directory,
            "url": f"http://127.0.0.1:{self.port}"
        }

    def stop(self):
        """停止文件服务器"""
        if self.server:
            self.server.shutdown()
            self.server = None
        self.running = False

    def is_running(self) -> bool:
        """检查服务器是否运行"""
        return self.running


class DeviceFileServer:
    """
    设备端文件服务器（运行在 Android 设备上）
    使用 Python 的 http.server 模块
    """

    def __init__(self, adb_manager):
        self.adb = adb_manager
        self.port = 8080
        self.process = None

    def start(self, device_directory: str, port: int = 8080) -> dict:
        """
        在设备上启动 HTTP 文件服务器

        Args:
            device_directory: 设备上要服务的目录
            port: 端口号

        Returns:
            dict: 启动结果
        """
        self.port = port

        # 检查设备上是否有 Python
        check_result = self.adb.execute_command(
            f"shell which python3 || which python",
            shell=False
        )

        has_python = check_result.get("success") and (
            "python" in check_result.get("output", "").lower()
        )

        if not has_python:
            return {
                "success": False,
                "error": "设备上没有 Python，无法启动文件服务器"
            }

        # 启动 HTTP 服务器
        # 使用 SimpleHTTPServer 或 http.server
        server_cmd = (
            f"shell cd {device_directory} && python3 -m http.server {port} &"
        )

        result = self.adb.execute_command(server_cmd, shell=False)

        if result.get("success"):
            # 等待服务器启动
            import time
            time.sleep(1)

            # 检查服务器是否运行
            check = self.adb.execute_command(
                f"shell ps -A | grep 'http.server'",
                shell=True
            )

            if check.get("success") and 'http.server' in check.get("output", ""):
                return {
                    "success": True,
                    "port": port,
                    "device_directory": device_directory,
                    "message": f"设备服务器已启动，可通过 http://<设备IP>:{port} 访问"
                }

        return {
            "success": False,
            "error": result.get("error", "启动失败")
        }

    def stop(self) -> dict:
        """停止设备上的 HTTP 服务器"""
        result = self.adb.execute_command(
            "shell pkill -f 'http.server'",
            shell=True
        )

        return {
            "success": result.get("success"),
            "message": "设备服务器已停止" if result.get("success") else "停止失败"
        }


# 全局文件服务器实例
_file_server: Optional[LocalFileServer] = None


def get_local_file_server() -> LocalFileServer:
    """获取全局文件服务器实例"""
    global _file_server
    if _file_server is None:
        _file_server = LocalFileServer()
    return _file_server


def start_file_server(directory: str = None, port: int = 9001) -> dict:
    """
    启动本地文件服务器

    Args:
        directory: 服务目录
        port: 端口

    Returns:
        dict: 启动结果
    """
    server = get_local_file_server()
    if server.running:
        return {
            "success": True,
            "port": server.port,
            "url": f"http://127.0.0.1:{server.port}",
            "message": "服务器已在运行"
        }

    return server.start()


def stop_file_server():
    """停止本地文件服务器"""
    global _file_server
    if _file_server:
        _file_server.stop()


if __name__ == "__main__":
    print("文件服务器测试")
    server = LocalFileServer(directory="/tmp")
    result = server.start()
    print(f"启动结果: {result}")

    if result["success"]:
        print(f"服务中: {result['url']}")
        input("按 Enter 停止...")
        server.stop()
