#!/usr/bin/env python3
"""
ADB Assistant - 主程序入口
智能Android调试工具，支持自动提权和文件管理
"""

import sys
import os
from pathlib import Path

# 添加项目路径
project_dir = Path(__file__).parent
sys.path.insert(0, str(project_dir))

from gui.main_window import ADBAssistantApp

def main():
    """主函数"""
    try:
        # 检查ADB是否可用
        from utils.adb_checker import check_adb_availability
        adb_status = check_adb_availability()
        
        if not adb_status["available"]:
            print(f"⚠️  ADB不可用: {adb_status['message']}")
            print("请先安装Android Platform Tools:")
            print("  macOS: brew install android-platform-tools")
            print("  Ubuntu: sudo apt install android-tools-adb")
            print("  Windows: 下载 https://developer.android.com/studio/releases/platform-tools")
            
            # 询问是否继续
            response = input("是否继续运行? (y/N): ").strip().lower()
            if response != 'y':
                sys.exit(1)
        
        # 启动GUI应用
        app = ADBAssistantApp()
        app.run()
        
    except KeyboardInterrupt:
        print("\n👋 用户中断程序")
        sys.exit(0)
    except Exception as e:
        print(f"❌ 程序启动失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
