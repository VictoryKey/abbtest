#!/usr/bin/env python3
"""
ADB Assistant - 主窗口界面 (Tkinter - 兼容版)
包含 scrcpy、应用管理、日志查看等功能
注意: macOS 上推荐使用 PyQt5 版本 (qt_ui.py)
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import threading
import subprocess
import time
import platform
from pathlib import Path

# 导入项目模块
from utils.adb_checker import check_adb_availability, check_device_connection, check_scrcpy_availability
from core.adb_manager import ADBManager
from core.file_manager import FileManager
from core.privilege_escalation import PrivilegeEscalator
from core.scrcpy_manager import ScrcpyManager, get_quick_options


class ADBAssistantApp:
    """主应用程序类"""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("ADB Assistant v2.0")
        self.root.geometry("1200x750")

        # 检测 macOS
        self.is_macos = platform.system() == "Darwin"

        # 设置图标
        self.set_icon()

        # 初始化管理器
        self.adb_manager = None
        self.file_manager = None
        self.privilege_escalator = None
        self.scrcpy_manager = None

        # 当前设备
        self.current_device = None
        self.devices = []

        # 当前路径
        self.current_path = "/sdcard/"

        # 创建UI
        self.setup_ui()

        # 检查ADB状态
        self.check_adb_status()

        # 如果是 macOS，显示推荐提示
        if self.is_macos:
            self.show_macos_recommendation()

    def set_icon(self):
        """设置窗口图标"""
        try:
            icon_path = Path(__file__).parent.parent / "assets" / "icon.png"
            if icon_path.exists():
                from PIL import Image, ImageTk
                img = Image.open(icon_path)
                photo = ImageTk.PhotoImage(img)
                self.root.iconphoto(False, photo)
        except Exception:
            pass

    def show_macos_recommendation(self):
        """显示 macOS 推荐提示"""
        if self.is_macos:
            messagebox.showinfo(
                "推荐使用 PyQt5 版本",
                "在 macOS 上，Tkinter 版本可能存在兼容性问题。\n\n"
                "推荐使用 PyQt5 版本以获得更好的体验:\n"
                "  python launch.py\n"
                "  然后选择 1 (PyQt5 桌面版)\n\n"
                "或直接运行:\n"
                "  python qt_ui.py"
            )

    def setup_ui(self):
        """设置用户界面"""
        # 创建菜单栏
        self.setup_menu()

        # 主布局
        main_pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 左侧面板
        left_frame = ttk.Frame(main_pane, width=260)
        self.setup_left_panel(left_frame)
        main_pane.add(left_frame, weight=1)

        # 右侧面板
        right_frame = ttk.Frame(main_pane)
        self.setup_right_panel(right_frame)
        main_pane.add(right_frame, weight=4)

        # 底部状态栏
        self.setup_status_bar()

    def setup_menu(self):
        """设置菜单栏"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="刷新设备", command=self.scan_devices, accelerator="F5")
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit, accelerator="Ctrl+Q")

        # 设备菜单
        device_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="设备", menu=device_menu)
        device_menu.add_command(label="扫描设备", command=self.scan_devices)
        device_menu.add_command(label="无线连接", command=self.connect_wireless)
        device_menu.add_command(label="断开连接", command=self.disconnect_device)
        device_menu.add_separator()
        device_menu.add_command(label="重启ADB服务", command=self.restart_adb)
        device_menu.add_command(label="重启设备", command=self.reboot_device)

        # 工具菜单
        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="工具", menu=tools_menu)
        tools_menu.add_command(label="屏幕截图", command=self.take_screenshot, accelerator="Ctrl+S")
        tools_menu.add_command(label="屏幕录制", command=self.record_screen)
        tools_menu.add_separator()
        tools_menu.add_command(label="启动 scrcpy", command=self.start_scrcpy, accelerator="Ctrl+R")
        tools_menu.add_command(label="停止 scrcpy", command=self.stop_scrcpy)
        tools_menu.add_separator()
        tools_menu.add_command(label="查看日志", command=self.view_logcat, accelerator="Ctrl+L")
        tools_menu.add_command(label="安装 APK", command=self.install_apk)
        tools_menu.add_separator()
        tools_menu.add_command(label="应用管理", command=self.open_app_manager)

        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="使用说明", command=self.show_help)
        help_menu.add_command(label="诊断工具", command=self.run_diagnose)
        help_menu.add_command(label="关于", command=self.show_about)

    def setup_left_panel(self, parent):
        """设置左侧设备面板"""
        # 设备连接标题
        ttk.Label(parent, text="📱 设备连接", font=("Arial", 12, "bold")).pack(pady=10)

        # 设备列表框架
        device_frame = ttk.LabelFrame(parent, text="已连接设备", padding=10)
        device_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 设备列表
        self.device_listbox = tk.Listbox(device_frame, height=8)
        self.device_listbox.pack(fill=tk.BOTH, expand=True)
        self.device_listbox.bind('<<ListboxSelect>>', self.on_device_select)
        self.device_listbox.bind('<Double-Button-1>', lambda e: self.connect_device())

        # 设备操作按钮
        btn_frame = ttk.Frame(device_frame)
        btn_frame.pack(fill=tk.X, pady=5)

        ttk.Button(btn_frame, text="刷新", command=self.scan_devices, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="连接", command=self.connect_device, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="断开", command=self.disconnect_device, width=8).pack(side=tk.LEFT, padx=2)

        # 无线连接区域
        wifi_frame = ttk.LabelFrame(parent, text="📡 无线连接", padding=10)
        wifi_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(wifi_frame, text="IP地址:").pack(anchor=tk.W)
        self.ip_entry = ttk.Entry(wifi_frame)
        self.ip_entry.pack(fill=tk.X, pady=(0, 5))
        self.ip_entry.insert(0, "192.168.1.")

        ttk.Label(wifi_frame, text="端口:").pack(anchor=tk.W)
        self.port_entry = ttk.Entry(wifi_frame)
        self.port_entry.pack(fill=tk.X)
        self.port_entry.insert(0, "5555")

        ttk.Button(wifi_frame, text="无线连接", command=self.connect_wireless).pack(pady=5)

        # scrcpy 区域
        scrcpy_frame = ttk.LabelFrame(parent, text="🖥️ scrcpy 屏幕镜像", padding=10)
        scrcpy_frame.pack(fill=tk.X, padx=5, pady=5)

        self.scrcpy_status_label = ttk.Label(scrcpy_frame, text="scrcpy: 检测中...")
        self.scrcpy_status_label.pack(anchor=tk.W)

        ttk.Button(scrcpy_frame, text="启动 scrcpy", command=self.start_scrcpy).pack(fill=tk.X, pady=2)
        ttk.Button(scrcpy_frame, text="停止 scrcpy", command=self.stop_scrcpy).pack(fill=tk.X)

        # ADB状态显示
        status_frame = ttk.LabelFrame(parent, text="🔧 状态信息", padding=10)
        status_frame.pack(fill=tk.X, padx=5, pady=5)

        self.adb_status_label = ttk.Label(status_frame, text="ADB: 检查中...")
        self.adb_status_label.pack(anchor=tk.W)

        self.device_status_label = ttk.Label(status_frame, text="设备: 未连接")
        self.device_status_label.pack(anchor=tk.W)

        self.root_status_label = ttk.Label(status_frame, text="Root: 未知")
        self.root_status_label.pack(anchor=tk.W)

    def setup_right_panel(self, parent):
        """设置右侧功能面板"""
        # 创建Notebook（标签页）
        self.notebook = ttk.Notebook(parent)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # 文件管理标签页
        self.file_tab = ttk.Frame(self.notebook)
        self.setup_file_tab(self.file_tab)
        self.notebook.add(self.file_tab, text="📁 文件管理")

        # 应用管理标签页
        self.app_tab = ttk.Frame(self.notebook)
        self.setup_app_tab(self.app_tab)
        self.notebook.add(self.app_tab, text="📦 应用管理")

        # 日志查看标签页
        self.log_tab = ttk.Frame(self.notebook)
        self.setup_log_tab(self.log_tab)
        self.notebook.add(self.log_tab, text="📝 日志查看")

        # Shell命令标签页
        self.shell_tab = ttk.Frame(self.notebook)
        self.setup_shell_tab(self.shell_tab)
        self.notebook.add(self.shell_tab, text="💻 Shell命令")

        # 提权工具标签页
        self.privilege_tab = ttk.Frame(self.notebook)
        self.setup_privilege_tab(self.privilege_tab)
        self.notebook.add(self.privilege_tab, text="🚀 提权工具")

    def setup_file_tab(self, parent):
        """设置文件管理标签页"""
        # 顶部工具栏
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill=tk.X, padx=5, pady=5)

        ttk.Button(toolbar, text="刷新目录", command=self.refresh_file_list).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="上一级", command=self.go_parent_dir).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="新建文件夹", command=self.create_folder).pack(side=tk.LEFT, padx=2)

        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=5, fill=tk.Y)

        ttk.Button(toolbar, text="拉取文件", command=self.pull_file).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="推送文件", command=self.push_file).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="删除", command=self.delete_file).pack(side=tk.LEFT, padx=2)

        # 当前路径显示
        path_frame = ttk.Frame(parent)
        path_frame.pack(fill=tk.X, padx=5, pady=(0, 5))

        ttk.Label(path_frame, text="当前路径:").pack(side=tk.LEFT)
        self.current_path_var = tk.StringVar(value="/sdcard/")
        path_entry = ttk.Entry(path_frame, textvariable=self.current_path_var)
        path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        ttk.Button(path_frame, text="跳转", command=self.navigate_to_path).pack(side=tk.LEFT)

        # 快捷目录
        quick_frame = ttk.Frame(parent)
        quick_frame.pack(fill=tk.X, padx=5, pady=(0, 5))

        quick_dirs = [("SD卡", "/sdcard/"), ("根目录", "/"), ("数据", "/data/"), ("系统", "/system/")]
        for name, path in quick_dirs:
            ttk.Button(quick_frame, text=name, command=lambda p=path: self.navigate_to_path(p)).pack(side=tk.LEFT, padx=2)

        # 文件列表
        list_frame = ttk.Frame(parent)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=(0, 5))

        columns = ("名称", "大小", "权限", "修改时间")
        self.file_tree = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="browse")

        for col in columns:
            self.file_tree.heading(col, text=col)
            self.file_tree.column(col, width=120)

        # 滚动条
        vsb = ttk.Scrollbar(list_frame, orient="vertical", command=self.file_tree.yview)
        hsb = ttk.Scrollbar(list_frame, orient="horizontal", command=self.file_tree.xview)
        self.file_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.file_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        list_frame.grid_columnconfigure(0, weight=1)
        list_frame.grid_rowconfigure(0, weight=1)

        # 绑定双击事件
        self.file_tree.bind("<Double-1>", self.on_file_double_click)

        # 底部状态
        self.file_status_label = ttk.Label(parent, text="请先连接设备")
        self.file_status_label.pack(anchor=tk.W, padx=5, pady=5)

    def setup_app_tab(self, parent):
        """设置应用管理标签页"""
        # 顶部工具栏
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill=tk.X, padx=5, pady=5)

        ttk.Button(toolbar, text="刷新列表", command=self.refresh_app_list).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="安装 APK", command=self.install_apk).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="卸载选中", command=self.uninstall_app).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="清除数据", command=self.clear_app_data).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="强制停止", command=self.force_stop_app).pack(side=tk.LEFT, padx=2)

        # 搜索框
        search_frame = ttk.Frame(parent)
        search_frame.pack(fill=tk.X, padx=5, pady=(0, 5))

        ttk.Label(search_frame, text="搜索:").pack(side=tk.LEFT)
        self.app_search_var = tk.StringVar()
        self.app_search_var.trace('w', lambda name, index, mode: self.filter_app_list())
        ttk.Entry(search_frame, textvariable=self.app_search_var).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        # 应用列表
        list_frame = ttk.Frame(parent)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=(0, 5))

        columns = ("包名", "版本", "类型")
        self.app_tree = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="browse")

        for col in columns:
            self.app_tree.heading(col, text=col)
            self.app_tree.column(col, width=200)

        # 滚动条
        vsb = ttk.Scrollbar(list_frame, orient="vertical", command=self.app_tree.yview)
        hsb = ttk.Scrollbar(list_frame, orient="horizontal", command=self.app_tree.xview)
        self.app_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.app_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        list_frame.grid_columnconfigure(0, weight=1)
        list_frame.grid_rowconfigure(0, weight=1)

        # 底部状态
        self.app_status_label = ttk.Label(parent, text="未加载应用列表")
        self.app_status_label.pack(anchor=tk.W, padx=5, pady=5)

    def setup_log_tab(self, parent):
        """设置日志查看标签页"""
        # 控制栏
        control_frame = ttk.Frame(parent)
        control_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Button(control_frame, text="刷新日志", command=self.refresh_logcat).pack(side=tk.LEFT, padx=2)
        ttk.Button(control_frame, text="清空", command=self.clear_logcat).pack(side=tk.LEFT, padx=2)
        ttk.Button(control_frame, text="保存日志", command=self.save_logcat).pack(side=tk.LEFT, padx=2)

        ttk.Label(control_frame, text="过滤器:").pack(side=tk.LEFT, padx=(10, 5))
        self.log_filter_entry = ttk.Entry(control_frame, width=20)
        self.log_filter_entry.pack(side=tk.LEFT, padx=2)
        self.log_filter_entry.insert(0, "*:V")

        # 日志级别
        ttk.Label(control_frame, text="级别:").pack(side=tk.LEFT, padx=(10, 5))
        self.log_level_var = tk.StringVar(value="*:V")
        log_levels = [("详细", "*:V"), ("调试", "*:D"), ("信息", "*:I"), ("警告", "*:W"), ("错误", "*:E")]
        for name, level in log_levels:
            ttk.Radiobutton(control_frame, text=name, variable=self.log_level_var,
                          value=level, command=self.on_log_level_change).pack(side=tk.LEFT, padx=2)

        # 日志输出
        output_frame = ttk.Frame(parent)
        output_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=(0, 5))

        self.log_text = scrolledtext.ScrolledText(output_frame, height=20, font=("Courier", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # 设置文本标签
        self.log_text.tag_config("info", foreground="blue")
        self.log_text.tag_config("warning", foreground="orange")
        self.log_text.tag_config("error", foreground="red")
        self.log_text.tag_config("debug", foreground="gray")

        # 底部状态
        self.log_status_label = ttk.Label(parent, text="就绪")
        self.log_status_label.pack(anchor=tk.W, padx=5, pady=5)

    def setup_shell_tab(self, parent):
        """设置Shell命令标签页"""
        # 命令输入区域
        input_frame = ttk.LabelFrame(parent, text="执行命令", padding=10)
        input_frame.pack(fill=tk.X, padx=5, pady=5)

        self.command_entry = ttk.Entry(input_frame)
        self.command_entry.pack(fill=tk.X, pady=(0, 5))
        self.command_entry.bind("<Return>", self.execute_command)

        btn_frame = ttk.Frame(input_frame)
        btn_frame.pack(fill=tk.X)

        ttk.Button(btn_frame, text="执行", command=self.execute_command).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="清空", command=self.clear_output).pack(side=tk.LEFT, padx=2)

        # 常用命令
        common_frame = ttk.Frame(input_frame)
        common_frame.pack(fill=tk.X, pady=(5, 0))

        common_commands = ["ls -la", "df -h", "ps", "getprop", "dumpsys"]
        for cmd in common_commands:
            ttk.Button(common_frame, text=cmd, command=lambda c=cmd: self.command_entry.insert(0, c)).pack(side=tk.LEFT, padx=2)

        # 命令输出区域
        output_frame = ttk.LabelFrame(parent, text="输出结果", padding=10)
        output_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.output_text = scrolledtext.ScrolledText(output_frame, height=15, font=("Courier", 10))
        self.output_text.pack(fill=tk.BOTH, expand=True)

        # 设置文本标签
        self.output_text.tag_config("success", foreground="green")
        self.output_text.tag_config("error", foreground="red")
        self.output_text.tag_config("command", foreground="blue")

    def setup_privilege_tab(self, parent):
        """设置提权工具标签页"""
        # 提权方法选择
        method_frame = ttk.LabelFrame(parent, text="提权方法", padding=10)
        method_frame.pack(fill=tk.X, padx=10, pady=10)

        self.privilege_method = tk.StringVar(value="auto")

        ttk.Radiobutton(method_frame, text="自动尝试所有方法", variable=self.privilege_method,
                       value="auto").pack(anchor=tk.W)
        ttk.Radiobutton(method_frame, text="adb root", variable=self.privilege_method,
                       value="adb_root").pack(anchor=tk.W)
        ttk.Radiobutton(method_frame, text="su -c 命令", variable=self.privilege_method,
                       value="su_cmd").pack(anchor=tk.W)
        ttk.Radiobutton(method_frame, text="已知漏洞利用", variable=self.privilege_method,
                       value="exploit").pack(anchor=tk.W)
        ttk.Radiobutton(method_frame, text="临时挂载", variable=self.privilege_method,
                       value="mount").pack(anchor=tk.W)

        # 提权目标
        target_frame = ttk.LabelFrame(parent, text="提权目标", padding=10)
        target_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        self.privilege_target = tk.StringVar(value="general")

        ttk.Radiobutton(target_frame, text="通用提权", variable=self.privilege_target,
                       value="general").pack(anchor=tk.W)
        ttk.Radiobutton(target_frame, text="文件访问", variable=self.privilege_target,
                       value="file_access").pack(anchor=tk.W)
        ttk.Radiobutton(target_frame, text="系统分区", variable=self.privilege_target,
                       value="system_partition").pack(anchor=tk.W)

        # 执行按钮
        btn_frame = ttk.Frame(parent)
        btn_frame.pack(pady=10)

        ttk.Button(btn_frame, text="开始提权", command=self.start_privilege_escalation,
                  style="Accent.TButton").pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="检查权限", command=self.check_permission).pack(side=tk.LEFT, padx=5)

        # 结果显示
        result_frame = ttk.LabelFrame(parent, text="提权结果", padding=10)
        result_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        self.privilege_result_text = scrolledtext.ScrolledText(result_frame, height=10, font=("Courier", 10))
        self.privilege_result_text.pack(fill=tk.BOTH, expand=True)

    def setup_status_bar(self):
        """设置状态栏"""
        self.status_bar = ttk.Frame(self.root, relief=tk.SUNKEN)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.status_label = ttk.Label(self.status_bar, text="就绪")
        self.status_label.pack(side=tk.LEFT, padx=5)

    def check_adb_status(self):
        """检查ADB状态"""
        def _check():
            # 初始化管理器
            try:
                self.adb_manager = ADBManager()
                self.file_manager = FileManager(self.adb_manager)
                self.privilege_escalator = PrivilegeEscalator(self.adb_manager)
                self.scrcpy_manager = ScrcpyManager(self.adb_manager.adb_path)

                status = check_adb_availability()
                if status["available"]:
                    self.adb_status_label.config(text=f"✅ ADB: {status['version'].split()[0] if status['version'] else '可用'}")
                else:
                    self.adb_status_label.config(text=f"❌ {status['message']}")

                # 检查 scrcpy
                scrcpy_status = check_scrcpy_availability()
                if scrcpy_status["available"]:
                    self.scrcpy_status_label.config(text="✅ scrcpy: 可用")
                else:
                    self.scrcpy_status_label.config(text="❌ scrcpy: 未安装")

                self.scan_devices()
            except Exception as e:
                self.adb_status_label.config(text=f"❌ ADB 错误: {str(e)}")

        threading.Thread(target=_check, daemon=True).start()

    def scan_devices(self):
        """扫描设备"""
        def _scan():
            try:
                status = check_device_connection()
                self.devices = status["devices"]

                # 更新设备列表
                self.device_listbox.delete(0, tk.END)
                for device in self.devices:
                    model = f" {device.get('model', '')}" if device.get('model') else ""
                    info = f"{device['id']} ({device['type']}){model}"
                    self.device_listbox.insert(tk.END, info)

                self.device_status_label.config(text=f"设备: {status['message']}")
                self.update_status(f"找到 {len(self.devices)} 个设备")
            except Exception as e:
                self.update_status(f"扫描失败: {str(e)}")

        threading.Thread(target=_scan, daemon=True).start()

    def on_device_select(self, event):
        """设备选择事件"""
        selection = self.device_listbox.curselection()
        if selection:
            index = selection[0]
            if index < len(self.devices):
                self.current_device = self.devices[index]
                self.update_status(f"选择设备: {self.current_device['id']}")

    def connect_device(self):
        """连接选中设备"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先选择设备")
            return

        device_id = self.current_device['id']
        self.adb_manager.current_device = device_id
        self.file_manager.adb.current_device = device_id

        self.update_status(f"已连接设备: {device_id}")
        self.device_status_label.config(text=f"设备: 已连接 {device_id}")

        # 检查 root 权限
        self.check_permission()

        # 刷新文件列表
        self.refresh_file_list()

    def disconnect_device(self):
        """断开设备连接"""
        self.current_device = None
        self.adb_manager.current_device = None
        self.file_manager.adb.current_device = None
        self.device_status_label.config(text="设备: 未连接")
        self.root_status_label.config(text="Root: 未知")
        self.update_status("已断开设备")

    def connect_wireless(self):
        """无线连接"""
        ip = self.ip_entry.get().strip()
        port = self.port_entry.get().strip()

        if not ip or not port:
            messagebox.showwarning("警告", "请输入IP地址和端口")
            return

        self.update_status(f"正在无线连接 {ip}:{port}...")

        def _connect():
            try:
                result = self.adb_manager.connect_wireless(ip, int(port))
                if result["success"]:
                    self.root.after(0, lambda: messagebox.showinfo("成功", result["message"]))
                    self.scan_devices()
                else:
                    self.root.after(0, lambda: messagebox.showwarning("失败", result["message"]))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showwarning("错误", str(e)))

        threading.Thread(target=_connect, daemon=True).start()

    def restart_adb(self):
        """重启ADB服务"""
        self.update_status("正在重启ADB服务...")

        def _restart():
            result = self.adb_manager.execute_command("kill-server")
            time.sleep(1)
            result = self.adb_manager.execute_command("start-server")
            self.scan_devices()

        threading.Thread(target=_restart, daemon=True).start()

    def reboot_device(self):
        """重启设备"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        if messagebox.askyesno("确认", "确定要重启设备吗?"):
            self.update_status("正在重启设备...")
            threading.Thread(target=lambda: self.adb_manager.reboot_device(), daemon=True).start()

    # ==================== scrcpy 相关 ====================

    def start_scrcpy(self):
        """启动 scrcpy"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        if not self.scrcpy_manager:
            messagebox.showwarning("警告", "scrcpy 管理器未初始化")
            return

        device_serial = self.current_device['id']

        def _start():
            try:
                options = type('Options', (), {
                    'serial': device_serial,
                    'window_title': f'ADB Assistant - {device_serial}',
                    'fullscreen': False,
                    'always_on_top': False,
                    'turn_screen_off': False,
                    'show_touches': False,
                    'stay_awake': False,
                    'max_size': 720,
                    'max_fps': 30,
                    'video_bit_rate': 8000000,
                    'record': None
                })()

                result = self.scrcpy_manager.start(options, device_serial)
                if result["success"]:
                    self.root.after(0, lambda: self.update_status(result["message"]))
                else:
                    error_msg = result.get("error", "启动失败")
                    # 检查是否是未安装
                    if "未安装" in error_msg or "not found" in error_msg.lower():
                        self.root.after(0, lambda: self.show_scrcpy_install_help())
                    else:
                        self.root.after(0, lambda: messagebox.showwarning("失败", error_msg))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showwarning("错误", str(e)))

        threading.Thread(target=_start, daemon=True).start()

    def stop_scrcpy(self):
        """停止 scrcpy"""
        if self.scrcpy_manager:
            result = self.scrcpy_manager.stop()
            if result["success"]:
                self.update_status("scrcpy 已停止")
            else:
                messagebox.showwarning("失败", result.get("error", "停止失败"))

    def show_scrcpy_install_help(self):
        """显示 scrcpy 安装帮助"""
        install_info = self.scrcpy_manager.install_scrcpy()
        instructions = "\n".join(install_info.get("instructions", [])) if install_info.get("instructions") else ""

        messagebox.showinfo(
            "scrcpy 安装指导",
            f"当前系统: {install_info.get('system', '未知')}\n\n"
            f"{instructions or '请访问 https://github.com/Genymobile/scrcpy'}"
        )

    # ==================== 文件管理相关 ====================

    def refresh_file_list(self):
        """刷新文件列表"""
        if not self.current_device or not self.file_manager:
            self.file_status_label.config(text="请先连接设备")
            return

        self.file_status_label.config(text="正在加载...")
        self.current_path_var.set(self.current_path)

        def _refresh():
            try:
                files = self.file_manager.list_files(self.current_path)
                self.root.after(0, lambda: self._update_file_tree(files))
            except Exception as e:
                self.root.after(0, lambda: self.file_status_label.config(text=f"错误: {str(e)}"))

        threading.Thread(target=_refresh, daemon=True).start()

    def _update_file_tree(self, files):
        """更新文件树"""
        self.file_tree.delete(*self.file_tree.get_children())

        for file_info in files:
            values = (
                file_info.get("name", ""),
                file_info.get("size", ""),
                file_info.get("permissions", ""),
                file_info.get("mod_time", "")
            )
            item = self.file_tree.insert("", "end", values=values)
            self.file_tree.set(item, "名称", file_info.get("name", ""))
            self.file_tree.item(item, tags=(file_info.get("type", "file"),))

            # 存储完整路径
            self.file_tree.set(item, "名称", file_info.get("name", ""))

        self.file_status_label.config(text=f"共 {len(files)} 个文件/目录")

    def go_parent_dir(self):
        """返回上级目录"""
        if self.current_path != "/":
            if self.current_path.endswith("/"):
                self.current_path = self.current_path[:-1]
            parent = "/".join(self.current_path.split("/")[:-1])
            if not parent:
                parent = "/"
            self.current_path = parent
            self.refresh_file_list()

    def create_folder(self):
        """创建文件夹"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("新建文件夹")
        dialog.geometry("300x100")
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="文件夹名称:").pack(pady=5)
        name_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=name_var).pack(fill=tk.X, padx=20)

        def _create():
            name = name_var.get().strip()
            if name:
                remote_path = f"{self.current_path.rstrip('/')}/{name}"
                result = self.file_manager.create_directory(remote_path)
                if result["success"]:
                    self.root.after(0, lambda: messagebox.showinfo("成功", "文件夹创建成功"))
                    self.refresh_file_list()
                else:
                    self.root.after(0, lambda: messagebox.showwarning("失败", result.get("message", "创建失败")))
                dialog.destroy()

        ttk.Button(dialog, text="创建", command=_create).pack(pady=10)

    def pull_file(self):
        """拉取文件"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        selection = self.file_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择要拉取的文件")
            return

        item = selection[0]
        values = self.file_tree.item(item, "values")
        file_name = values[0]

        if not file_name:
            return

        # 判断是否是目录
        file_type = self.file_tree.item(item, "tags")[0]
        if file_type == "directory":
            messagebox.showwarning("警告", "请选择文件，而不是目录")
            return

        local_path = filedialog.asksaveasfilename(
            title="保存文件到",
            defaultextension=".*",
            filetypes=[("所有文件", "*.*")],
            initialfile=file_name
        )

        if local_path:
            remote_path = f"{self.current_path.rstrip('/')}/{file_name}"
            self.update_status(f"正在拉取: {remote_path}")

            def _pull():
                result = self.file_manager.pull_file(remote_path, local_path)
                if result["success"]:
                    self.root.after(0, lambda: messagebox.showinfo("成功", f"文件已保存到:\n{local_path}"))
                else:
                    self.root.after(0, lambda: messagebox.showwarning("失败", result.get("message", "拉取失败")))
                self.root.after(0, lambda: self.update_status("就绪"))

            threading.Thread(target=_pull, daemon=True).start()

    def push_file(self):
        """推送文件"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        local_path = filedialog.askopenfilename(title="选择要推送的文件")

        if local_path:
            file_name = Path(local_path).name
            remote_path = f"{self.current_path.rstrip('/')}/{file_name}"

            self.update_status(f"正在推送: {local_path}")

            def _push():
                result = self.file_manager.push_file(local_path, remote_path)
                if result["success"]:
                    self.root.after(0, lambda: messagebox.showinfo("成功", "文件推送成功"))
                    self.refresh_file_list()
                else:
                    self.root.after(0, lambda: messagebox.showwarning("失败", result.get("message", "推送失败")))
                self.root.after(0, lambda: self.update_status("就绪"))

            threading.Thread(target=_push, daemon=True).start()

    def delete_file(self):
        """删除文件"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        selection = self.file_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择要删除的文件")
            return

        item = selection[0]
        values = self.file_tree.item(item, "values")
        file_name = values[0]

        if messagebox.askyesno("确认删除", f"确定要删除 '{file_name}' 吗?"):
            remote_path = f"{self.current_path.rstrip('/')}/{file_name}"

            def _delete():
                result = self.file_manager.delete_file(remote_path)
                if result["success"]:
                    self.root.after(0, lambda: messagebox.showinfo("成功", "删除成功"))
                    self.refresh_file_list()
                else:
                    self.root.after(0, lambda: messagebox.showwarning("失败", result.get("message", "删除失败")))

            threading.Thread(target=_delete, daemon=True).start()

    def navigate_to_path(self):
        """跳转到指定路径"""
        path = self.current_path_var.get().strip()
        if path:
            self.current_path = path
            self.refresh_file_list()

    def on_file_double_click(self, event):
        """文件双击事件"""
        selection = self.file_tree.selection()
        if not selection:
            return

        item = selection[0]
        values = self.file_tree.item(item, "values")
        file_name = values[0]

        if not file_name:
            return

        # 判断是否是目录
        file_type = self.file_tree.item(item, "tags")[0]
        if file_type == "directory":
            self.current_path = f"{self.current_path.rstrip('/')}/{file_name}"
            self.refresh_file_list()

    # ==================== 应用管理相关 ====================

    def refresh_app_list(self):
        """刷新应用列表"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        self.app_status_label.config(text="正在加载应用列表...")
        self.app_tree.delete(*self.app_tree.get_children())

        def _refresh():
            try:
                packages = self.adb_manager.get_installed_packages()
                self.root.after(0, lambda: self._update_app_tree(packages))
            except Exception as e:
                self.root.after(0, lambda: self.app_status_label.config(text=f"错误: {str(e)}"))

        threading.Thread(target=_refresh, daemon=True).start()

    def _update_app_tree(self, packages):
        """更新应用树"""
        for pkg in packages:
            self.app_tree.insert("", "end", values=(
                pkg.get("name", ""),
                pkg.get("version", "-"),
                pkg.get("type", "user")
            ))

        self.app_status_label.config(text=f"共 {len(packages)} 个应用")

    def filter_app_list(self):
        """过滤应用列表"""
        search_text = self.app_search_var.get().lower()
        for item in self.app_tree.get_children():
            values = self.app_tree.item(item, "values")
            if search_text in values[0].lower():
                self.app_tree.reattach(item, "", "end")
            else:
                self.app_tree.detach(item)

    def install_apk(self):
        """安装 APK"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        apk_path = filedialog.askopenfilename(
            title="选择 APK 文件",
            filetypes=[("APK 文件", "*.apk"), ("所有文件", "*.*")]
        )

        if apk_path:
            self.update_status(f"正在安装: {apk_path}")

            def _install():
                result = self.adb_manager.install_apk(apk_path)
                if result["success"]:
                    self.root.after(0, lambda: messagebox.showinfo("成功", "APK 安装成功"))
                else:
                    self.root.after(0, lambda: messagebox.showwarning("失败", result.get("message", "安装失败")))
                self.root.after(0, lambda: self.update_status("就绪"))

            threading.Thread(target=_install, daemon=True).start()

    def uninstall_app(self):
        """卸载应用"""
        selection = self.app_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择要卸载的应用")
            return

        item = selection[0]
        package = self.app_tree.item(item, "values")[0]

        if messagebox.askyesno("确认卸载", f"确定要卸载 '{package}' 吗?"):
            def _uninstall():
                result = self.adb_manager.uninstall_apk(package)
                if result["success"]:
                    self.root.after(0, lambda: messagebox.showinfo("成功", "应用已卸载"))
                    self.refresh_app_list()
                else:
                    self.root.after(0, lambda: messagebox.showwarning("失败", result.get("message", "卸载失败")))

            threading.Thread(target=_uninstall, daemon=True).start()

    def clear_app_data(self):
        """清除应用数据"""
        selection = self.app_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择应用")
            return

        item = selection[0]
        package = self.app_tree.item(item, "values")[0]

        if messagebox.askyesno("确认", f"确定要清除 '{package}' 的数据吗?\n此操作不可恢复!"):
            def _clear():
                result = self.adb_manager.clear_app_data(package)
                if result["success"]:
                    self.root.after(0, lambda: messagebox.showinfo("成功", "数据已清除"))
                else:
                    self.root.after(0, lambda: messagebox.showwarning("失败", result.get("message", "清除失败")))

            threading.Thread(target=_clear, daemon=True).start()

    def force_stop_app(self):
        """强制停止应用"""
        selection = self.app_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择应用")
            return

        item = selection[0]
        package = self.app_tree.item(item, "values")[0]

        def _stop():
            result = self.adb_manager.force_stop_app(package)
            if result["success"]:
                self.root.after(0, lambda: messagebox.showinfo("成功", "应用已停止"))
            else:
                self.root.after(0, lambda: messagebox.showwarning("失败", result.get("message", "停止失败")))

        threading.Thread(target=_stop, daemon=True).start()

    def open_app_manager(self):
        """打开应用管理器"""
        self.notebook.select(self.app_tab)
        if self.current_device:
            self.refresh_app_list()
        self.update_status("打开应用管理器")

    # ==================== 日志相关 ====================

    def refresh_logcat(self):
        """刷新日志"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        self.log_status_label.config(text="正在读取日志...")
        filter_spec = self.log_filter_entry.get().strip() or None

        def _refresh():
            try:
                result = self.adb_manager.start_logcat(self.current_device['id'], filter_spec)
                if result.get("success"):
                    output = result.get("output", "")
                    self.root.after(0, lambda: self._update_log_text(output))
                else:
                    self.root.after(0, lambda: self.log_status_label.config(text="读取失败"))
            except Exception as e:
                self.root.after(0, lambda: self.log_status_label.config(text=f"错误: {str(e)}"))

        threading.Thread(target=_refresh, daemon=True).start()

    def _update_log_text(self, output):
        """更新日志文本"""
        self.log_text.delete(1.0, tk.END)

        for line in output.split('\n'):
            if not line.strip():
                continue

            # 根据日志级别设置颜色
            if ' E ' in line or ' Exception ' in line:
                tag = "error"
            elif ' W ' in line:
                tag = "warning"
            elif ' I ' in line:
                tag = "info"
            elif ' D ' in line:
                tag = "debug"
            else:
                tag = None

            self.log_text.insert(tk.END, line + "\n", tag if tag else "")

        self.log_text.see(tk.END)
        self.log_status_label.config(text=f"日志已加载 ({len(output)} 字符)")

    def on_log_level_change(self):
        """日志级别改变"""
        self.log_filter_entry.delete(0, tk.END)
        self.log_filter_entry.insert(0, self.log_level_var.get())

    def clear_logcat(self):
        """清空日志"""
        self.log_text.delete(1.0, tk.END)
        self.log_status_label.config(text="已清空")

    def save_logcat(self):
        """保存日志"""
        content = self.log_text.get(1.0, tk.END)
        if not content.strip():
            messagebox.showwarning("警告", "没有可保存的日志")
            return

        path = filedialog.asksaveasfilename(
            title="保存日志",
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")],
            initialfile=f"logcat_{self.current_device['id'] if self.current_device else 'device'}_{time.strftime('%Y%m%d_%H%M%S')}.txt"
        )

        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                messagebox.showinfo("成功", f"日志已保存到:\n{path}")
            except Exception as e:
                messagebox.showwarning("失败", str(e))

    def view_logcat(self):
        """查看日志"""
        self.notebook.select(self.log_tab)
        if self.current_device:
            self.refresh_logcat()
        self.update_status("打开日志查看器")

    # ==================== Shell 相关 ====================

    def execute_command(self, event=None):
        """执行命令"""
        command = self.command_entry.get().strip()
        if not command:
            return

        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        self.output_text.insert(tk.END, f"> {command}\n", "command")
        self.command_entry.delete(0, tk.END)
        self.update_status(f"执行命令: {command}")

        def _execute():
            try:
                result = self.adb_manager.execute_command(command, shell=True)
                if result.get("success"):
                    output = result.get("output", "")
                    if output:
                        self.root.after(0, lambda: self.output_text.insert(tk.END, output + "\n"))
                    else:
                        self.root.after(0, lambda: self.output_text.insert(tk.END, "(无输出)\n"))
                else:
                    error = result.get("error", "执行失败")
                    self.root.after(0, lambda: self.output_text.insert(tk.END, f"❌ {error}\n", "error"))
                self.root.after(0, lambda: self.output_text.insert(tk.END, "\n"))
                self.root.after(0, lambda: self.output_text.see(tk.END))
            except Exception as e:
                self.root.after(0, lambda: self.output_text.insert(tk.END, f"❌ {str(e)}\n", "error"))

        threading.Thread(target=_execute, daemon=True).start()

    def clear_output(self):
        """清空输出"""
        self.output_text.delete(1.0, tk.END)

    # ==================== 提权相关 ====================

    def start_privilege_escalation(self):
        """开始提权"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        method = self.privilege_method.get()
        target = self.privilege_target.get()

        self.privilege_result_text.delete(1.0, tk.END)
        self.privilege_result_text.insert(tk.END, "🚀 开始提权...\n")
        self.privilege_result_text.insert(tk.END, f"方法: {method}\n")
        self.privilege_result_text.insert(tk.END, f"目标: {target}\n\n")

        self.update_status("正在尝试提权...")

        def _escalate():
            try:
                result = self.escalator.auto_escalate(target)
                self.root.after(0, lambda: self._update_privilege_result(result))
            except Exception as e:
                self.root.after(0, lambda: self.privilege_result_text.insert(tk.END, f"❌ 错误: {str(e)}\n"))

        threading.Thread(target=_escalate, daemon=True).start()

    def _update_privilege_result(self, result):
        """更新提权结果"""
        if result.get("success"):
            if result.get("is_root"):
                self.privilege_result_text.insert(tk.END, "✅ 提权成功!\n")
                self.root_status_label.config(text="Root: ✅ 已获取")
            else:
                self.privilege_result_text.insert(tk.END, "❌ 提权失败\n")
        else:
            self.privilege_result_text.insert(tk.END, f"消息: {result.get('message', '未知错误')}\n")

        self.privilege_result_text.insert(tk.END, "\n📋 尝试记录:\n")
        for attempt in result.get("attempts", []):
            icon = "✅" if attempt.get("success") else "❌"
            self.privilege_result_text.insert(tk.END, f"  {icon} {attempt.get('method')}: {attempt.get('message')}\n")

    def check_permission(self):
        """检查权限"""
        if not self.current_device:
            return

        def _check():
            try:
                result = self.adb_manager.check_root_access()
                self.root.after(0, lambda: self._update_root_status(result))
            except Exception as e:
                pass

        threading.Thread(target=_check, daemon=True).start()

    def _update_root_status(self, result):
        """更新 root 状态"""
        if result.get("is_root"):
            self.root_status_label.config(text=f"Root: ✅ ({result.get('method', '未知')})")
        else:
            self.root_status_label.config(text="Root: ❌ (无权限)")

    # ==================== 屏幕相关 ====================

    def take_screenshot(self):
        """屏幕截图"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        path = filedialog.asksaveasfilename(
            title="保存截图",
            defaultextension=".png",
            filetypes=[("PNG 图像", "*.png"), ("所有文件", "*.*")],
            initialfile=f"screenshot_{self.current_device['id']}.png"
        )

        if path:
            self.update_status("正在截图...")

            def _screenshot():
                result = self.adb_manager.take_screenshot(path)
                if result["success"]:
                    self.root.after(0, lambda: messagebox.showinfo("成功", f"截图已保存:\n{path}"))
                else:
                    self.root.after(0, lambda: messagebox.showwarning("失败", result.get("message", "截图失败")))
                self.root.after(0, lambda: self.update_status("就绪"))

            threading.Thread(target=_screenshot, daemon=True).start()

    def record_screen(self):
        """屏幕录制"""
        if not self.current_device:
            messagebox.showwarning("警告", "请先连接设备")
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("屏幕录制")
        dialog.geometry("300x120")
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="录制时长 (秒):").pack(pady=5)
        duration_var = tk.IntVar(value=10)
        ttk.Spinbox(dialog, from_=1, to=300, textvariable=duration_var).pack()

        def _record():
            path = filedialog.asksaveasfilename(
                title="保存录屏",
                defaultextension=".mp4",
                filetypes=[("MP4 视频", "*.mp4"), ("所有文件", "*.*")],
                initialfile=f"screenrecord_{self.current_device['id']}.mp4"
            )

            if path:
                self.update_status("正在录制...")
                result = self.adb_manager.record_screen(path, duration_var.get())
                if result["success"]:
                    self.root.after(0, lambda: messagebox.showinfo("成功", f"录屏已保存:\n{path}"))
                else:
                    self.root.after(0, lambda: messagebox.showwarning("失败", result.get("message", "录制失败")))
                self.root.after(0, lambda: self.update_status("就绪"))

            dialog.destroy()

        ttk.Button(dialog, text="开始录制", command=_record).pack(pady=10)

    # ==================== 其他 ====================

    def show_help(self):
        """显示帮助"""
        help_text = """ADB Assistant 使用说明:

1. 连接设备:
   - USB连接: 连接USB线后点击"扫描设备"然后"连接"
   - 无线连接: 输入设备的IP地址和端口(默认5555)

2. 文件管理:
   - 双击文件夹进入
   - 点击"上一级"返回上级目录
   - 支持拉取、推送、删除文件

3. 应用管理:
   - 查看已安装应用
   - 安装/卸载 APK
   - 清除应用数据

4. 日志查看:
   - 实时查看 logcat
   - 设置过滤器
   - 保存日志到文件

5. scrcpy 屏幕镜像:
   - 需要安装 scrcpy
   - 支持屏幕录制和控制

6. 提权功能:
   - 多种提权方法
   - 支持 root 设备"""

        messagebox.showinfo("使用说明", help_text)

    def show_about(self):
        """显示关于信息"""
        messagebox.showinfo("关于",
            "ADB Assistant v2.0\n\n"
            "功能强大的 Android 调试工具\n\n"
            "功能:\n"
            "• 设备连接管理\n"
            "• 文件管理\n"
            "• 应用管理\n"
            "• scrcpy 屏幕镜像\n"
            "• 日志查看\n"
            "• 自动提权\n\n"
            "macOS 用户推荐使用 PyQt5 版本: python qt_ui.py"
        )

    def run_diagnose(self):
        """运行诊断"""
        from utils.adb_checker import print_system_report
        print_system_report()

    def update_status(self, message):
        """更新状态栏"""
        self.status_label.config(text=message)
        self.root.update_idletasks()

    def run(self):
        """运行应用程序"""
        self.root.mainloop()


if __name__ == "__main__":
    app = ADBAssistantApp()
    app.run()
