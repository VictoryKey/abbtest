#!/usr/bin/env python3
"""
ADB Assistant 打包脚本
使用PyInstaller打包为可执行文件
"""

import os
import sys
import shutil
from pathlib import Path

def check_pyinstaller():
    """检查PyInstaller是否安装"""
    try:
        import PyInstaller
        return True
    except ImportError:
        return False

def build_windows():
    """构建Windows版本"""
    print("🔨 构建Windows版本...")
    
    # Windows特定配置
    icon_path = "assets/icon.ico" if Path("assets/icon.ico").exists() else None
    
    cmd = [
        "pyinstaller",
        "--name=ADB_Assistant",
        "--windowed",  # 不显示控制台窗口
        "--onefile",   # 打包为单个文件
        "--clean",     # 清理临时文件
        "--noconfirm", # 覆盖输出目录
    ]
    
    if icon_path:
        cmd.extend(["--icon", icon_path])
    
    # 添加资源文件
    cmd.extend(["--add-data", "assets;assets"])
    cmd.extend(["--add-data", "config;config"])
    
    cmd.append("run.py")
    
    return cmd

def build_mac():
    """构建macOS版本"""
    print("🍎 构建macOS版本...")
    
    icon_path = "assets/icon.icns" if Path("assets/icon.icns").exists() else None
    
    cmd = [
        "pyinstaller",
        "--name=ADB_Assistant",
        "--windowed",
        "--onefile",
        "--clean",
        "--noconfirm",
    ]
    
    if icon_path:
        cmd.extend(["--icon", icon_path])
    
    # macOS需要特定的设置
    cmd.extend(["--osx-bundle-identifier", "com.adb.assistant"])
    
    # 添加资源文件
    cmd.extend(["--add-data", "assets:assets"])
    cmd.extend(["--add-data", "config:config"])
    
    cmd.append("run.py")
    
    return cmd

def build_linux():
    """构建Linux版本"""
    print("🐧 构建Linux版本...")
    
    cmd = [
        "pyinstaller",
        "--name=adb-assistant",
        "--onefile",
        "--clean",
        "--noconfirm",
    ]
    
    # 添加资源文件
    cmd.extend(["--add-data", "assets:assets"])
    cmd.extend(["--add-data", "config:config"])
    
    cmd.append("run.py")
    
    return cmd

def main():
    """主打包函数"""
    print("=" * 50)
    print("    ADB Assistant 打包工具")
    print("=" * 50)
    
    # 检查PyInstaller
    if not check_pyinstaller():
        print("\n❌ 未安装PyInstaller")
        print("   请先安装: pip install pyinstaller")
        return
    
    # 确定平台
    import platform
    system = platform.system()
    
    if system == "Windows":
        build_cmd = build_windows()
        output_dir = "dist/ADB_Assistant.exe"
    elif system == "Darwin":
        build_cmd = build_mac()
        output_dir = "dist/ADB_Assistant.app"
    elif system == "Linux":
        build_cmd = build_linux()
        output_dir = "dist/adb-assistant"
    else:
        print(f"❌ 不支持的操作系统: {system}")
        return
    
    # 显示构建命令
    print(f"\n📦 构建命令:")
    print(f"   {' '.join(build_cmd)}")
    
    # 确认构建
    response = input(f"\n是否开始构建? (y/N): ").strip().lower()
    if response != 'y':
        print("❌ 已取消")
        return
    
    # 执行构建
    import subprocess
    try:
        print(f"\n🔨 正在构建...")
        result = subprocess.run(build_cmd, check=True)
        
        if result.returncode == 0:
            print(f"\n✅ 构建成功!")
            print(f"   输出文件: {output_dir}")
            
            # 复制配置文件示例（如果不存在）
            config_example = Path("config/config.example.json")
            config_file = Path("config/config.json")
            if config_example.exists() and not config_file.exists():
                shutil.copy(config_example, config_file)
                print(f"   已创建配置文件示例: {config_file}")
            
            # 显示后续步骤
            print(f"\n📋 后续步骤:")
            print(f"  1. 确保已安装ADB工具")
            print(f"  2. 连接Android设备并启用USB调试")
            print(f"  3. 运行 {output_dir}")
            
        else:
            print(f"\n❌ 构建失败，返回码: {result.returncode}")
            
    except subprocess.CalledProcessError as e:
        print(f"\n❌ 构建过程出错: {e}")
    except Exception as e:
        print(f"\n❌ 未知错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
