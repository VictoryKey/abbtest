#!/usr/bin/env python3
"""
ADB管理器 - 处理ADB命令执行和设备连接
"""

import subprocess
import threading
import time
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import re


class ADBManager:
    """ADB命令和设备管理"""
    
    def __init__(self, adb_path: str = None):
        """
        初始化ADB管理器
        
        Args:
            adb_path: ADB可执行文件路径，如为None则自动查找
        """
        self.adb_path = adb_path or self._find_adb()
        self.current_device = None
        self.devices = []
        self.is_root = False
        
    def _find_adb(self) -> str:
        """查找ADB可执行文件"""
        import shutil
        adb_path = shutil.which("adb")
        if adb_path:
            return adb_path
        
        # 尝试常见路径
        common_paths = [
            "/usr/local/bin/adb",
            "/usr/bin/adb",
            "/opt/homebrew/bin/adb",
            str(Path.home() / "Library/Android/sdk/platform-tools/adb"),
        ]
        
        for path in common_paths:
            if Path(path).exists():
                return path
        
        raise FileNotFoundError("未找到ADB可执行文件")
    
    def execute_command(self, 
                       command: str, 
                       device_id: str = None,
                       timeout: int = 30,
                       shell: bool = False) -> Dict:
        """
        执行ADB命令
        
        Args:
            command: ADB命令（不含adb前缀）
            device_id: 设备ID，如为None则使用当前设备
            timeout: 超时时间（秒）
            shell: 是否在设备shell中执行
            
        Returns:
            dict: {
                "success": bool,
                "output": str,
                "error": str,
                "returncode": int
            }
        """
        # 构建完整命令
        cmd_parts = [self.adb_path]
        
        # 指定设备
        target_device = device_id or self.current_device
        if target_device:
            cmd_parts.extend(["-s", target_device])
        
        # 添加命令
        if shell:
            cmd_parts.extend(["shell", command])
        else:
            # 分割命令，因为 adb install 等命令需要多个参数
            cmd_parts.extend(command.split())
        
        try:
            result = subprocess.run(
                cmd_parts,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                timeout=timeout
            )
            
            return {
                "success": result.returncode == 0,
                "output": result.stdout.strip(),
                "error": result.stderr.strip(),
                "returncode": result.returncode,
                "command": " ".join(cmd_parts)
            }
            
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "output": "",
                "error": f"命令执行超时 ({timeout}秒)",
                "returncode": -1,
                "command": " ".join(cmd_parts)
            }
        except Exception as e:
            return {
                "success": False,
                "output": "",
                "error": str(e),
                "returncode": -1,
                "command": " ".join(cmd_parts)
            }
    
    def get_devices(self) -> List[Dict]:
        """
        获取已连接设备列表
        
        Returns:
            list: 设备信息字典列表
        """
        result = self.execute_command("devices")
        if not result["success"]:
            return []
        
        devices = []
        lines = result["output"].strip().split('\n')
        
        for line in lines[1:]:  # 跳过第一行标题
            if line.strip():
                parts = line.split('\t')
                if len(parts) >= 2:
                    device_id = parts[0].strip()
                    status = parts[1].strip()
                    
                    # 获取设备详细信息
                    device_info = {
                        "id": device_id,
                        "status": status,
                        "type": "usb" if "usb" in status.lower() else "wifi"
                    }
                    
                    # 尝试获取更多信息
                    detail_result = self.execute_command(f"-s {device_id} shell getprop ro.product.model", shell=False)
                    if detail_result["success"]:
                        device_info["model"] = detail_result["output"].strip()
                    
                    devices.append(device_info)
        
        self.devices = devices
        return devices
    
    def connect_wireless(self, ip: str, port: int = 5555) -> Dict:
        """
        无线连接设备

        Args:
            ip: 设备IP地址
            port: 端口号（默认5555）

        Returns:
            dict: 连接结果
        """
        device_addr = f"{ip}:{port}"

        # 方法1: 直接尝试连接（如果设备已经开启 TCP/IP 调试）
        result = self.execute_command(f"connect {device_addr}")

        if result["success"] and ("connected" in result["output"].lower() or "already connected" in result["output"].lower()):
            self.get_devices()
            return {
                "success": True,
                "message": f"成功连接到 {device_addr}",
                "ip": ip,
                "port": port
            }

        # 方法2: 如果有USB设备，先用USB开启TCP/IP模式，再连接
        devices = self.get_devices()
        usb_devices = [d for d in devices if d.get("type") == "usb" and d.get("status") == "device"]

        if usb_devices:
            # 有USB连接，尝试开启TCP/IP模式
            usb_device = usb_devices[0]["id"]

            # 在USB上开启TCP/IP模式
            tcpip_result = self.execute_command(f"-s {usb_device} tcpip {port}")
            if tcpip_result["success"]:
                time.sleep(3)  # 等待端口开启

                # 再次尝试连接
                result = self.execute_command(f"connect {device_addr}")
                if result["success"] and "connected" in result["output"].lower():
                    self.get_devices()
                    return {
                        "success": True,
                        "message": f"成功通过USB开启TCP/IP并连接到 {device_addr}",
                        "ip": ip,
                        "port": port
                    }

        # 方法3: 尝试使用 adb kill-server 后重新连接
        kill_result = self.execute_command("kill-server")
        time.sleep(1)

        # 再次尝试连接
        result = self.execute_command(f"connect {device_addr}")
        if result["success"] and "connected" in result["output"].lower():
            self.get_devices()
            return {
                "success": True,
                "message": f"成功连接到 {device_addr}",
                "ip": ip,
                "port": port
            }

        # 所有方法都失败
        error_msg = result.get("output", "") or result.get("error", "连接失败")
        if not error_msg:
            error_msg = f"无法连接到 {device_addr}，请确保：\n1. 设备已开启无线调试\n2. 设备与电脑在同一网络\n3. 防火墙允许ADB端口"

        return {
            "success": False,
            "message": f"连接失败: {error_msg}",
            "ip": ip,
            "port": port
        }

    def disconnect_device(self, device_id: str = None) -> Dict:
        """
        断开设备连接
        
        Args:
            device_id: 设备ID，如为None则断开所有设备
            
        Returns:
            dict: 断开结果
        """
        if device_id:
            result = self.execute_command(f"disconnect {device_id}")
        else:
            result = self.execute_command("disconnect")
        
        # 更新设备列表
        self.get_devices()
        
        return {
            "success": result["success"],
            "message": result["output"] or result["error"],
            "device": device_id or "all"
        }
    
    def reboot_device(self, mode: str = "normal") -> Dict:
        """
        重启设备
        
        Args:
            mode: 重启模式 - "normal", "bootloader", "recovery"
            
        Returns:
            dict: 重启结果
        """
        if mode == "bootloader":
            command = "reboot bootloader"
        elif mode == "recovery":
            command = "reboot recovery"
        else:
            command = "reboot"
        
        result = self.execute_command(command, shell=True)
        
        return {
            "success": result["success"],
            "message": result["output"] or result["error"],
            "mode": mode
        }
    
    def get_device_info(self, device_id: str = None) -> Dict:
        """
        获取设备详细信息
        
        Returns:
            dict: 设备信息
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"error": "未选择设备"}
        
        info = {"id": device_id}
        
        # 基本属性
        properties = [
            "ro.product.model",
            "ro.product.manufacturer",
            "ro.product.brand",
            "ro.build.version.release",
            "ro.build.version.sdk",
            "ro.serialno",
            "ro.bootloader",
            "ro.hardware",
            "ro.build.tags",
            "ro.build.type",
            "ro.debuggable",
            "ro.secure"
        ]
        
        for prop in properties:
            result = self.execute_command(f"shell getprop {prop}", device_id=device_id)
            if result["success"]:
                info[prop] = result["output"].strip()
        
        # 存储空间
        result = self.execute_command("shell df -h /data", device_id=device_id)
        if result["success"]:
            info["storage"] = result["output"]
        
        # 内存信息
        result = self.execute_command("shell cat /proc/meminfo", device_id=device_id)
        if result["success"]:
            info["memory"] = result["output"]
        
        # CPU信息
        result = self.execute_command("shell cat /proc/cpuinfo", device_id=device_id)
        if result["success"]:
            info["cpu"] = result["output"]
        
        return info
    
    def check_root_access(self, device_id: str = None) -> Dict:
        """
        检查设备是否具有root权限
        
        Returns:
            dict: {
                "is_root": bool,
                "method": str,
                "message": str
            }
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"is_root": False, "method": "none", "message": "未选择设备"}
        
        # 尝试多种方法检查root
        
        # 方法1: whoami命令
        result = self.execute_command("shell whoami", device_id=device_id)
        if result["success"] and "root" in result["output"].lower():
            self.is_root = True
            return {"is_root": True, "method": "whoami", "message": "直接root权限"}
        
        # 方法2: id命令
        result = self.execute_command("shell id", device_id=device_id)
        if result["success"] and "uid=0" in result["output"]:
            self.is_root = True
            return {"is_root": True, "method": "id", "message": "uid=0 (root)"}
        
        # 方法3: 检查su命令是否存在
        result = self.execute_command("shell which su", device_id=device_id)
        if result["success"] and result["output"].strip():
            # su存在，尝试获取权限
            test_result = self.execute_command("shell su -c 'echo test'", device_id=device_id)
            if test_result["success"] and "test" in test_result["output"]:
                self.is_root = True
                return {"is_root": True, "method": "su", "message": "通过su获得root权限"}
        
        # 方法4: 尝试执行需要root权限的命令
        result = self.execute_command("shell ls /data/data/", device_id=device_id)
        if result["success"] and not "permission denied" in result["output"].lower():
            # 可以访问/data/data/，可能有root权限
            self.is_root = True
            return {"is_root": True, "method": "file_access", "message": "可访问受保护目录"}
        
        self.is_root = False
        return {"is_root": False, "method": "none", "message": "无root权限"}
    
    def take_screenshot(self, save_path: str = None, device_id: str = None) -> Dict:
        """
        截取屏幕截图
        
        Args:
            save_path: 保存路径，如为None则保存到当前目录
            device_id: 设备ID
            
        Returns:
            dict: 截图结果
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}
        
        if not save_path:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            save_path = f"screenshot_{timestamp}.png"
        
        # 截取屏幕
        temp_path = f"/sdcard/screenshot_temp_{int(time.time())}.png"
        result = self.execute_command(f"shell screencap -p {temp_path}", device_id=device_id)
        
        if not result["success"]:
            return {"success": False, "message": f"截图失败: {result['error']}"}
        
        # 拉取到电脑
        result = self.execute_command(f"pull {temp_path} {save_path}", device_id=device_id)
        
        # 删除临时文件
        self.execute_command(f"shell rm {temp_path}", device_id=device_id)
        
        if result["success"]:
            return {
                "success": True,
                "message": f"截图已保存到: {save_path}",
                "path": save_path
            }
        else:
            return {"success": False, "message": f"拉取截图失败: {result['error']}"}
    
    def record_screen(self, save_path: str, duration: int = 10, device_id: str = None) -> Dict:
        """
        录制屏幕
        
        Args:
            save_path: 保存路径
            duration: 录制时长（秒）
            device_id: 设备ID
            
        Returns:
            dict: 录制结果
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}
        
        # 开始录制
        temp_path = f"/sdcard/screenrecord_temp_{int(time.time())}.mp4"
        command = f"shell screenrecord --time-limit {duration} {temp_path}"
        
        self.update_status("开始录制屏幕...")
        result = self.execute_command(command, device_id=device_id, timeout=duration + 5)
        
        if not result["success"]:
            return {"success": False, "message": f"录制失败: {result['error']}"}
        
        # 等待录制完成
        time.sleep(2)
        
        # 拉取视频文件
        result = self.execute_command(f"pull {temp_path} {save_path}", device_id=device_id)
        
        # 删除临时文件
        self.execute_command(f"shell rm {temp_path}", device_id=device_id)
        
        if result["success"]:
            return {
                "success": True,
                "message": f"录屏已保存到: {save_path}",
                "path": save_path,
                "duration": duration
            }
        else:
            return {"success": False, "message": f"拉取视频失败: {result['error']}"}
    
    def update_status(self, message: str):
        """更新状态（可由GUI调用）"""
        print(f"[STATUS] {message}")
    
    def install_apk(self, apk_path: str, device_id: str = None) -> Dict:
        """安装APK"""
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}
        
        if not Path(apk_path).exists():
            return {"success": False, "message": f"APK文件不存在: {apk_path}"}
        
        result = self.execute_command(f"install -r {apk_path}", device_id=device_id)
        
        return {
            "success": result["success"],
            "message": result["output"] or result["error"],
            "apk": apk_path
        }

    def uninstall_apk(self, package_name: str, device_id: str = None) -> Dict:
        """卸载应用"""
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}

        result = self.execute_command(f"uninstall {package_name}", device_id=device_id)

        return {
            "success": result["success"],
            "message": result["output"] or result["error"],
            "package": package_name
        }

    def pull_apk(self, package_name: str, save_path: str = None, device_id: str = None) -> Dict:
        """拉取应用 APK 文件"""
        import base64

        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}

        if not save_path:
            save_path = f"{package_name}.apk"

        # 方法1: 直接使用 pm path 获取 APK 路径并拉取
        result = self.execute_command(f"shell pm path {package_name}", device_id=device_id)
        if result["success"]:
            output = result.get("output", "")
            if "package:" in output:
                apk_path = output.split("package:")[1].strip()
                pull_result = self.execute_command(f"pull {apk_path} {save_path}", device_id=device_id)
                if pull_result["success"]:
                    return {"success": True, "path": save_path, "method": "direct"}

        # 方法2: 通过 base64 编码传输（绕过某些防护）
        temp_path = f"/data/local/tmp/{package_name}_base.apk"
        b64_path = f"/data/local/tmp/{package_name}.b64"
        local_b64 = f"{package_name}.b64"

        # 先复制到临时位置
        self.execute_command(f"shell cp $(pm path {package_name} | cut -d: -f2) {temp_path}", device_id=device_id)

        # 下载 base64 文件
        pull_result = self.execute_command(f"pull {b64_path} {local_b64}", device_id=device_id)

        if pull_result["success"]:
            try:
                with open(local_b64, 'rb') as f:
                    encoded = f.read()
                decoded = base64.b64decode(encoded)
                with open(save_path, 'wb') as f:
                    f.write(decoded)
                # 清理临时文件
                self.execute_command(f"shell rm {temp_path} {b64_path}", device_id=device_id)
                return {"success": True, "path": save_path, "method": "base64"}
            except Exception as e:
                return {"success": False, "message": f"base64 解码失败: {str(e)}"}

        return {"success": False, "message": "无法获取 APK 文件"}

    def get_app_info(self, package_name: str, device_id: str = None) -> Dict:
        """获取应用详细信息"""
        device_id = device_id or self.current_device
        if not device_id:
            return {}

        result = self.execute_command(f"shell dumpsys package {package_name}", device_id=device_id)
        if result["success"]:
            return {"output": result.get("output", "")}
        return {}

    def get_app_icon(self, package_name: str, device_id: str = None) -> str:
        """获取应用图标路径"""
        device_id = device_id or self.current_device
        if not device_id:
            return None

        cmd = f"shell pm path {package_name}"
        result = self.execute_command(cmd, device_id=device_id)
        if result["success"] and "package:" in result.get("output", ""):
            apk_path = result["output"].split("package:")[1].strip()
            return apk_path
        return None

    def get_app_icon_png(self, package_name: str, save_dir: str = None, device_id: str = None) -> str:
        """
        获取应用图标 PNG 文件（增强版，参考AYA项目）

        使用 packageName.apkSize 作为缓存键，与AYA保持一致

        Args:
            package_name: 包名
            save_dir: 保存目录，默认 ~/.adb_assistant/icons
            device_id: 设备ID

        Returns:
            str: 本地图标文件路径
        """
        import os

        device_id = device_id or self.current_device
        if not device_id:
            return None

        if save_dir is None:
            save_dir = os.path.expanduser("~/.adb_assistant/icons")

        os.makedirs(save_dir, exist_ok=True)

        # 获取 APK 路径
        cmd = f"shell pm path {package_name}"
        result = self.execute_command(cmd, device_id=device_id)
        if not result["success"] or "package:" not in result.get("output", ""):
            return None

        apk_path = result["output"].split("package:")[1].strip()

        # 获取 APK 大小用于缓存（与AYA一致）
        apk_size = 0
        size_result = self.execute_command(f"shell ls -l {apk_path}", device_id=device_id)
        if size_result["success"]:
            parts = size_result["output"].strip().split()
            if len(parts) >= 5:
                try:
                    apk_size = int(parts[4])
                except:
                    pass

        # 使用 packageName.apkSize 作为缓存键（与AYA一致）
        cache_key = f"{package_name}.{apk_size}.png"
        cache_path = os.path.join(save_dir, cache_key)

        if os.path.exists(cache_path):
            return cache_path

        # 尝试多种图标资源路径
        icon_resources = [
            "res/mipmap-mdpi/ic_launcher.png",
            "res/mipmap-hdpi/ic_launcher.png",
            "res/mipmap-xhdpi/ic_launcher.png",
            "res/mipmap-xxhdpi/ic_launcher.png",
            "res/mipmap-xxxhdpi/ic_launcher.png",
            "res/drawable-mdpi/ic_launcher.png",
            "res/drawable-hdpi/ic_launcher.png",
            "res/drawable-xhdpi/ic_launcher.png",
            "res/drawable-xxhdpi/ic_launcher.png",
            "res/drawable-xxxhdpi/ic_launcher.png",
        ]

        icon_file = f"/data/local/tmp/{package_name}_icon.png"

        for icon_res in icon_resources:
            # 使用 unzip -p 直接提取到设备临时文件
            cmd = f"shell unzip -p {apk_path} {icon_res} > {icon_file}"
            self.execute_command(cmd, device_id=device_id)

            # 检查文件是否提取成功
            check_result = self.execute_command(f"shell ls -s {icon_file}", device_id=device_id)
            if check_result["success"]:
                parts = check_result["output"].strip().split()
                if parts and int(parts[0]) > 0:
                    # 成功提取，下载到本地
                    pull_result = self.execute_command(f"pull {icon_file} {cache_path}", device_id=device_id)
                    if pull_result["success"] and os.path.exists(cache_path):
                        # 清理并返回
                        self.execute_command(f"shell rm {icon_file}", device_id=device_id)
                        return cache_path

        # 如果图标提取失败，返回None
        self.execute_command(f"shell rm -f {icon_file}", device_id=device_id)
        return None

    def get_package_details(self, package_name: str, device_id: str = None) -> Dict:
        """
        获取应用详细信息（增强版，参考AYA项目）

        Returns:
            dict: 应用详细信息，包含版本、安装时间、APK路径、图标等
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {}

        # 获取基本信息
        info = self.get_package_info(package_name, device_id)

        # 获取 APK 路径和大小
        cmd = f"shell pm path {package_name}"
        result = self.execute_command(cmd, device_id=device_id)
        if result["success"] and "package:" in result.get("output", ""):
            apk_path = result["output"].split("package:")[1].strip()
            info["apk_path"] = apk_path

            # 获取 APK 大小
            size_result = self.execute_command(f"shell ls -l {apk_path}", device_id=device_id)
            if size_result["success"]:
                parts = size_result["output"].strip().split()
                if len(parts) >= 5:
                    try:
                        info["apk_size"] = int(parts[4])
                        info["size"] = self._format_size(info["apk_size"])
                    except:
                        pass

        # 获取图标（使用缓存）
        icon_path = self.get_app_icon_png(package_name, device_id=device_id)
        if icon_path:
            info["icon_local"] = icon_path

        # 获取存储统计信息（类似AYA）
        try:
            stats_result = self.execute_command(
                f"shell dumpsys package {package_name} | grep -A 10 'Runtime Permissions'",
                device_id=device_id
            )
            # Android 7+ 可以通过 statsmanager 获取
            storage_result = self.execute_command(
                f"shell du -sh /data/data/{package_name} 2>/dev/null || echo '0'",
                device_id=device_id
            )
            if storage_result["success"]:
                info["data_size"] = storage_result["output"].strip()
        except:
            pass

        return info

    def get_installed_packages(self, device_id: str = None) -> List[Dict]:
        """
        获取已安装包列表（增强版，参考AYA项目）

        Args:
            device_id: 设备ID

        Returns:
            list: 包信息列表，包含名称、版本、类型、大小、安装时间等
        """
        device_id = device_id or self.current_device
        if not device_id:
            return []

        # 使用 dumpsys 获取更详细的包信息
        result = self.execute_command("shell dumpsys package packages", device_id=device_id, timeout=60)

        if not result["success"]:
            # 降级使用简单方法
            return self._get_packages_simple(device_id)

        packages_map = {}
        current_pkg = None

        # 解析 dumpsys 输出
        for line in result["output"].strip().split('\n'):
            line = line.strip()

            # 检测新包开始
            if line.startswith("Package ["):
                match = re.match(r'Package \[([^\]]+)\]', line)
                if match:
                    current_pkg = match.group(1)
                    packages_map[current_pkg] = {
                        "name": current_pkg,
                        "version_name": "",
                        "version_code": 0,
                        "type": "user",
                        "size": "0",
                        "first_install_time": "",
                        "last_update_time": "",
                        "apk_path": "",
                        "apk_size": 0,
                        "enabled": True,
                        "system": False,
                    }
            elif current_pkg and ":" in line:
                key, _, value = line.partition(":")
                key = key.strip()
                value = value.strip()

                if key == "versionName":
                    packages_map[current_pkg]["version_name"] = value
                elif key == "versionCode":
                    try:
                        packages_map[current_pkg]["version_code"] = int(value)
                    except:
                        pass
                elif key == "firstInstallTime":
                    packages_map[current_pkg]["first_install_time"] = value
                elif key == "lastUpdateTime":
                    packages_map[current_pkg]["last_update_time"] = value
                elif key == "sourceDir":
                    packages_map[current_pkg]["apk_path"] = value
                elif key == "flags":
                    # 检查系统应用标志
                    if "SYSTEM" in value:
                        packages_map[current_pkg]["system"] = True
                        packages_map[current_pkg]["type"] = "system"
                elif key == "enabled":
                    packages_map[current_pkg]["enabled"] = (value == "true")

        # 获取 APK 大小
        for pkg_name in packages_map:
            pkg = packages_map[pkg_name]
            if pkg["apk_path"]:
                size_result = self.execute_command(f"shell ls -l {pkg['apk_path']}", device_id=device_id)
                if size_result["success"]:
                    parts = size_result["output"].strip().split()
                    if len(parts) >= 5:
                        try:
                            pkg["apk_size"] = int(parts[4])
                            pkg["size"] = self._format_size(pkg["apk_size"])
                        except:
                            pass

        return list(packages_map.values())

    def _get_packages_simple(self, device_id: str = None) -> List[Dict]:
        """简单获取包列表（降级方案）"""
        result = self.execute_command("pm list packages", device_id=device_id, shell=True)

        if not result["success"]:
            return []

        packages = []
        for line in result["output"].strip().split('\n'):
            if line.startswith("package:"):
                package_name = line.replace("package:", "").strip()
                packages.append({
                    "name": package_name,
                    "type": "user"
                })

        return packages

    def _format_size(self, size: int) -> str:
        """格式化文件大小"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f}{unit}"
            size /= 1024
        return f"{size:.1f}TB"

    def get_package_info(self, package_name: str, device_id: str = None) -> Dict:
        """
        获取包详细信息（增强版，参考AYA项目）

        Args:
            package_name: 包名
            device_id: 设备ID

        Returns:
            dict: 包信息，包含firstInstallTime, lastUpdateTime, system, enabled等
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"error": "未选择设备"}

        result = self.execute_command(f"shell dumpsys package {package_name}", device_id=device_id)

        info = {
            "name": package_name,
            "raw": result["output"]
        }

        if not result["success"]:
            return info

        # 解析关键信息
        output = result["output"]

        # 版本信息
        version_match = re.search(r'versionName=([^\s]+)', output)
        if version_match:
            info["version_name"] = version_match.group(1)

        version_code_match = re.search(r'versionCode=(\d+)', output)
        if version_code_match:
            info["version_code"] = int(version_code_match.group(1))

        # 安装时间（AYA风格）
        first_install_match = re.search(r'firstInstallTime=([^=\s]+)', output)
        if first_install_match:
            info["first_install_time"] = first_install_match.group(1).strip()

        last_update_match = re.search(r'lastUpdateTime=([^=\s]+)', output)
        if last_update_match:
            info["last_update_time"] = last_update_match.group(1).strip()

        # 系统应用标志
        if "flags.*SYSTEM" in output or "system=true" in output:
            info["system"] = True
        else:
            info["system"] = False

        # 启用状态
        enabled_match = re.search(r'enabled=([^=\s]+)', output)
        if enabled_match:
            info["enabled"] = enabled_match.group(1).strip() == "true"

        # 安装位置
        if info.get("system"):
            info["location"] = "system"
        else:
            info["location"] = "user"

        # 权限
        permissions = []
        # 改进的权限解析
        for line in output.split('\n'):
            line = line.strip()
            if 'Permission' in line and 'granted=true' in line:
                # 提取权限名称
                parts = line.split()
                for part in parts:
                    if part.startswith('android.permission') or part.startswith('com.android'):
                        permissions.append(part.rstrip(','))
                        break

        info["permissions"] = list(set(permissions))  # 去重
        info["permission_count"] = len(permissions)

        return info

    def clear_app_data(self, package_name: str, device_id: str = None) -> Dict:
        """
        清除应用数据

        Args:
            package_name: 包名
            device_id: 设备ID

        Returns:
            dict: 结果
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}

        result = self.execute_command(f"shell pm clear {package_name}", device_id=device_id)

        return {
            "success": result["success"],
            "message": result["output"] or result["error"],
            "package": package_name
        }

    def force_stop_app(self, package_name: str, device_id: str = None) -> Dict:
        """
        强制停止应用

        Args:
            package_name: 包名
            device_id: 设备ID

        Returns:
            dict: 结果
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}

        result = self.execute_command(f"shell am force-stop {package_name}", device_id=device_id)

        return {
            "success": result["success"],
            "message": result["error"] or "应用已停止",
            "package": package_name
        }

    def get_running_processes(self, device_id: str = None) -> List[Dict]:
        """
        获取设备上运行的进程列表

        Args:
            device_id: 设备ID

        Returns:
            list: 进程信息列表
        """
        device_id = device_id or self.current_device
        if not device_id:
            return []

        # 使用 ps 命令获取进程列表
        result = self.execute_command("shell ps -A -o PID,NAME,CPU,VSZ,RSS", device_id=device_id)

        if not result["success"]:
            # 备选方案：使用 top
            result = self.execute_command("shell top -n 1", device_id=device_id)
            if not result["success"]:
                return []

        processes = []
        lines = result.get("output", "").strip().split('\n')

        for line in lines[1:]:  # 跳过标题行
            line = line.strip()
            if not line:
                continue

            parts = line.split()
            if len(parts) >= 4:
                try:
                    # 尝试解析不同格式的 ps 输出
                    if parts[0].isdigit():
                        # 格式: PID NAME CPU VSZ RSS ...
                        process = {
                            "pid": parts[0],
                            "name": parts[1] if len(parts) > 1 else "unknown",
                            "cpu": parts[2] if len(parts) > 2 else "0",
                            "mem": parts[3] if len(parts) > 3 else "0",
                        }
                        processes.append(process)
                except (ValueError, IndexError):
                    continue

        return processes

    def kill_process(self, pid: str, device_id: str = None) -> Dict:
        """
        结束指定进程

        Args:
            pid: 进程ID
            device_id: 设备ID

        Returns:
            dict: 结果
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}

        result = self.execute_command(f"shell kill {pid}", device_id=device_id)

        if not result["success"]:
            # 尝试强制结束
            result = self.execute_command(f"shell kill -9 {pid}", device_id=device_id)

        return {
            "success": result["success"],
            "message": result["error"] or ("进程已结束" if result["success"] else "结束失败"),
            "pid": pid
        }

    def start_logcat(self, device_id: str = None, filter_spec: str = None,
                     callback=None) -> Dict:
        """
        开始捕获 logcat

        Args:
            device_id: 设备ID
            filter_spec: 过滤器，如 "*:V" 或 "ActivityManager:I"
            callback: 回调函数

        Returns:
            dict: 结果
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}

        # 构建命令
        cmd_parts = [self.adb_path]
        if device_id:
            cmd_parts.extend(["-s", device_id])
        cmd_parts.extend(["logcat", "-d"])  # -d 转储现有日志

        if filter_spec:
            cmd_parts.extend(["-s", filter_spec])
        else:
            cmd_parts.extend(["*:V"])  # 默认详细日志

        try:
            result = subprocess.run(
                cmd_parts,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                timeout=30
            )

            return {
                "success": result.returncode == 0,
                "output": result.stdout,
                "error": result.stderr,
                "device": device_id
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "device": device_id
            }

    def get_device_properties(self, device_id: str = None) -> Dict:
        """
        获取设备系统属性

        Args:
            device_id: 设备ID

        Returns:
            dict: 属性字典
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {}

        result = self.execute_command("shell getprop", device_id=device_id)

        if not result["success"]:
            return {}

        properties = {}
        for line in result["output"].strip().split('\n'):
            if ':' in line:
                # 格式: [key]: [value]
                match = re.match(r'\[([^\]]+)\]:\s*\[([^\]]*)\]', line)
                if match:
                    key, value = match.groups()
                    properties[key] = value

        return properties

    def set_screen_brightness(self, level: int, device_id: str = None) -> Dict:
        """
        设置屏幕亮度

        Args:
            level: 亮度级别 (0-255)
            device_id: 设备ID

        Returns:
            dict: 结果
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}

        level = max(0, min(255, level))  # 限制范围

        # 设置自动亮度关闭
        self.execute_command(
            "shell settings put secure screen_brightness_mode 0",
            device_id=device_id
        )

        # 设置亮度
        result = self.execute_command(
            f"shell settings put system screen_brightness {level}",
            device_id=device_id
        )

        return {
            "success": result["success"],
            "message": f"亮度设置为 {level}",
            "level": level
        }

    def input_text(self, text: str, device_id: str = None) -> Dict:
        """
        输入文本到设备

        Args:
            text: 要输入的文本
            device_id: 设备ID

        Returns:
            dict: 结果
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}

        # 处理特殊字符
        text = text.replace(" ", "%s")
        result = self.execute_command(f"shell input text '{text}'", device_id=device_id)

        return {
            "success": result["success"],
            "message": result["error"] or "文本已输入"
        }

    def tap_screen(self, x: int, y: int, device_id: str = None) -> Dict:
        """
        点击屏幕

        Args:
            x: X坐标
            y: Y坐标
            device_id: 设备ID

        Returns:
            dict: 结果
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}

        result = self.execute_command(f"shell input tap {x} {y}", device_id=device_id)

        return {
            "success": result["success"],
            "message": f"点击坐标 ({x}, {y})"
        }

    def swipe_screen(self, x1: int, y1: int, x2: int, y2: int,
                     duration: int = 300, device_id: str = None) -> Dict:
        """
        滑动屏幕

        Args:
            x1: 起始X
            y1: 起始Y
            x2: 结束X
            y2: 结束Y
            duration: 持续时间（毫秒）
            device_id: 设备ID

        Returns:
            dict: 结果
        """
        device_id = device_id or self.current_device
        if not device_id:
            return {"success": False, "message": "未选择设备"}

        result = self.execute_command(
            f"shell input swipe {x1} {y1} {x2} {y2} {duration}",
            device_id=device_id
        )

        return {
            "success": result["success"],
            "message": f"从 ({x1}, {y1}) 滑动到 ({x2}, {y2})"
        }


if __name__ == "__main__":
    # 测试代码
    manager = ADBManager()
    
    print("🔍 查找ADB...")
    print(f"ADB路径: {manager.adb_path}")
    
    print("\n📱 获取设备列表...")
    devices = manager.get_devices()
    print(f"找到 {len(devices)} 个设备:")
    for device in devices:
        print(f"  - {device['id']} ({device['type']})")
    
    if devices:
        manager.current_device = devices[0]["id"]
        print(f"\n📊 设备信息:")
        info = manager.get_device_info()
        for key, value in info.items():
            print(f"  {key}: {value}")
        
        print("\n🔐 检查root权限...")
        root_status = manager.check_root_access()
        print(f"  Root: {root_status['is_root']}")
        print(f"  方法: {root_status['method']}")
        print(f"  消息: {root_status['message']}")
