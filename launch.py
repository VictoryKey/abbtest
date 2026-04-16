#!/usr/bin/env python3
"""
ADB Assistant 启动器
提供界面选择：PyQt5桌面版、Web版、CLI版
支持 scrcpy 屏幕镜像
"""

import sys
import os
import subprocess
import platform
import shutil
from pathlib import Path


def clear_screen():
    """清屏"""
    if platform.system() == "Windows":
        os.system("cls")
    else:
        os.system("clear")


def print_header():
    """打印标题"""
    print("=" * 60)
    print("     ADB Assistant v2.0 - Android调试工具")
    print("=" * 60)


def check_adb():
    """检查ADB是否可用"""
    try:
        result = subprocess.run(["adb", "version"],
                              capture_output=True, text=True, timeout=5)
        return result.returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False


def check_scrcpy():
    """检查 scrcpy 是否可用"""
    scrcpy_path = shutil.which("scrcpy")
    if scrcpy_path:
        return True

    # 检查常见位置
    system = platform.system()
    if system == "Darwin":
        paths = ["/Applications/scrcpy.app/Contents/MacOS/scrcpy"]
    elif system == "Linux":
        paths = ["/usr/bin/scrcpy", "/usr/local/bin/scrcpy"]
    elif system == "Windows":
        paths = ["C:\\scrcpy\\scrcpy.exe"]
    else:
        paths = []

    for path in paths:
        if os.path.exists(os.path.expanduser(path)):
            return True
    return False


def get_scrcpy_version():
    """获取 scrcpy 版本"""
    try:
        result = subprocess.run(["scrcpy", "--version"],
                              capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return None


def install_requirements(interface_type):
    """安装依赖"""
    req_files = {
        "qt": "requirements_qt.txt",
        "web": "requirements_web.txt",
        "all": "requirements_all.txt"
    }

    req_file = req_files.get(interface_type)
    if not req_file:
        print(f"❌ 未知的界面类型: {interface_type}")
        return False

    req_path = Path(__file__).parent / req_file
    if not req_path.exists():
        print(f"❌ 找不到依赖文件: {req_file}")
        return False

    print(f"\n📦 安装 {interface_type} 依赖...")
    print(f"   文件: {req_file}")
    print("   (可能需要几分钟，请耐心等待)\n")

    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "--break-system-packages", "-r", str(req_path)],
                      check=True)
        print("✅ 依赖安装成功!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ 安装失败: {e}")
        return False


def check_pyqt5():
    """检查PyQt5是否可用"""
    try:
        from PyQt5.QtWidgets import QApplication
        return True
    except ImportError:
        return False


def check_flask():
    """检查Flask是否可用"""
    try:
        import flask
        return True
    except ImportError:
        return False


def launch_qt():
    """启动PyQt5界面"""
    print("\n🚀 启动 PyQt5 桌面版...")

    # 检查依赖
    if not check_pyqt5():
        print("❌ PyQt5 未安装")
        choice = input("是否立即安装? (y/N): ").strip().lower()
        if choice == 'y':
            if install_requirements("qt"):
                print("\n✅ 安装完成，正在启动...")
                return launch_qt()  # 重新尝试
            else:
                print("❌ 安装失败，请手动安装 PyQt5")
                return False
        else:
            print("请选择其他界面或手动安装 PyQt5")
            return False

    # 检查ADB
    if not check_adb():
        print("\n⚠️  警告: ADB未安装或不在PATH中")
        print("   部分功能可能无法正常工作")
        input("\n按Enter继续...")

    # 检查 scrcpy
    if not check_scrcpy():
        print("\n⚠️  警告: scrcpy 未安装")
        print("   如需屏幕镜像功能，请安装 scrcpy:")
        print("   macOS: brew install scrcpy")
        print("   Linux: sudo apt install scrcpy")

    try:
        script_path = Path(__file__).parent / "qt_ui.py"
        subprocess.run([sys.executable, str(script_path)])
        return True
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        return False


def launch_web():
    """启动Web界面"""
    print("\n🚀 启动 Web 版 (Flask)...")

    # 检查依赖
    if not check_flask():
        print("❌ Flask 未安装")
        choice = input("是否立即安装? (y/N): ").strip().lower()
        if choice == 'y':
            if install_requirements("web"):
                print("\n✅ 安装完成，正在启动...")
                return launch_web()  # 重新尝试
            else:
                print("❌ 安装失败，请手动安装 Flask")
                return False
        else:
            print("请选择其他界面或手动安装 Flask")
            return False

    # 检查ADB
    if not check_adb():
        print("\n⚠️  警告: ADB未安装或不在PATH中")
        print("   部分功能可能无法正常工作")
        input("\n按Enter继续...")

    try:
        script_path = Path(__file__).parent / "web_ui.py"

        print("\n🌐 Web服务器启动中...")
        print("   访问地址: http://localhost:5000")
        print("   按 Ctrl+C 停止服务器\n")

        subprocess.run([sys.executable, str(script_path)])
        return True
    except KeyboardInterrupt:
        print("\n\n🛑 服务器已停止")
        return True
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        return False


def launch_cli():
    """启动CLI界面"""
    print("\n🚀 启动 CLI 版...")

    # 检查ADB
    if not check_adb():
        print("❌ ADB未安装或不在PATH中")
        print("\n请先安装ADB:")
        print("   macOS: brew install android-platform-tools")
        print("   Linux: sudo apt install adb")
        print("   Windows: 下载Android SDK Platform Tools")
        return False

    try:
        script_path = Path(__file__).parent / "cli_interface.py"
        if not script_path.exists():
            print("❌ CLI界面文件不存在")
            return False

        subprocess.run([sys.executable, str(script_path)])
        return True
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        return False


def launch_scrcpy():
    """直接启动 scrcpy"""
    print("\n🖥️  启动 scrcpy 屏幕镜像...")

    if not check_adb():
        print("❌ ADB未安装，请先安装 Android SDK Platform Tools")
        return False

    if not check_scrcpy():
        print("❌ scrcpy 未安装")
        print("\n请先安装 scrcpy:")
        system = platform.system()
        if system == "Darwin":
            print("   brew install scrcpy")
        elif system == "Linux":
            print("   sudo apt install scrcpy")
        else:
            print("   下载地址: https://github.com/Genymobile/scrcpy")
        return False

    # 获取设备列表
    print("\n📱 检查已连接设备...")
    try:
        result = subprocess.run(["adb", "devices"],
                              capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')[1:]
            devices = [l for l in lines if l.strip() and '\t' in l]
            if devices:
                print(f"   找到 {len(devices)} 个设备:")
                for d in devices:
                    parts = d.split('\t')
                    print(f"     - {parts[0]} ({parts[1].strip()})")
            else:
                print("   未连接设备，请先连接 Android 设备")
                print("   USB: 连接设备后运行 adb devices")
                print("   无线: adb connect <IP:PORT>")
    except Exception as e:
        print(f"   无法获取设备列表: {e}")

    print("\n🚀 启动 scrcpy...")
    print("   按 Ctrl+C 停止\n")

    try:
        subprocess.run(["scrcpy"])
        return True
    except KeyboardInterrupt:
        print("\n\n🛑 已停止 scrcpy")
        return True
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        return False


def launch_terminal():
    """启动简单的终端界面"""
    print("\n📟 ADB 终端模式")
    print("=" * 40)

    if not check_adb():
        print("❌ ADB不可用，请先安装")
        return False

    print("可用命令:")
    print("  adb devices      - 列出设备")
    print("  adb shell       - 进入shell")
    print("  scrcpy          - 启动屏幕镜像")
    print("  exit            - 退出")
    print("  help            - 显示帮助")
    print("  quit            - 退出")
    print("=" * 40)

    while True:
        try:
            cmd = input("\nadb> ").strip()

            if not cmd:
                continue

            if cmd.lower() in ['exit', 'quit']:
                print("再见!")
                break

            if cmd.lower() == 'help':
                print("\n常用ADB命令:")
                print("  adb devices                   - 列出设备")
                print("  adb connect <ip:port>        - 无线连接")
                print("  adb install <apk>            - 安装应用")
                print("  adb uninstall <package>       - 卸载应用")
                print("  adb pull <remote> <local>     - 拉取文件")
                print("  adb push <local> <remote>     - 推送文件")
                print("  adb shell                     - 进入shell")
                print("  adb logcat                    - 查看日志")
                print("  adb reboot                    - 重启设备")
                print("  adb screencap -p > screen.png - 截屏")
                print("  scrcpy                        - 屏幕镜像")
                continue

            # 特殊命令
            if cmd.lower() == 'scrcpy':
                launch_scrcpy()
                continue

            # 添加adb前缀
            if not cmd.startswith("adb ") and not cmd.startswith("scrcpy"):
                cmd = f"adb {cmd}"

            # 执行命令
            try:
                result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

                if result.stdout:
                    print(result.stdout)

                if result.stderr:
                    print(f"错误: {result.stderr}")

                if result.returncode != 0:
                    print(f"命令执行失败 (退出码: {result.returncode})")

            except Exception as e:
                print(f"执行错误: {e}")

        except KeyboardInterrupt:
            print("\n\n退出终端模式")
            break
        except EOFError:
            print("\n退出终端模式")
            break

    return True


def install_all():
    """安装所有依赖"""
    print("\n📦 安装所有依赖")
    print("=" * 40)

    print("将安装:")
    print("  - Flask (Web界面)")
    print("  - PyQt5 (桌面界面)")
    print("  - 其他依赖")
    print("\n这可能需要几分钟...")

    choice = input("\n是否继续? (y/N): ").strip().lower()
    if choice != 'y':
        print("取消安装")
        return False

    if install_requirements("all"):
        print("\n✅ 所有依赖安装完成!")
        print("现在可以启动任何界面")
        input("\n按Enter继续...")
        return True
    else:
        print("❌ 安装失败")


def show_system_info():
    """显示系统信息"""
    print("\n🖥️  系统信息")
    print("=" * 40)

    # 系统
    print(f"系统: {platform.system()} {platform.release()}")
    print(f"架构: {platform.machine()}")
    print(f"Python: {platform.python_version()}")

    # ADB状态
    adb_ok = check_adb()
    print(f"ADB: {'✅ 可用' if adb_ok else '❌ 不可用'}")

    if adb_ok:
        try:
            result = subprocess.run(["adb", "version"],
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                version = result.stdout.split('\n')[0]
                print(f"   {version}")
        except Exception:
            pass

    # scrcpy 状态
    scrcpy_ok = check_scrcpy()
    print(f"scrcpy: {'✅ 已安装' if scrcpy_ok else '❌ 未安装'}")

    if scrcpy_ok:
        version = get_scrcpy_version()
        if version:
            print(f"   {version}")

    # 依赖状态
    print(f"PyQt5: {'✅ 已安装' if check_pyqt5() else '❌ 未安装'}")
    print(f"Flask: {'✅ 已安装' if check_flask() else '❌ 未安装'}")

    print("=" * 40)

    # 快速修复建议
    if not adb_ok or not scrcpy_ok or not check_pyqt5():
        print("\n💡 快速安装:")
        system = platform.system()
        if system == "Darwin":
            if not adb_ok:
                print("   ADB: brew install android-platform-tools")
            if not scrcpy_ok:
                print("   scrcpy: brew install scrcpy")
        elif system == "Linux":
            if not adb_ok:
                print("   ADB: sudo apt install adb")
            if not scrcpy_ok:
                print("   scrcpy: sudo apt install scrcpy")


def main():
    """主函数"""
    while True:
        clear_screen()
        print_header()

        print("\n🖥️  选择启动界面:")
        print("  1. PyQt5 桌面版 (推荐)")
        print("  2. Web 版 (浏览器访问)")
        print("  3. CLI 终端版")
        print("  4. 简单终端模式")
        print("")
        print("🖥️  屏幕镜像:")
        print("  5. 直接启动 scrcpy")
        print("")
        print("🔧 工具:")
        print("  6. 安装所有依赖")
        print("  7. 显示系统信息")
        print("  0. 退出")
        print("")

        try:
            choice = input("请选择 [0-7]: ").strip()

            if choice == '0':
                print("\n再见!")
                break

            elif choice == '1':
                launch_qt()

            elif choice == '2':
                launch_web()

            elif choice == '3':
                launch_cli()

            elif choice == '4':
                launch_terminal()

            elif choice == '5':
                launch_scrcpy()
                input("\n按Enter继续...")

            elif choice == '6':
                install_all()

            elif choice == '7':
                show_system_info()
                input("\n按Enter继续...")

            else:
                print("\n❌ 无效选择，请重新输入")
                input("\n按Enter继续...")
                continue

            # 询问是否继续
            if choice not in ['5']:
                print("\n" + "=" * 40)
                cont = input("返回主菜单? (Y/n): ").strip().lower()
                if cont == 'n':
                    print("再见!")
                    break

        except KeyboardInterrupt:
            print("\n\n退出程序")
            break


if __name__ == "__main__":
    main()
