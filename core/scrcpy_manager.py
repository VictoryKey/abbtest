#!/usr/bin/env python3
"""
scrcpy 管理器 - 集成 scrcpy 屏幕镜像和控制功能
支持 macOS, Linux, Windows
"""

import os
import sys
import subprocess
import threading
import time
import platform
import re
import shutil
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class ScrcpyOptions:
    """scrcpy 配置选项"""
    # 连接选项
    serial: str = None  # 设备序列号
    select_usb: bool = False
    select_tcpip: bool = False
    tcpip: str = None  # e.g., "192.168.1.100:5555"

    # 显示选项
    window_title: str = "ADB Assistant - scrcpy"
    always_on_top: bool = False
    fullscreen: bool = False
    startMaximized: bool = False
    disableScreen: bool = False  # 禁用屏幕

    # 编码选项
    video_codec: str = "h264"  # h264, h265, av1
    video_bit_rate: int = 8000000
    max_size: int = 0  # 0 = 不限制
    max_fps: int = 0  # 0 = 不限制
    lock_video_orientation: int = -1  # -1 = 不锁定

    # 音频选项 (Android 11+)
    audio: bool = False
    audio_bit_rate: int = 128000
    audio_codec: str = "opus"

    # 控制选项
    turn_screen_off: bool = False
    show_touches: bool = False
    stay_awake: bool = False
    file_paste: bool = False
    clipboard_auto_sync: bool = True

    # 显示选项
    display_id: int = 0
    show_display: bool = False  # 显示设备信息

    # 录制选项
    record: str = None  # 录制保存路径
    record_format: str = "mp4"  # mp4, mkv, webm

    # 性能选项
    low_latency: bool = False
    buffer_ms: int = 0  # 0 = 默认

    # 其他选项
    legacy_paste: bool = False
    power_off_on_close: bool = False
    vlan_local: bool = False  # --v4l2-sink (Linux only)


class ScrcpyManager:
    """scrcpy 管理器"""

    def __init__(self, adb_path: str = None):
        self.adb_path = adb_path or self._find_adb()
        self.scrcpy_path = None
        self.scrcpy_app = None  # macOS scrcpy.app 路径
        self.process = None
        self.is_running = False
        self.device_serial = None

        # 检测 scrcpy
        self._detect_scrcpy()

    def _find_adb(self) -> str:
        """查找 ADB 可执行文件"""
        adb_path = shutil.which("adb")
        if adb_path:
            return adb_path

        # 常见路径
        common_paths = [
            "/usr/local/bin/adb",
            "/usr/bin/adb",
            "/opt/homebrew/bin/adb",
            str(Path.home() / "Library/Android/sdk/platform-tools/adb"),
        ]

        for path in common_paths:
            if Path(path).exists():
                return path

        return "adb"  # 默认使用 PATH 中的 adb

    def _detect_scrcpy(self) -> bool:
        """检测 scrcpy 是否安装"""
        system = platform.system()

        # macOS: 优先检查系统安装的 scrcpy.app
        if system == "Darwin":
            # 1. 检查 /Applications/scrcpy.app
            app_path = "/Applications/scrcpy.app"
            if Path(app_path).exists():
                self.scrcpy_path = f"{app_path}/Contents/MacOS/scrcpy"
                self.scrcpy_app = app_path  # 记录 app 路径
                return True

            # 2. 检查 Homebrew 安装
            scrcpy_path = shutil.which("scrcpy")
            if scrcpy_path:
                self.scrcpy_path = scrcpy_path
                self.scrcpy_app = None
                return True

            # 3. 检查打包版本
            bundled = "/Users/bam/Tools/scrcpy-macos-aarch64-v3.3.4/scrcpy"
            if Path(bundled).exists():
                self.scrcpy_path = bundled
                self.scrcpy_app = None
                return True

            return False

        # 其他系统: 检查 PATH 和常见位置
        scrcpy_path = shutil.which("scrcpy")
        if scrcpy_path:
            self.scrcpy_path = scrcpy_path
            self.scrcpy_app = None
            return True

        # Linux/Windows 常见位置
        common_locations = []
        if system == "Linux":
            common_locations = ["/usr/bin/scrcpy", "/usr/local/bin/scrcpy", "~/.local/bin/scrcpy"]
        elif system == "Windows":
            common_locations = ["C:\\scrcpy\\scrcpy.exe", os.path.expandvars("%USERPROFILE%\\scrcpy\\scrcpy.exe")]

        for loc in common_locations:
            expanded = os.path.expanduser(loc)
            if Path(expanded).exists():
                self.scrcpy_path = expanded
                self.scrcpy_app = None
                return True

        return False

    def is_scrcpy_available(self) -> bool:
        """检查 scrcpy 是否可用"""
        return self._detect_scrcpy()

    def get_scrcpy_version(self) -> Optional[str]:
        """获取 scrcpy 版本"""
        if not self.scrcpy_path:
            if not self._detect_scrcpy():
                return None

        try:
            result = subprocess.run(
                [self.scrcpy_path, "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass
        return None

    def install_scrcpy(self) -> Dict:
        """
        提供 scrcpy 安装指导

        Returns:
            dict: 安装指导信息
        """
        system = platform.system()
        install_info = {
            "system": system,
            "available": self.is_scrcpy_available(),
            "version": self.get_scrcpy_version(),
            "path": self.scrcpy_path,
            "instructions": []
        }

        if install_info["available"]:
            return install_info

        # 根据系统提供安装指导
        if system == "Darwin":
            install_info["instructions"] = [
                "方式1: Homebrew (推荐)",
                "  brew install scrcpy",
                "",
                "方式2: MacPorts",
                "  sudo port install scrcpy",
                "",
                "方式3: 手动安装",
                "  1. 下载 scrcpy-macos: https://github.com/Genymobile/scrcpy/releases",
                "  2. 解压并将 scrcpy 放入 /Applications/",
                "  3. 确保 ADB 在 PATH 中: brew install android-platform-tools",
            ]
        elif system == "Linux":
            install_info["instructions"] = [
                "方式1: apt (Ubuntu/Debian)",
                "  sudo apt install scrcpy",
                "",
                "方式2: snap",
                "  sudo snap install scrcpy",
                "",
                "方式3: Fedora",
                "  sudo dnf install scrcpy",
                "",
                "方式4: 手动编译",
                "  https://github.com/Genymobile/scrcpy/blob/master/doc/linux.md",
            ]
        elif system == "Windows":
            install_info["instructions"] = [
                "方式1: winget (推荐)",
                "  winget install scrcpy",
                "",
                "方式2: Chocolatey",
                "  choco install scrcpy",
                "",
                "方式3: Scoop",
                "  scoop install scrcpy",
                "",
                "方式4: 手动安装",
                "  1. 下载 scrcpy-windows: https://github.com/Genymobile/scrcpy/releases",
                "  2. 解压到任意目录",
                "  3. 确保 ADB 在 PATH 中",
            ]

        return install_info

    def build_scrcpy_command(self, options: ScrcpyOptions = None) -> Tuple[List[str], str]:
        """
        构建 scrcpy 命令

        Args:
            options: scrcpy 配置选项

        Returns:
            tuple: (命令列表, 描述字符串)
        """
        if options is None:
            options = ScrcpyOptions()

        cmd = [self.scrcpy_path]

        # 连接选项
        if options.serial:
            cmd.extend(["--serial", options.serial])
        elif options.select_usb:
            cmd.append("--select-usb")
        elif options.select_tcpip:
            cmd.append("--select-tcpip")
        elif options.tcpip:
            cmd.extend(["--tcpip", options.tcpip])

        # 显示选项
        if options.window_title:
            cmd.extend(["--window-title", options.window_title])
        if options.always_on_top:
            cmd.append("--always-on-top")
        if options.fullscreen:
            cmd.append("--fullscreen")
        if options.startMaximized:
            cmd.append("--start-maximized")
        if options.disableScreen:
            cmd.append("--disable-screen")

        # 编码选项
        if options.video_codec and options.video_codec != "h264":
            cmd.extend(["--video-codec", options.video_codec])
        if options.video_bit_rate and options.video_bit_rate != 8000000:
            cmd.extend(["--video-bit-rate", str(options.video_bit_rate)])
        if options.max_size:
            cmd.extend(["--max-size", str(options.max_size)])
        if options.max_fps:
            cmd.extend(["--max-fps", str(options.max_fps)])
        if options.lock_video_orientation != -1:
            cmd.extend(["--lock-video-orientation", str(options.lock_video_orientation)])

        # 音频选项
        if options.audio:
            cmd.append("--audio")
        if options.audio_bit_rate and options.audio_bit_rate != 128000:
            cmd.extend(["--audio-bit-rate", str(options.audio_bit_rate)])
        if options.audio_codec:
            cmd.extend(["--audio-codec", options.audio_codec])

        # 控制选项
        if options.turn_screen_off:
            cmd.append("--turn-screen-off")
        if options.show_touches:
            cmd.append("--show-touches")
        if options.stay_awake:
            cmd.append("--stay-awake")
        if options.file_paste:
            cmd.append("--file-paste")
        if not options.clipboard_auto_sync:
            cmd.append("--no-clipboard-auto-sync")

        # 显示选项
        if options.display_id:
            cmd.extend(["--display", str(options.display_id)])
        if options.show_display:
            cmd.append("--show-display")

        # 录制选项
        if options.record:
            if options.record_format:
                cmd.extend(["--record", options.record, "--record-format", options.record_format])
            else:
                cmd.extend(["--record", options.record])

        # 性能选项
        if options.low_latency:
            cmd.append("--low-latency")
        if options.buffer_ms:
            cmd.extend(["--buffer-ms", str(options.buffer_ms)])

        # 其他选项
        if options.legacy_paste:
            cmd.append("--legacy-paste")
        if options.power_off_on_close:
            cmd.append("--power-off-on-close")
        if options.vlan_local:
            cmd.append("--v4l2-sink")

        # 生成描述
        desc_parts = []
        if options.serial:
            desc_parts.append(f"设备: {options.serial}")
        if options.fullscreen:
            desc_parts.append("全屏")
        if options.always_on_top:
            desc_parts.append("置顶")
        if options.record:
            desc_parts.append(f"录制: {options.record}")
        if options.turn_screen_off:
            desc_parts.append("关闭屏幕")
        if options.show_touches:
            desc_parts.append("显示触摸")

        desc = ", ".join(desc_parts) if desc_parts else "默认配置"

        return cmd, desc

    def start(self, options: ScrcpyOptions = None, device_serial: str = None,
              callback=None, error_callback=None) -> Dict:
        """
        启动 scrcpy

        Args:
            options: scrcpy 配置选项
            device_serial: 设备序列号
            callback: 启动成功回调
            error_callback: 错误回调

        Returns:
            dict: 启动结果
        """
        if self.is_running:
            return {
                "success": False,
                "error": "scrcpy 已在运行中"
            }

        if not self.is_scrcpy_available():
            install_info = self.install_scrcpy()
            return {
                "success": False,
                "error": "scrcpy 未安装",
                "install_info": install_info
            }

        # 设置设备序列号
        if device_serial:
            if options is None:
                options = ScrcpyOptions()
            options.serial = device_serial

        # 设置窗口标题
        if options and not options.window_title:
            options.window_title = "ADB Assistant - scrcpy"

        cmd, desc = self.build_scrcpy_command(options)

        try:
            # macOS 上使用 open 命令启动 scrcpy.app
            if platform.system() == "Darwin" and self.scrcpy_app:
                # 使用 open 启动 scrcpy.app，参数通过 --args 传递
                open_cmd = ["open", "-a", self.scrcpy_app, "--args"]
                open_cmd.extend(cmd[1:])  # 跳过 scrcpy 路径本身

                self.process = subprocess.Popen(
                    open_cmd,
                    start_new_session=True
                )

                result = {
                    "success": True,
                    "command": " ".join(open_cmd),
                    "description": desc,
                    "pid": self.process.pid,
                    "message": f"scrcpy 已启动 ({desc})"
                }
            else:
                # 其他系统或命令行 scrcpy
                env = os.environ.copy()
                adb_dir = str(Path(self.adb_path).parent)
                if adb_dir not in env.get('PATH', ''):
                    env['PATH'] = f"{adb_dir}:{env.get('PATH', '')}"

                if self.scrcpy_path:
                    scrcpy_dir = str(Path(self.scrcpy_path).parent)
                    if scrcpy_dir not in env.get('PATH', ''):
                        env['PATH'] = f"{scrcpy_dir}:{env.get('PATH', '')}"

                self.process = subprocess.Popen(
                    cmd,
                    env=env,
                    start_new_session=True
                )

                result = {
                    "success": True,
                    "command": " ".join(cmd),
                    "description": desc,
                    "pid": self.process.pid,
                    "message": f"scrcpy 已启动 ({desc})"
                }

            self.is_running = True
            self.device_serial = device_serial

            if callback:
                callback(result)

            return result

        except FileNotFoundError:
            self.is_running = False
            error_msg = f"scrcpy 可执行文件未找到: {self.scrcpy_path}"
            if error_callback:
                error_callback({"success": False, "error": error_msg})
            return {
                "success": False,
                "error": error_msg
            }
        except Exception as e:
            self.is_running = False
            error_msg = f"启动 scrcpy 失败: {str(e)}"
            if error_callback:
                error_callback({"success": False, "error": error_msg})
            return {
                "success": False,
                "error": error_msg
            }

    def stop(self) -> Dict:
        """停止 scrcpy"""
        if not self.is_running:
            return {
                "success": False,
                "error": "scrcpy 未在运行"
            }

        try:
            if self.process:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()

            self.process = None
            self.is_running = False
            self.device_serial = None

            return {
                "success": True,
                "message": "scrcpy 已停止"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    def is_alive(self) -> bool:
        """检查 scrcpy 进程是否存活"""
        if not self.is_running or not self.process:
            return False

        return self.process.poll() is None

    def get_status(self) -> Dict:
        """获取 scrcpy 状态"""
        return {
            "available": self.is_scrcpy_available(),
            "version": self.get_scrcpy_version(),
            "path": self.scrcpy_path,
            "running": self.is_running,
            "alive": self.is_alive(),
            "device_serial": self.device_serial,
            "pid": self.process.pid if self.process else None
        }

    def get_device_screen_info(self) -> List[Dict]:
        """
        获取设备屏幕信息

        Returns:
            list: 屏幕信息列表
        """
        try:
            # 使用 dumpsys display 获取屏幕信息
            result = subprocess.run(
                [self.adb_path, "-s", self.device_serial, "shell", "dumpsys", "display"],
                capture_output=True,
                text=True,
                timeout=10
            )

            displays = []
            if result.returncode == 0:
                output = result.stdout
                # 解析显示信息
                # mDisplayId=0, mDisplayName="Built-in Screen", ...
                display_pattern = re.compile(r'mDisplayId=(\d+).*?mDisplayName="([^"]+)"', re.DOTALL)
                for match in display_pattern.finditer(output):
                    displays.append({
                        "id": int(match.group(1)),
                        "name": match.group(2)
                    })

            return displays
        except Exception:
            return []

    def set_screen_orientation(self, mode: str = "auto") -> Dict:
        """
        设置屏幕方向

        Args:
            mode: auto, portrait, landscape, 0, 90, 180, 270
        """
        if not self.device_serial:
            return {"success": False, "error": "未连接设备"}

        cmd_map = {
            "auto": "content insert --uri content://settings/system --bind name:s:user_rotation --bind value:i:0",
            "portrait": "content insert --uri content://settings/system --bind name:s:accelerometer_rotation --bind value:i:0",
            "landscape": "content insert --uri content://settings/system --bind name:s:accelerometer_rotation --bind value:i:0 && content insert --uri content://settings/system --bind name:s:user_rotation --bind value:i:1",
        }

        if mode not in cmd_map:
            return {"success": False, "error": f"未知模式: {mode}"}

        try:
            result = subprocess.run(
                [self.adb_path, "-s", self.device_serial, "shell", cmd_map[mode]],
                capture_output=True,
                text=True,
                timeout=5
            )

            return {
                "success": result.returncode == 0,
                "message": result.stdout or result.stderr
            }
        except Exception as e:
            return {"success": False, "error": str(e)}


def get_quick_options() -> Dict[str, ScrcpyOptions]:
    """获取预设的 scrcpy 配置"""
    return {
        "默认": ScrcpyOptions(
            window_title="ADB Assistant - scrcpy",
            video_bit_rate=8000000,
            max_size=0,
        ),
        "低延迟": ScrcpyOptions(
            window_title="ADB Assistant - scrcpy (低延迟)",
            video_bit_rate=8000000,
            low_latency=True,
            buffer_ms=0,
        ),
        "高质量": ScrcpyOptions(
            window_title="ADB Assistant - scrcpy (高质量)",
            video_bit_rate=16000000,
            max_size=0,
            max_fps=60,
        ),
        "低流量": ScrcpyOptions(
            window_title="ADB Assistant - scrcpy (低流量)",
            video_bit_rate=2000000,
            max_size=720,
        ),
        "全屏": ScrcpyOptions(
            window_title="ADB Assistant - scrcpy (全屏)",
            fullscreen=True,
        ),
        "置顶": ScrcpyOptions(
            window_title="ADB Assistant - scrcpy (置顶)",
            always_on_top=True,
        ),
        "关闭屏幕": ScrcpyOptions(
            window_title="ADB Assistant - scrcpy",
            turn_screen_off=True,
            show_touches=False,
        ),
        "录制模式": ScrcpyOptions(
            window_title="ADB Assistant - scrcpy (录制)",
            video_bit_rate=8000000,
            record="screenrecord.mp4",
            record_format="mp4",
        ),
    }


if __name__ == "__main__":
    print("🔍 ADB Assistant - scrcpy 管理器")
    print("=" * 50)

    manager = ScrcpyManager()

    # 检查 scrcpy 状态
    print(f"\n📱 scrcpy 状态:")
    print(f"   可用: {'是' if manager.is_scrcpy_available() else '否'}")
    print(f"   版本: {manager.get_scrcpy_version() or '未知'}")
    print(f"   路径: {manager.scrcpy_path or '未找到'}")

    if not manager.is_scrcpy_available():
        print("\n📦 安装指导:")
        info = manager.install_scrcpy()
        for line in info["instructions"]:
            print(f"   {line}")

    print("\n⚙️  预设配置:")
    presets = get_quick_options()
    for name in presets:
        print(f"   - {name}")

    print("\n💡 使用方法:")
    print("   from core.scrcpy_manager import ScrcpyManager, get_quick_options")
    print("   ")
    print("   manager = ScrcpyManager()")
    print("   options = get_quick_options()['默认']")
    print("   manager.start(options, device_serial='设备序列号')")
