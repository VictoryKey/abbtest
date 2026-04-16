#!/usr/bin/env python3
"""
ADB Assistant - 启动脚本
注意：此Tkinter版本在macOS 10.12上可能无法运行
建议使用 launch.py 选择 PyQt5 或 Web 版本
"""

import os
import sys
import subprocess
import platform
from pathlib import Path

def check_compatibility():
    """检查系统兼容性"""
    # 检查macOS版本
    if platform.system() == "Darwin":
        try:
            # macOS版本检查
            mac_ver = platform.mac_ver()[0]  # 例如 '10.12.6'
            if mac_ver:
                major_version = int(mac_ver.split('.')[0])
                if major_version < 11:
                    print(f"⚠️  检测到 macOS {mac_ver}，Tkinter可能存在兼容性问题")
                    print("   推荐使用以下替代方案:")
                    print("     1. 运行 'python launch.py' 选择 PyQt5 桌面版")
                    print("     2. 运行 'python launch.py' 选择 Web 版")
                    print("     3. 运行 'python cli_interface.py' 使用命令行版")
                    print()
                    print("   是否继续使用Tkinter版本? (可能会失败)")
                    choice = input("   继续? (y/N): ").strip().lower()
                    if choice != 'y':
                        print("\n🚀 正在启动启动器...")
                        launch_script = Path(__file__).parent / "launch.py"
                        subprocess.run([sys.executable, str(launch_script)])
                        sys.exit(0)
        except (ValueError, IndexError):
            pass
    
    return True

def check_dependencies():
    """检查依赖"""
    missing_deps = []
    
    # 检查Python版本
    if sys.version_info < (3, 8):
        missing_deps.append("Python 3.8+")
    
    # 检查必要模块
    try:
        import tkinter
    except ImportError:
        missing_deps.append("tkinter (可能需要安装python3-tk)")
    
    try:
        import PIL
    except ImportError:
        print("⚠️  Pillow未安装，某些图标功能可能不可用")
        print("   可以通过运行安装: pip install pillow")
    
    return missing_deps

def install_dependencies():
    """安装依赖"""
    print("🔧 安装依赖包...")
    try:
        requirements_file = Path(__file__).parent / "requirements.txt"
        subprocess.run([sys.executable, "-m", "pip", "install", "--break-system-packages", "-r", str(requirements_file)],
                      check=True)
        print("✅ 依赖安装完成")
        return True
    except Exception as e:
        print(f"❌ 安装失败: {e}")
        return False

def main():
    """主函数"""
    print("=" * 50)
    print("    ADB Assistant - Android调试工具")
    print("=" * 50)
    
    # 检查兼容性
    check_compatibility()
    
    # 检查依赖
    missing = check_dependencies()
    if missing:
        print(f"\n❌ 缺少必要依赖:")
        for dep in missing:
            print(f"  - {dep}")
        
        response = input("\n是否尝试自动安装? (y/N): ").strip().lower()
        if response == 'y':
            if not install_dependencies():
                print("\n⚠️  请手动安装依赖后重试")
                input("按Enter键退出...")
                return
        else:
            print("\n⚠️  请手动安装依赖后重试")
            input("按Enter键退出...")
            return
    
    # 检查ADB
    print("\n🔍 检查ADB...")
    try:
        result = subprocess.run(["adb", "--version"], 
                              capture_output=True, 
                              text=True, 
                              timeout=5)
        if result.returncode == 0:
            print("✅ ADB已安装")
            version_line = result.stdout.split('\n')[0]
            print(f"   版本: {version_line}")
        else:
            print("⚠️  ADB未正确安装")
            print("   请从以下地址安装Android Platform Tools:")
            print("   https://developer.android.com/studio/releases/platform-tools")
    except (subprocess.TimeoutExpired, FileNotFoundError):
        print("❌ 未找到ADB")
        print("   请从以下地址安装Android Platform Tools:")
        print("   https://developer.android.com/studio/releases/platform-tools")
        print("\n⚠️  您仍然可以运行程序，但需要ADB才能连接设备")
    
    # 启动主程序
    print("\n🚀 启动ADB Assistant...")
    try:
        # 添加当前目录到Python路径
        sys.path.insert(0, str(Path(__file__).parent))
        
        from main import main as app_main
        app_main()
        
    except KeyboardInterrupt:
        print("\n👋 程序已退出")
    except Exception as e:
        print(f"\n❌ 程序启动失败: {e}")
        import traceback
        traceback.print_exc()
        input("\n按Enter键退出...")

if __name__ == "__main__":
    main()
