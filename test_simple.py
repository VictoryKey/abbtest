#!/usr/bin/env python3
"""
简单测试脚本 - 检查核心模块是否正常工作
"""

import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

def test_core_modules():
    """测试核心模块"""
    print("🔍 测试核心模块...")
    
    try:
        from core.adb_manager import ADBManager
        print("✅ ADBManager 导入成功")
        
        adb = ADBManager()
        print(f"✅ ADBManager 实例化成功")
        
        # 检查ADB
        if adb.check_adb_installed():
            print("✅ ADB 已安装")
        else:
            print("⚠️  ADB 未安装或不在PATH中")
            
        # 获取设备列表
        devices = adb.get_devices()
        print(f"✅ 获取设备列表成功: {len(devices)} 个设备")
        
    except Exception as e:
        print(f"❌ ADBManager 测试失败: {e}")
        return False
    
    try:
        from core.file_manager import FileManager
        print("✅ FileManager 导入成功")
    except Exception as e:
        print(f"❌ FileManager 导入失败: {e}")
        return False
    
    try:
        from core.privilege_escalation import PrivilegeEscalator
        print("✅ PrivilegeEscalator 导入成功")
    except Exception as e:
        print(f"❌ PrivilegeEscalator 导入失败: {e}")
        return False
    
    return True

def test_ui_modules():
    """测试UI模块"""
    print("\n🔍 测试UI模块...")
    
    # 测试PyQt5
    try:
        from PyQt5.QtWidgets import QApplication
        print("✅ PyQt5 可用")
    except ImportError:
        print("❌ PyQt5 未安装")
    
    # 测试Flask
    try:
        import flask
        print("✅ Flask 可用")
    except ImportError:
        print("❌ Flask 未安装")
    
    # 测试Tkinter
    try:
        import tkinter
        print("✅ Tkinter 可用")
    except ImportError:
        print("❌ Tkinter 未安装")
    
    return True

def test_scripts():
    """测试脚本文件"""
    print("\n🔍 测试脚本文件...")
    
    scripts = [
        ("qt_ui.py", "PyQt5界面"),
        ("web_ui.py", "Web界面"),
        ("cli_interface.py", "CLI界面"),
        ("launch.py", "启动器"),
    ]
    
    for script_name, description in scripts:
        script_path = Path(__file__).parent / script_name
        if script_path.exists():
            print(f"✅ {description} 文件存在: {script_name}")
        else:
            print(f"❌ {description} 文件不存在: {script_name}")
    
    return True

def main():
    print("=" * 60)
    print("     ADB Assistant - 兼容性测试")
    print("=" * 60)
    
    # 系统信息
    import platform
    print(f"\n🖥️  系统信息:")
    print(f"    系统: {platform.system()} {platform.release()}")
    print(f"    Python: {platform.python_version()}")
    
    # 测试
    test_core_modules()
    test_ui_modules()
    test_scripts()
    
    print("\n" + "=" * 60)
    print("📋 使用建议:")
    print("")
    
    # 检查macOS版本
    if platform.system() == "Darwin":
        try:
            mac_ver = platform.mac_ver()[0]
            print(f"    检测到 macOS {mac_ver}")
            print("")
            
            # 提供建议
            print("    推荐界面:")
            print("      1. PyQt5 桌面版 (兼容性好)")
            print("      2. Web 版 (浏览器访问)")
            print("      3. CLI 终端版")
            print("")
            print("    启动方式:")
            print("      python launch.py")
        except:
            pass
    
    print("=" * 60)

if __name__ == "__main__":
    main()