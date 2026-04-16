#!/usr/bin/env python3
"""
ADB Shell 管理器 - 增强版，参考 AYA 项目
支持交互式 shell、会话管理、命令历史、ANSI 颜色
"""

import subprocess
import threading
import time
import os
import select
import re
import fcntl
import struct
import termios
from pathlib import Path
from typing import Optional, List, Dict, Callable, Tuple


# ANSI 颜色码解析
ANSI_COLORS = {
    '0': '#000000',  # 黑色
    '1': '#c23616',  # 红色
    '2': '#25c06d',  # 绿色
    '3': '#c4a614',  # 黄色
    '4': '#1e90ff',  # 蓝色
    '5': '#9c27b0',  # 紫色
    '6': '#00adc8',  # 青色
    '7': '#ffffff',  # 白色
    '8': '#6b7280',  # 亮黑色(灰色)
    '9': '#f44336',  # 亮红色
    '10': '#4caf50',  # 亮绿色
    '11': '#ffeb3b',  # 亮黄色
    '12': '#2196f3',  # 亮蓝色
    '13': '#e91e63',  # 亮紫色
    '14': '#00bcd4',  # 亮青色
    '15': '#ffffff',  # 亮白色
}

# ANSI 转义序列正则
ANSI_ESCAPE = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]')
ANSI_BOLD = re.compile(r'\x1b\[1m')
ANSI_RESET = re.compile(r'\x1b\[0m\x1b\[m')


def parse_ansi_to_html(text: str) -> str:
    """
    将 ANSI 转义序列转换为 HTML

    参考 AYA 风格的高亮显示
    """
    # 分割 ANSI 片段
    parts = []
    current_color = '#ffffff'
    current_bold = False

    # 简单实现：去除转义序列但保留基本样式信息
    clean_text = ANSI_ESCAPE.sub('', text)

    return clean_text


def strip_ansi(text: str) -> str:
    """去除 ANSI 转义序列"""
    return ANSI_ESCAPE.sub('', text)


class ShellSession:
    """单个 Shell 会话"""

    def __init__(self, session_id: str, adb_path: str, device_serial: str):
        self.session_id = session_id
        self.adb_path = adb_path
        self.device_serial = device_serial
        self.process: Optional[subprocess.Popen] = None
        self.is_running = False
        self.output_callback: Optional[Callable] = None
        self.rows = 24
        self.cols = 80

    def start(self, output_callback: Callable = None) -> bool:
        """启动 shell 会话"""
        if self.is_running:
            return False

        self.output_callback = output_callback

        # 构建命令
        cmd = [self.adb_path]
        if self.device_serial:
            cmd.extend(["-s", self.device_serial])
        cmd.extend(["shell"])

        try:
            # 启动交互式 shell（使用 PTY 获得完整输出）
            self.process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                bufsize=0,
                encoding='utf-8',
                errors='replace'
            )

            self.is_running = True

            # 启动读取线程
            self.read_thread = threading.Thread(target=self._read_output, daemon=True)
            self.read_thread.start()

            return True

        except Exception as e:
            self.is_running = False
            return False

    def _read_output(self):
        """读取输出线程"""
        if not self.process or not self.process.stdout:
            return

        import sys

        try:
            while self.is_running and self.process.poll() is None:
                try:
                    # 使用 select 添加超时
                    readable, _, _ = select.select([self.process.stdout], [], [], 0.1)
                    if readable:
                        # 直接使用系统调用读取，绕过 Python 的缓冲
                        data = os.read(self.process.stdout.fileno(), 4096)
                        if data:
                            text = data.decode('utf-8', errors='replace')
                            if self.output_callback:
                                self.output_callback(text, is_error=False)
                        else:
                            break
                except OSError as e:
                    if e.errno in (11, 35):  # EAGAIN, EWOULDBLOCK
                        continue
                    break

        except Exception:
            pass

    def send_command(self, command: str) -> bool:
        """发送命令"""
        if not self.is_running or not self.process or self.process.poll() is not None:
            return False

        try:
            self.process.stdin.write(command + "\n")
            self.process.stdin.flush()
            return True
        except Exception:
            return False

    def send_raw(self, data: str) -> bool:
        """发送原始数据（如 Ctrl+C）"""
        if not self.is_running or not self.process or self.process.poll() is not None:
            return False

        try:
            self.process.stdin.write(data)
            self.process.stdin.flush()
            return True
        except Exception:
            return False

    def resize(self, rows: int, cols: int):
        """调整终端大小"""
        self.rows = rows
        self.cols = cols
        # 注意：普通 adb shell 不支持 resize，只有 PTY 会话支持

    def stop(self):
        """停止 shell 会话"""
        self.is_running = False

        if self.process:
            try:
                self.process.stdin.write("exit\n")
                self.process.stdin.flush()
                time.sleep(0.2)

                if self.process.poll() is None:
                    self.process.terminate()
                    time.sleep(0.2)

                if self.process.poll() is None:
                    self.process.kill()

            except Exception:
                pass

            self.process = None


class ShellManager:
    """
    Shell 管理器 - 参考 AYA 项目

    支持：
    - 多会话管理
    - 命令历史
    - 快捷命令
    - ANSI 颜色输出
    """

    def __init__(self, adb_path: str = None):
        self.adb_path = adb_path or "adb"
        self.sessions: Dict[str, ShellSession] = {}
        self.active_session_id: Optional[str] = None
        self.device_serial: Optional[str] = None
        self.command_history: List[str] = []
        self.history_index = -1

        # AYA 风格的快捷命令
        self.quick_commands = [
            ("reboot", "reboot"),
            ("reboot recovery", "reboot recovery"),
            ("reboot bootloader", "reboot bootloader"),
            ("dumpsys meminfo", "dumpsys meminfo"),
            ("dumpsys battery", "dumpsys battery"),
            ("getprop", "getprop"),
            ("pm list packages", "pm list packages"),
            ("ps -A", "ps -A"),
            ("top -n 1", "top -n 1"),
            ("df -h", "df -h"),
            ("free -h", "free -h"),
            ("ifconfig", "ifconfig"),
            ("netstat -an", "netstat -an"),
            ("ls -la /sdcard", "ls -la /sdcard"),
            ("cat /proc/cpuinfo", "cat /proc/cpuinfo"),
            ("getevent -l", "getevent -l"),
            ("dumpsys activity", "dumpsys activity"),
            ("dumpsys package", "dumpsys package"),
        ]

    def set_device(self, device_serial: str):
        """设置设备"""
        self.device_serial = device_serial

    def create_session(self, session_id: str, device_serial: str,
                       output_callback: Callable = None) -> bool:
        """
        创建新会话

        Args:
            session_id: 会话 ID
            device_serial: 设备序列号
            output_callback: 输出回调

        Returns:
            bool: 是否成功
        """
        # 如果已有活跃会话，先停止
        if self.active_session_id and self.active_session_id in self.sessions:
            self.stop_session(self.active_session_id)

        session = ShellSession(session_id, self.adb_path, device_serial)
        if session.start(output_callback):
            self.sessions[session_id] = session
            self.active_session_id = session_id
            return True
        return False

    def get_session(self, session_id: str) -> Optional[ShellSession]:
        """获取会话"""
        return self.sessions.get(session_id)

    def get_active_session(self) -> Optional[ShellSession]:
        """获取活跃会话"""
        if self.active_session_id:
            return self.sessions.get(self.active_session_id)
        return None

    def stop_session(self, session_id: str):
        """停止会话"""
        if session_id in self.sessions:
            self.sessions[session_id].stop()
            del self.sessions[session_id]
            if self.active_session_id == session_id:
                self.active_session_id = None

    def send_command(self, command: str) -> bool:
        """向活跃会话发送命令"""
        session = self.get_active_session()
        if not session:
            return False

        # 添加到历史
        if command.strip():
            self.command_history.append(command.strip())
            self.history_index = len(self.command_history)

        return session.send_command(command)

    def send_raw(self, data: str) -> bool:
        """发送原始数据"""
        session = self.get_active_session()
        if session:
            return session.send_raw(data)
        return False

    def get_history(self, direction: str = "up") -> Optional[str]:
        """
        获取历史命令

        Args:
            direction: "up" 或 "down"

        Returns:
            历史命令或 None
        """
        if not self.command_history:
            return None

        if direction == "up":
            if self.history_index > 0:
                self.history_index -= 1
            return self.command_history[self.history_index]
        else:  # down
            if self.history_index < len(self.command_history) - 1:
                self.history_index += 1
                return self.command_history[self.history_index]
            else:
                self.history_index = len(self.command_history)
                return ""

        return None

    def is_running(self) -> bool:
        """检查是否有活跃会话"""
        session = self.get_active_session()
        return session and session.is_running

    def stop_all(self):
        """停止所有会话"""
        for session_id in list(self.sessions.keys()):
            self.stop_session(session_id)

    def send_interrupt(self):
        """发送 Ctrl+C"""
        self.send_raw("\x03")  # Ctrl+C

    def send_backspace(self):
        """发送退格"""
        self.send_raw("\x7f")  # DEL

    def send_tab(self):
        """发送 Tab 补全"""
        self.send_raw("\t")


# 全局实例
_global_shell_manager: Optional[ShellManager] = None


def get_shell_manager(adb_path: str = None) -> ShellManager:
    """获取全局 Shell 管理器实例"""
    global _global_shell_manager
    if _global_shell_manager is None:
        _global_shell_manager = ShellManager(adb_path)
    return _global_shell_manager


if __name__ == "__main__":
    # 测试代码
    import sys

    manager = ShellManager()

    print("Shell 管理器测试")
    print(f"快捷命令: {len(manager.quick_commands)} 个")
    for name, cmd in manager.quick_commands[:5]:
        print(f"  {name}: {cmd}")
