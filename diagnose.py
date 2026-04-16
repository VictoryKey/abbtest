#!/usr/bin/env python3
"""
ADB Assistant 诊断工具
检查macOS兼容性问题
"""

import sys
import platform
import subprocess
from pathlib import Path

def check_system():
    """检查系统信息"""
    print("=" * 50)
    print("系统诊断报告")
    print("=" * 50)
    
    # 系统信息
    print(f"\n📊 系统信息:")
    print(f"  系统: {platform.system()} {platform.release()}")
    print(f"  版本: {platform.version()}")
    print(f"  机器: {platform.machine()}")
    print(f"  Python: {platform.python_version()}")
    
    # macOS 特定信息
    if platform.system() == "Darwin":
        try:
            result = subprocess.run(["sw_vers"], capture_output=True, text=True)
            if result.returncode == 0:
                print(f"\n🍎 macOS 详细信息:")
                for line in result.stdout.strip().split('\n'):
                    print(f"  {line}")
        except:
            pass

def check_dependencies():
    """检查依赖库"""
    print(f"\n📦 依赖库检查:")
    
    libraries = [
        ("tkinter", "Python内置", True),
        ("PIL", "图像处理", False),
        ("PyQt5", "备用GUI框架", False),
        ("wxPython", "备用GUI框架", False),
        ("flask", "Web界面", False),
    ]
    
    for lib, desc, required in libraries:
        try:
            if lib == "tkinter":
                import tkinter
                version = tkinter.TkVersion
                print(f"  ✅ {lib}: {desc} (版本: {version})")
            elif lib == "PIL":
                import PIL
                version = PIL.__version__
                print(f"  ✅ {lib}: {desc} (版本: {version})")
            elif lib == "PyQt5":
                import PyQt5
                from PyQt5.QtCore import QT_VERSION_STR
                print(f"  ✅ {lib}: {desc} (版本: {QT_VERSION_STR})")
            elif lib == "wxPython":
                import wx
                version = wx.__version__
                print(f"  ✅ {lib}: {desc} (版本: {version})")
            elif lib == "flask":
                import flask
                version = flask.__version__
                print(f"  ✅ {lib}: {desc} (版本: {version})")
        except ImportError as e:
            if required:
                print(f"  ❌ {lib}: {desc} (缺少: {e})")
            else:
                print(f"  ⚠️  {lib}: {desc} (未安装)")

def test_tkinter():
    """测试tkinter功能"""
    print(f"\n🎨 测试tkinter GUI:")
    try:
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()  # 不显示窗口
        
        # 测试基本功能
        root.update()
        print("  ✅ Tkinter 基本功能正常")
        
        # 测试字体
        fonts = tk.font.families()
        print(f"  ✅ 可用字体: {len(fonts)} 种")
        
        # 测试图像支持
        try:
            from PIL import ImageTk
            print("  ✅ PIL图像支持正常")
        except ImportError:
            print("  ⚠️  PIL图像支持不可用")
        
        root.destroy()
        return True
    except Exception as e:
        print(f"  ❌ Tkinter 测试失败: {e}")
        return False

def check_adb():
    """检查ADB"""
    print(f"\n📱 检查ADB:")
    try:
        result = subprocess.run(["adb", "--version"], 
                              capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            print(f"  ✅ ADB可用: {version_line}")
            return True
        else:
            print(f"  ❌ ADB不可用: {result.stderr}")
            return False
    except (subprocess.TimeoutExpired, FileNotFoundError):
        print("  ❌ 未找到ADB")
        return False

def main():
    """主函数"""
    check_system()
    check_dependencies()
    tk_ok = test_tkinter()
    check_adb()
    
    print("\n" + "=" * 50)
    print("诊断建议")
    print("=" * 50)
    
    if platform.system() == "Darwin":
        print(f"\n🍎 macOS 版本兼容性问题解决方案:")
        print(f"\n1. 推荐方案: 使用 Web 界面 (无版本限制)")
        print(f"   运行: python web_ui.py")
        
        print(f"\n2. 备用方案: 使用 PyQt5 (兼容性更好)")
        print(f"   安装: pip install pyqt5")
        print(f"   运行: python qt_ui.py")
        
        print(f"\n3. 升级方案: 更新 macOS 系统")
        print(f"   当前可能是 macOS 10.12，建议升级到 10.14+")
        
        print(f"\n4. 降级方案: 使用旧版 Python 库")
        print(f"   降级 tkinter 相关库的版本")
    
    if not tk_ok:
        print(f"\n⚠️  当前环境 Tkinter 可能无法正常工作")
        print(f"   建议使用 Web 界面或 PyQt5 替代方案")

if __name__ == "__main__":
    main()
