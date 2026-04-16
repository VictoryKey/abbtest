#!/usr/bin/env python3
"""
ADB可用性检查工具 - 增强版
包含 macOS 兼容性检测和 scrcpy 检测
"""

import subprocess
import shutil
import platform
import os
import sys
from pathlib import Path


def check_adb_availability():
    """
    检查ADB是否可用

    Returns:
        dict: {
            "available": bool,
            "message": str,
            "adb_path": str or None,
            "version": str or None
        }
    """
    result = {
        "available": False,
        "message": "",
        "adb_path": None,
        "version": None,
        "system": platform.system()
    }

    # 尝试查找adb可执行文件
    adb_paths = []

    # 系统PATH中查找
    adb_path = shutil.which("adb")
    if adb_path:
        adb_paths.append(adb_path)

    # 常见安装位置
    system = platform.system()
    if system == "Darwin":  # macOS
        common_paths = [
            "/usr/local/bin/adb",
            "/opt/homebrew/bin/adb",
            "/usr/bin/adb",
            str(Path.home() / "Library/Android/sdk/platform-tools/adb"),
            "/Applications/Android Studio.app/Contents/sdk/platform-tools/adb"
        ]
    elif system == "Linux":
        common_paths = [
            "/usr/bin/adb",
            "/usr/local/bin/adb",
            "/opt/android-sdk/platform-tools/adb",
            str(Path.home() / "Android/Sdk/platform-tools/adb")
        ]
    elif system == "Windows":
        common_paths = [
            "C:\\Program Files\\Android\\Android Studio\\platform-tools\\adb.exe",
            os.path.expandvars("%LOCALAPPDATA%\\Android\\Sdk\\platform-tools\\adb.exe"),
            "C:\\Android\\platform-tools\\adb.exe"
        ]
    else:
        common_paths = []

    for path in common_paths:
        expanded_path = Path(path).expanduser()
        if expanded_path.exists():
            adb_paths.append(str(expanded_path))

    # 去除重复
    adb_paths = list(dict.fromkeys(adb_paths))

    if not adb_paths:
        result["message"] = "未找到ADB可执行文件"
        return result

    # 尝试每个路径，直到找到可用的
    for adb_path in adb_paths:
        try:
            # 检查adb版本
            cmd = [adb_path, "version"]
            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5
            )

            if process.returncode == 0:
                # 解析版本信息
                version_output = process.stdout
                lines = version_output.strip().split('\n')
                version = lines[0] if lines else "Unknown"

                result["available"] = True
                result["message"] = "ADB可用"
                result["adb_path"] = adb_path
                result["version"] = version
                return result

        except (subprocess.TimeoutExpired, FileNotFoundError, PermissionError):
            continue
        except Exception:
            continue

    # 如果所有路径都失败
    result["message"] = f"找到ADB路径但无法执行: {adb_paths}"
    return result


def check_scrcpy_availability():
    """
    检查 scrcpy 是否可用

    Returns:
        dict: {
            "available": bool,
            "message": str,
            "scrcpy_path": str or None,
            "version": str or None
        }
    """
    result = {
        "available": False,
        "message": "",
        "scrcpy_path": None,
        "version": None,
        "system": platform.system()
    }

    scrcpy_paths = []

    # 系统PATH中查找
    scrcpy_path = shutil.which("scrcpy")
    if scrcpy_path:
        scrcpy_paths.append(scrcpy_path)

    # 常见安装位置
    system = platform.system()
    if system == "Darwin":  # macOS
        common_paths = [
            "/Applications/scrcpy.app/Contents/MacOS/scrcpy",
            "/usr/local/bin/scrcpy",
            "/opt/homebrew/bin/scrcpy",
        ]
    elif system == "Linux":
        common_paths = [
            "/usr/bin/scrcpy",
            "/usr/local/bin/scrcpy",
            str(Path.home() / ".local/bin/scrcpy"),
        ]
    elif system == "Windows":
        common_paths = [
            "C:\\scrcpy\\scrcpy.exe",
            os.path.expandvars("%USERPROFILE%\\scrcpy\\scrcpy.exe"),
        ]
    else:
        common_paths = []

    for path in common_paths:
        expanded_path = Path(path).expanduser()
        if expanded_path.exists():
            scrcpy_paths.append(str(expanded_path))

    scrcpy_paths = list(dict.fromkeys(scrcpy_paths))

    if not scrcpy_paths:
        result["message"] = "未找到scrcpy可执行文件"
        return result

    # 尝试每个路径
    for scrcpy_path in scrcpy_paths:
        try:
            cmd = [scrcpy_path, "--version"]
            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5
            )

            if process.returncode == 0:
                version = process.stdout.strip()

                result["available"] = True
                result["message"] = "scrcpy可用"
                result["scrcpy_path"] = scrcpy_path
                result["version"] = version
                return result

        except (subprocess.TimeoutExpired, FileNotFoundError, PermissionError):
            continue
        except Exception:
            continue

    result["message"] = f"找到scrcpy路径但无法执行: {scrcpy_paths}"
    return result


def check_device_connection(adb_path=None):
    """
    检查设备连接状态

    Args:
        adb_path: 指定adb路径，如为None则自动查找

    Returns:
        dict: {
            "connected": bool,
            "devices": list,
            "message": str
        }
    """
    result = {
        "connected": False,
        "devices": [],
        "message": ""
    }

    # 获取adb路径
    if not adb_path:
        check_result = check_adb_availability()
        if not check_result["available"]:
            result["message"] = "ADB不可用"
            return result
        adb_path = check_result["adb_path"]

    try:
        # 列出设备
        cmd = [adb_path, "devices"]
        process = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=10
        )

        if process.returncode != 0:
            result["message"] = f"执行失败: {process.stderr}"
            return result

        # 解析设备列表
        lines = process.stdout.strip().split('\n')
        if len(lines) <= 1:
            result["message"] = "未连接任何设备"
            return result

        devices = []
        for line in lines[1:]:  # 跳过第一行标题
            if line.strip():
                parts = line.split('\t')
                if len(parts) >= 2:
                    device_id = parts[0].strip()
                    status = parts[1].strip()
                    device_type = "usb" if "usb" in status.lower() else "wifi"

                    # 尝试获取设备型号
                    model = ""
                    try:
                        model_result = subprocess.run(
                            [adb_path, "-s", device_id, "shell", "getprop", "ro.product.model"],
                            capture_output=True,
                            text=True,
                            timeout=5
                        )
                        if model_result.returncode == 0:
                            model = model_result.stdout.strip()
                    except Exception:
                        pass

                    devices.append({
                        "id": device_id,
                        "status": status,
                        "type": device_type,
                        "model": model
                    })

        result["connected"] = len(devices) > 0
        result["devices"] = devices
        result["message"] = f"找到 {len(devices)} 个设备"
        return result

    except subprocess.TimeoutExpired:
        result["message"] = "命令执行超时"
        return result
    except Exception as e:
        result["message"] = f"检查连接失败: {e}"
        return result


def get_system_info():
    """
    获取系统信息

    Returns:
        dict: 系统信息
    """
    info = {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "python_version": platform.python_version(),
    }

    # macOS 特定信息
    if info["system"] == "Darwin":
        try:
            result = subprocess.run(["sw_vers"], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                for line in result.stdout.strip().split('\n'):
                    if 'ProductName' in line:
                        info["macos_name"] = line.split(':')[1].strip()
                    elif 'ProductVersion' in line:
                        info["macos_version"] = line.split(':')[1].strip()
        except Exception:
            pass

    # 检查依赖
    info["dependencies"] = {}

    # PyQt5
    try:
        from PyQt5.QtWidgets import QApplication
        info["dependencies"]["pyqt5"] = True
    except ImportError:
        info["dependencies"]["pyqt5"] = False

    # Flask
    try:
        import flask
        info["dependencies"]["flask"] = True
        info["dependencies"]["flask_version"] = flask.__version__
    except ImportError:
        info["dependencies"]["flask"] = False

    # ADB
    adb_status = check_adb_availability()
    info["dependencies"]["adb"] = adb_status["available"]
    info["dependencies"]["adb_path"] = adb_status.get("adb_path")
    info["dependencies"]["adb_version"] = adb_status.get("version")

    # scrcpy
    scrcpy_status = check_scrcpy_availability()
    info["dependencies"]["scrcpy"] = scrcpy_status["available"]
    info["dependencies"]["scrcpy_path"] = scrcpy_status.get("scrcpy_path")
    info["dependencies"]["scrcpy_version"] = scrcpy_status.get("version")

    return info


def print_system_report():
    """打印系统诊断报告"""
    print("=" * 60)
    print("        ADB Assistant - 系统诊断报告")
    print("=" * 60)

    info = get_system_info()

    # 系统信息
    print(f"\n🖥️  系统信息:")
    print(f"   系统: {info['system']} {info.get('macos_name', '')}")
    print(f"   版本: {info.get('macos_version', info['release'])}")
    print(f"   架构: {info['machine']}")
    print(f"   Python: {info['python_version']}")

    # 依赖状态
    print(f"\n📦 依赖状态:")

    deps = info["dependencies"]
    print(f"   ADB: {'✅ 已安装' if deps.get('adb') else '❌ 未安装'}")
    if deps.get('adb_path'):
        print(f"      路径: {deps['adb_path']}")
    if deps.get('adb_version'):
        version_line = deps['adb_version'].split('\n')[0]
        print(f"      {version_line}")

    print(f"   scrcpy: {'✅ 已安装' if deps.get('scrcpy') else '❌ 未安装'}")
    if deps.get('scrcpy_path'):
        print(f"      路径: {deps['scrcpy_path']}")
    if deps.get('scrcpy_version'):
        print(f"      {deps['scrcpy_version']}")

    print(f"   PyQt5: {'✅ 已安装' if deps.get('pyqt5') else '❌ 未安装'}")
    print(f"   Flask: {'✅ 已安装' if deps.get('flask') else '❌ 未安装'}")
    if deps.get('flask') and deps.get('flask_version'):
        print(f"      版本: {deps['flask_version']}")

    # 设备连接
    print(f"\n📱 设备连接:")
    device_status = check_device_connection(deps.get('adb_path'))
    if device_status["connected"]:
        print(f"   状态: 已连接 {len(device_status['devices'])} 个设备")
        for device in device_status["devices"]:
            model = f" ({device.get('model', '')})" if device.get('model') else ""
            print(f"   - {device['id']}{model} [{device['type']}]")
    else:
        print(f"   状态: {device_status['message']}")

    # 快速修复建议
    print(f"\n💡 快速安装 (如需要):")
    system = info["system"]
    if system == "Darwin":
        print("   ADB:     brew install android-platform-tools")
        print("   scrcpy:  brew install scrcpy")
        print("   PyQt5:   pip install PyQt5")
    elif system == "Linux":
        print("   ADB:     sudo apt install adb")
        print("   scrcpy:  sudo apt install scrcpy")
        print("   PyQt5:   pip install PyQt5")
    else:
        print("   请访问以下网址获取安装指导:")
        print("   - ADB: https://developer.android.com/studio/releases/platform-tools")
        print("   - scrcpy: https://github.com/Genymobile/scrcpy")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    print_system_report()

    print("\n📋 单独检查:")
    print("-" * 40)

    print("\n🔍 检查ADB可用性...")
    adb_status = check_adb_availability()
    print(f"   可用: {adb_status['available']}")
    print(f"   消息: {adb_status['message']}")
    print(f"   路径: {adb_status['adb_path']}")
    print(f"   版本: {adb_status['version']}")

    print("\n🔍 检查scrcpy可用性...")
    scrcpy_status = check_scrcpy_availability()
    print(f"   可用: {scrcpy_status['available']}")
    print(f"   消息: {scrcpy_status['message']}")
    print(f"   路径: {scrcpy_status['scrcpy_path']}")
    print(f"   版本: {scrcpy_status['version']}")

    print("\n🔍 检查设备连接...")
    device_status = check_device_connection(adb_status.get('adb_path'))
    print(f"   已连接: {device_status['connected']}")
    print(f"   消息: {device_status['message']}")
    print(f"   设备列表: {device_status['devices']}")
