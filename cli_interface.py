#!/usr/bin/env python3
"""
ADB Assistant CLI界面
命令行版本
"""

import sys
import os
import time
import json
from pathlib import Path
from typing import Optional, List, Dict, Any

# 尝试导入readline，如果失败则使用替代方案
try:
    import readline  # 提供命令行历史
    READLINE_AVAILABLE = True
except ImportError:
    READLINE_AVAILABLE = False
    print("⚠️  readline不可用，命令行历史功能将受限")


# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from core.adb_manager import ADBManager
from core.file_manager import FileManager
from core.privilege_escalation import PrivilegeEscalator


class CLIInterface:
    """命令行界面"""
    
    def __init__(self):
        self.adb = ADBManager()
        self.file_mgr = FileManager(self.adb)
        self.escalator = PrivilegeEscalator(self.adb)
        
        self.current_device = None
        self.current_path = "/sdcard/"
        self.history_file = Path.home() / ".adb_assistant_history"
        
        # 初始化历史
        self.init_history()
    
    def init_history(self):
        """初始化命令行历史"""
        if READLINE_AVAILABLE:
            if not readline.get_current_history_length():
                readline.set_history_length(1000)
                
                if self.history_file.exists():
                    try:
                        readline.read_history_file(str(self.history_file))
                    except Exception:
                        pass
        else:
            # readline不可用，使用简单的历史记录
            self.command_history = []
    
    def save_history(self):
        """保存历史"""
        if READLINE_AVAILABLE:
            try:
                readline.write_history_file(str(self.history_file))
            except Exception:
                pass
        else:
            # readline不可用时，可以将历史保存到文件
            try:
                with open(self.history_file, 'w') as f:
                    for cmd in getattr(self, 'command_history', []):
                        f.write(cmd + '\n')
            except Exception:
                pass
    
    def clear_screen(self):
        """清屏"""
        os.system("clear" if os.name != "nt" else "cls")
    
    def print_header(self):
        """打印标题"""
        self.clear_screen()
        print("=" * 70)
        print("     ADB Assistant - 命令行版")
        print("=" * 70)
        
        # 显示状态
        device_status = self.current_device if self.current_device else "未连接"
        adb_status = "可用" if self.adb.check_adb_installed() else "不可用"
        
        print(f"状态: ADB={adb_status} | 设备={device_status} | 路径={self.current_path}")
        print("-" * 70)
    
    def print_menu(self):
        """打印主菜单"""
        print("\n📋 主菜单:")
        print("  1. 设备管理")
        print("  2. 文件管理")
        print("  3. Shell命令")
        print("  4. 提权工具")
        print("  5. 实用工具")
        print("  6. 直接执行ADB命令")
        print("  0. 退出")
        print()
    
    def device_menu(self):
        """设备管理菜单"""
        while True:
            self.print_header()
            print("\n📱 设备管理:")
            print("  1. 扫描设备")
            print("  2. 连接设备")
            print("  3. 无线连接")
            print("  4. 断开连接")
            print("  5. 查看设备信息")
            print("  6. 检查Root权限")
            print("  0. 返回主菜单")
            print()
            
            choice = input("请选择 [0-6]: ").strip()
            
            if choice == '0':
                break
            
            elif choice == '1':
                self.scan_devices()
            
            elif choice == '2':
                self.connect_device()
            
            elif choice == '3':
                self.wireless_connect()
            
            elif choice == '4':
                self.disconnect_device()
            
            elif choice == '5':
                self.show_device_info()
            
            elif choice == '6':
                self.check_root()
            
            else:
                print("❌ 无效选择")
            
            input("\n按Enter继续...")
    
    def file_menu(self):
        """文件管理菜单"""
        while True:
            self.print_header()
            print("\n📁 文件管理:")
            print("  1. 列出文件")
            print("  2. 切换目录")
            print("  3. 新建文件夹")
            print("  4. 拉取文件")
            print("  5. 推送文件")
            print("  6. 删除文件")
            print("  7. 复制文件")
            print("  8. 移动文件")
            print("  0. 返回主菜单")
            print()
            
            choice = input("请选择 [0-8]: ").strip()
            
            if choice == '0':
                break
            
            elif choice == '1':
                self.list_files()
            
            elif choice == '2':
                self.change_directory()
            
            elif choice == '3':
                self.create_directory()
            
            elif choice == '4':
                self.pull_file()
            
            elif choice == '5':
                self.push_file()
            
            elif choice == '6':
                self.delete_file()
            
            elif choice == '7':
                self.copy_file()
            
            elif choice == '8':
                self.move_file()
            
            else:
                print("❌ 无效选择")
            
            input("\n按Enter继续...")
    
    def shell_menu(self):
        """Shell命令菜单"""
        while True:
            self.print_header()
            print("\n💻 Shell命令:")
            print("  1. 执行单条命令")
            print("  2. 交互式Shell")
            print("  3. 常用命令")
            print("  0. 返回主菜单")
            print()
            
            choice = input("请选择 [0-3]: ").strip()
            
            if choice == '0':
                break
            
            elif choice == '1':
                self.execute_single_command()
            
            elif choice == '2':
                self.interactive_shell()
            
            elif choice == '3':
                self.common_commands()
            
            else:
                print("❌ 无效选择")
            
            input("\n按Enter继续...")
    
    def privilege_menu(self):
        """提权工具菜单"""
        while True:
            self.print_header()
            print("\n🚀 提权工具:")
            print("  1. 自动提权")
            print("  2. 尝试adb root")
            print("  3. 尝试su命令")
            print("  4. 检查提权状态")
            print("  0. 返回主菜单")
            print()
            
            choice = input("请选择 [0-4]: ").strip()
            
            if choice == '0':
                break
            
            elif choice == '1':
                self.auto_escalate()
            
            elif choice == '2':
                self.try_adb_root()
            
            elif choice == '3':
                self.try_su_command()
            
            elif choice == '4':
                self.check_privilege_status()
            
            else:
                print("❌ 无效选择")
            
            input("\n按Enter继续...")
    
    def tools_menu(self):
        """实用工具菜单"""
        while True:
            self.print_header()
            print("\n🔧 实用工具:")
            print("  1. 屏幕截图")
            print("  2. 重启设备")
            print("  3. 安装应用")
            print("  4. 卸载应用")
            print("  5. 查看日志")
            print("  0. 返回主菜单")
            print()
            
            choice = input("请选择 [0-5]: ").strip()
            
            if choice == '0':
                break
            
            elif choice == '1':
                self.take_screenshot()
            
            elif choice == '2':
                self.reboot_device()
            
            elif choice == '3':
                self.install_app()
            
            elif choice == '4':
                self.uninstall_app()
            
            elif choice == '5':
                self.view_logs()
            
            else:
                print("❌ 无效选择")
            
            input("\n按Enter继续...")
    
    def scan_devices(self):
        """扫描设备"""
        print("\n🔍 扫描设备...")
        devices = self.adb.get_devices()
        
        if devices:
            print(f"✅ 找到 {len(devices)} 个设备:")
            for i, device in enumerate(devices, 1):
                print(f"  {i}. {device['id']} ({device['type']})")
        else:
            print("❌ 未找到设备")
    
    def connect_device(self):
        """连接设备"""
        devices = self.adb.get_devices()
        if not devices:
            print("❌ 未找到设备")
            return
        
        print("\n📱 选择设备:")
        for i, device in enumerate(devices, 1):
            print(f"  {i}. {device['id']} ({device['type']})")
        print("  0. 取消")
        
        try:
            choice = int(input("\n选择设备编号: ").strip())
            if choice == 0:
                return
            
            if 1 <= choice <= len(devices):
                self.current_device = devices[choice-1]['id']
                self.adb.current_device = self.current_device
                print(f"✅ 已连接设备: {self.current_device}")
            else:
                print("❌ 无效选择")
        except ValueError:
            print("❌ 请输入数字")
    
    def wireless_connect(self):
        """无线连接"""
        ip = input("输入IP地址: ").strip()
        port = input("输入端口 [5555]: ").strip() or "5555"
        
        print(f"\n📡 连接 {ip}:{port}...")
        result = self.adb.connect_wireless(ip, int(port))
        
        if result.get("success"):
            print(f"✅ {result['message']}")
        else:
            print(f"❌ {result.get('message', '连接失败')}")
    
    def disconnect_device(self):
        """断开设备"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        self.current_device = None
        self.adb.current_device = None
        print("✅ 已断开设备")
    
    def show_device_info(self):
        """显示设备信息"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        print(f"\n📊 设备信息: {self.current_device}")
        
        # 获取设备属性
        props = [
            "ro.product.model",  # 型号
            "ro.product.brand",  # 品牌
            "ro.product.device",  # 设备代号
            "ro.build.version.release",  # 系统版本
            "ro.build.version.sdk",  # SDK版本
            "ro.serialno",  # 序列号
        ]
        
        for prop in props:
            result = self.adb.execute_command(f"getprop {prop}", shell=True)
            if result.get("success"):
                value = result.get("output", "").strip()
                print(f"  {prop}: {value}")
            else:
                print(f"  {prop}: 获取失败")
    
    def check_root(self):
        """检查Root权限"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        print(f"\n🔧 检查Root权限...")
        result = self.adb.check_root_access()
        
        if result.get("is_root"):
            print(f"✅ Root权限已获取")
            print(f"   方法: {result.get('method')}")
        else:
            print("❌ 无Root权限")
    
    def list_files(self):
        """列出文件"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        print(f"\n📂 路径: {self.current_path}")
        files = self.file_mgr.list_files(self.current_path)
        
        if files:
            print("\n文件名" + " " * 40 + "大小" + " " * 10 + "权限" + " " * 4 + "类型")
            print("-" * 80)
            
            for file_info in files:
                name = file_info.get("name", "")
                size = file_info.get("size", "")
                perm = file_info.get("permissions", "")
                ftype = "📁" if file_info.get("type") == "directory" else "📄"
                
                # 格式化输出
                name_display = name[:40] + "..." if len(name) > 43 else name.ljust(43)
                size_display = size.rjust(10)
                perm_display = perm.ljust(8)
                
                print(f"{ftype} {name_display} {size_display} {perm_display} {ftype}")
        else:
            print("❌ 无文件或读取失败")
    
    def change_directory(self):
        """切换目录"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        new_path = input(f"输入新路径 [{self.current_path}]: ").strip()
        if not new_path:
            print("❌ 路径不能为空")
            return
        
        # 简单的路径处理
        if new_path == "..":
            if self.current_path != "/":
                parts = self.current_path.rstrip("/").split("/")
                if len(parts) > 1:
                    self.current_path = "/".join(parts[:-1])
                    if not self.current_path:
                        self.current_path = "/"
                else:
                    self.current_path = "/"
            else:
                print("❌ 已经在根目录")
                return
        elif new_path.startswith("/"):
            self.current_path = new_path
        else:
            self.current_path = f"{self.current_path.rstrip('/')}/{new_path}"
        
        print(f"✅ 当前路径: {self.current_path}")
    
    def create_directory(self):
        """创建目录"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        name = input("输入文件夹名称: ").strip()
        if not name:
            print("❌ 名称不能为空")
            return
        
        remote_path = f"{self.current_path.rstrip('/')}/{name}"
        result = self.file_mgr.create_directory(remote_path)
        
        if result.get("success"):
            print(f"✅ 文件夹创建成功: {remote_path}")
        else:
            print(f"❌ 创建失败: {result.get('message', '未知错误')}")
    
    def pull_file(self):
        """拉取文件"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        remote_file = input("输入设备文件路径: ").strip()
        if not remote_file:
            print("❌ 文件路径不能为空")
            return
        
        local_path = input("输入本地保存路径 [当前目录]: ").strip()
        if not local_path:
            local_path = os.getcwd()
        
        print(f"\n📥 拉取文件: {remote_file} -> {local_path}")
        result = self.file_mgr.pull_file(remote_file, local_path)
        
        if result.get("success"):
            print(f"✅ 文件拉取成功: {result.get('path', '')}")
        else:
            print(f"❌ 拉取失败: {result.get('message', '未知错误')}")
    
    def push_file(self):
        """推送文件"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        local_file = input("输入本地文件路径: ").strip()
        if not local_file:
            print("❌ 文件路径不能为空")
            return
        
        if not os.path.exists(local_file):
            print(f"❌ 文件不存在: {local_file}")
            return
        
        remote_path = input(f"输入设备保存路径 [{self.current_path}]: ").strip()
        if not remote_path:
            remote_path = f"{self.current_path}{os.path.basename(local_file)}"
        
        print(f"\n📤 推送文件: {local_file} -> {remote_path}")
        result = self.file_mgr.push_file(local_file, remote_path)
        
        if result.get("success"):
            print(f"✅ 文件推送成功")
        else:
            print(f"❌ 推送失败: {result.get('message', '未知错误')}")
    
    def delete_file(self):
        """删除文件"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        remote_file = input("输入要删除的文件路径: ").strip()
        if not remote_file:
            print("❌ 文件路径不能为空")
            return
        
        confirm = input(f"确定要删除 '{remote_file}' 吗? (y/N): ").strip().lower()
        if confirm != 'y':
            print("取消删除")
            return
        
        result = self.file_mgr.delete_file(remote_file)
        
        if result.get("success"):
            print("✅ 文件删除成功")
        else:
            print(f"❌ 删除失败: {result.get('message', '未知错误')}")
    
    def copy_file(self):
        """复制文件"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        src = input("输入源文件路径: ").strip()
        dst = input("输入目标路径: ").strip()
        
        if not src or not dst:
            print("❌ 路径不能为空")
            return
        
        print(f"\n📋 复制文件: {src} -> {dst}")
        # 使用adb shell cp命令
        result = self.adb.execute_command(f"cp '{src}' '{dst}'", shell=True)
        
        if result.get("success"):
            print("✅ 文件复制成功")
        else:
            print(f"❌ 复制失败: {result.get('error', '未知错误')}")
    
    def move_file(self):
        """移动文件"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        src = input("输入源文件路径: ").strip()
        dst = input("输入目标路径: ").strip()
        
        if not src or not dst:
            print("❌ 路径不能为空")
            return
        
        print(f"\n🚚 移动文件: {src} -> {dst}")
        # 使用adb shell mv命令
        result = self.adb.execute_command(f"mv '{src}' '{dst}'", shell=True)
        
        if result.get("success"):
            print("✅ 文件移动成功")
        else:
            print(f"❌ 移动失败: {result.get('error', '未知错误')}")
    
    def execute_single_command(self):
        """执行单条命令"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        command = input("\n输入Shell命令: ").strip()
        if not command:
            print("❌ 命令不能为空")
            return
        
        print(f"\n> {command}")
        print("-" * 60)
        
        result = self.adb.execute_command(command, shell=True)
        
        if result.get("success"):
            output = result.get("output", "")
            if output:
                print(output)
            else:
                print("(无输出)")
        else:
            print(f"❌ 执行失败: {result.get('error', '未知错误')}")
        
        print("-" * 60)
    
    def interactive_shell(self):
        """交互式Shell"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        print("\n💻 进入交互式Shell")
        print("  输入命令执行，输入 'exit' 退出")
        print("-" * 60)
        
        while True:
            try:
                command = input("shell@android $ ").strip()
                
                if not command:
                    continue
                
                if command.lower() in ['exit', 'quit']:
                    print("退出Shell")
                    break
                
                if command == 'cd':
                    print("❌ 请使用 'cd' 命令切换到设备路径")
                    continue
                
                result = self.adb.execute_command(command, shell=True)
                
                if result.get("success"):
                    output = result.get("output", "")
                    if output:
                        print(output)
                else:
                    print(f"❌ {result.get('error', '执行失败')}")
            
            except KeyboardInterrupt:
                print("\n退出Shell")
                break
            except EOFError:
                print("\n退出Shell")
                break
        
        print("-" * 60)
    
    def common_commands(self):
        """常用命令"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        commands = [
            ("ls -la", "列出详细文件信息"),
            ("df -h", "查看磁盘使用情况"),
            ("ps", "查看进程"),
            ("netstat", "查看网络连接"),
            ("getprop", "查看系统属性"),
            ("logcat -d", "获取日志"),
            ("pm list packages", "列出所有应用"),
            ("dumpsys battery", "查看电池信息"),
            ("wm size", "查看屏幕分辨率"),
        ]
        
        print("\n📋 常用命令:")
        for i, (cmd, desc) in enumerate(commands, 1):
            print(f"  {i}. {cmd:<20} - {desc}")
        print("  0. 返回")
        
        try:
            choice = int(input("\n选择命令: ").strip())
            if choice == 0:
                return
            
            if 1 <= choice <= len(commands):
                cmd = commands[choice-1][0]
                print(f"\n> {cmd}")
                print("-" * 60)
                
                result = self.adb.execute_command(cmd, shell=True)
                if result.get("success"):
                    output = result.get("output", "")
                    if output:
                        print(output)
                    else:
                        print("(无输出)")
                else:
                    print(f"❌ 执行失败: {result.get('error', '未知错误')}")
                
                print("-" * 60)
            else:
                print("❌ 无效选择")
        
        except ValueError:
            print("❌ 请输入数字")
    
    def auto_escalate(self):
        """自动提权"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        print("\n🚀 自动提权中...")
        result = self.escalator.auto_escalate()
        
        print(f"\n📊 提权结果:")
        print(f"  成功: {'✅' if result.get('success') else '❌'}")
        print(f"  方法: {result.get('method', '未知')}")
        print(f"  消息: {result.get('message', '')}")
        
        if result.get("attempts"):
            print("\n📋 尝试记录:")
            for attempt in result.get("attempts", []):
                status = "✅" if attempt.get("success") else "❌"
                print(f"  {status} {attempt.get('method')}: {attempt.get('message')}")
    
    def try_adb_root(self):
        """尝试adb root"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        print("\n🔧 尝试 adb root...")
        result = self.escalator.try_adb_root()
        
        if result.get("success"):
            print("✅ adb root 成功")
        else:
            print(f"❌ adb root 失败: {result.get('message', '未知错误')}")
    
    def try_su_command(self):
        """尝试su命令"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        print("\n🔧 尝试 su 命令...")
        result = self.escalator.try_su_command()
        
        if result.get("success"):
            print("✅ su 命令执行成功")
        else:
            print(f"❌ su 命令失败: {result.get('message', '未知错误')}")
    
    def check_privilege_status(self):
        """检查提权状态"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        result = self.adb.check_root_access()
        
        print(f"\n🔐 提权状态:")
        print(f"  Root权限: {'✅ 已获取' if result.get('is_root') else '❌ 未获取'}")
        if result.get("is_root"):
            print(f"  方法: {result.get('method', '未知')}")
    
    def take_screenshot(self):
        """屏幕截图"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        filename = input("输入保存文件名 [screenshot.png]: ").strip() or "screenshot.png"
        
        print(f"\n📸 截取屏幕...")
        result = self.adb.take_screenshot(filename)
        
        if result.get("success"):
            print(f"✅ 截图已保存: {result.get('path', '')}")
        else:
            print(f"❌ 截图失败: {result.get('message', '未知错误')}")
    
    def reboot_device(self):
        """重启设备"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        confirm = input("确定要重启设备吗? (y/N): ").strip().lower()
        if confirm != 'y':
            print("取消重启")
            return
        
        print("\n🔄 重启设备...")
        result = self.adb.reboot_device()
        
        if result.get("success"):
            print("✅ 设备重启中...")
        else:
            print(f"❌ 重启失败: {result.get('message', '未知错误')}")
    
    def install_app(self):
        """安装应用"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        apk_path = input("输入APK文件路径: ").strip()
        if not apk_path:
            print("❌ 文件路径不能为空")
            return
        
        if not os.path.exists(apk_path):
            print(f"❌ 文件不存在: {apk_path}")
            return
        
        print(f"\n📦 安装应用: {apk_path}")
        # 使用adb install命令
        result = self.adb.execute_command(f"install -r '{apk_path}'")
        
        if result.get("success"):
            print("✅ 应用安装成功")
        else:
            print(f"❌ 安装失败: {result.get('error', '未知错误')}")
    
    def uninstall_app(self):
        """卸载应用"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        package = input("输入应用包名: ").strip()
        if not package:
            print("❌ 包名不能为空")
            return
        
        confirm = input(f"确定要卸载 '{package}' 吗? (y/N): ").strip().lower()
        if confirm != 'y':
            print("取消卸载")
            return
        
        print(f"\n🗑️  卸载应用: {package}")
        result = self.adb.execute_command(f"uninstall {package}")
        
        if result.get("success"):
            print("✅ 应用卸载成功")
        else:
            print(f"❌ 卸载失败: {result.get('error', '未知错误')}")
    
    def view_logs(self):
        """查看日志"""
        if not self.current_device:
            print("❌ 未连接设备")
            return
        
        print("\n📝 日志查看 (Ctrl+C停止)")
        print("-" * 60)
        
        try:
            # 持续读取日志
            result = self.adb.execute_command("logcat -v time", shell=True, wait=False)
            
            if result.get("success"):
                print("日志输出已开始...")
                print("按Ctrl+C停止")
                
                # 持续读取输出流
                process = result.get("process")
                if process:
                    try:
                        for line in process.stdout:
                            print(line, end="")
                    except KeyboardInterrupt:
                        print("\n\n停止日志输出")
                        process.terminate()
                else:
                    print(result.get("output", ""))
            else:
                print(f"❌ 获取日志失败: {result.get('error', '未知错误')}")
        
        except KeyboardInterrupt:
            print("\n停止日志输出")
        
        print("-" * 60)
    
    def direct_adb_command(self):
        """直接执行ADB命令"""
        command = input("\n输入ADB命令: ").strip()
        if not command:
            print("❌ 命令不能为空")
            return
        
        print(f"\n> {command}")
        print("-" * 60)
        
        # 如果是设备特定命令，添加设备参数
        if self.current_device and command.startswith("adb "):
            # 在adb后插入-s device
            parts = command.split()
            if len(parts) > 1 and parts[0] == "adb":
                parts.insert(1, "-s")
                parts.insert(2, self.current_device)
                command = " ".join(parts)
        
        result = self.adb.execute_command(command, shell=True)
        
        if result.get("success"):
            output = result.get("output", "")
            if output:
                print(output)
            else:
                print("(无输出)")
        else:
            print(f"❌ 执行失败: {result.get('error', '未知错误')}")
        
        print("-" * 60)
    
    def run(self):
        """运行CLI界面"""
        try:
            while True:
                self.print_header()
                self.print_menu()
                
                choice = input("请选择 [0-6]: ").strip()
                
                if choice == '0':
                    print("\n再见!")
                    break
                
                elif choice == '1':
                    self.device_menu()
                
                elif choice == '2':
                    self.file_menu()
                
                elif choice == '3':
                    self.shell_menu()
                
                elif choice == '4':
                    self.privilege_menu()
                
                elif choice == '5':
                    self.tools_menu()
                
                elif choice == '6':
                    self.direct_adb_command()
                    input("\n按Enter继续...")
                
                else:
                    print("❌ 无效选择")
                    input("\n按Enter继续...")
        
        except KeyboardInterrupt:
            print("\n\n退出程序")
        finally:
            self.save_history()


def main():
    """主函数"""
    # 检查ADB
    adb = ADBManager()
    if not adb.check_adb_installed():
        print("❌ ADB未安装或不在PATH中")
        print("\n请先安装ADB:")
        print("   macOS: brew install android-platform-tools")
        print("   Linux: sudo apt install adb")
        print("   Windows: 下载Android SDK Platform Tools")
        return
    
    # 启动CLI
    cli = CLIInterface()
    cli.run()


if __name__ == "__main__":
    main()
