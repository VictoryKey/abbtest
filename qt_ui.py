#!/usr/bin/env python3
"""
ADB Assistant PyQt5 界面 - 优化版
支持 scrcpy、应用管理、日志查看等功能
对 macOS 兼容性更好
"""

import sys
import os
import time
import platform
from pathlib import Path

# 检查 PyQt5 是否可用
try:
    from PyQt5.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
        QTabWidget, QListWidget, QListWidgetItem, QPushButton, QLabel,
        QLineEdit, QTextEdit, QTreeWidget, QTreeWidgetItem, QSplitter,
        QGroupBox, QGridLayout, QMessageBox, QFileDialog, QProgressBar,
        QComboBox, QRadioButton, QButtonGroup, QCheckBox, QMenuBar,
        QMenu, QStatusBar, QToolBar, QAction, QDialog, QDialogButtonBox,
        QFormLayout, QSpinBox, QSlider, QTableWidget, QTableWidgetItem,
        QHeaderView, QAbstractItemView, QProgressDialog, QSizePolicy,
        QScrollArea, QFrame
    )
    from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize, QMimeData
    from PyQt5.QtGui import QFont, QIcon, QPalette, QColor, QTextCharFormat, QTextCursor, QDragEnterEvent
    PYQT5_AVAILABLE = True
except ImportError:
    PYQT5_AVAILABLE = False

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from core.adb_manager import ADBManager
from core.file_manager import FileManager
from core.file_server import LocalFileServer, DeviceFileServer, start_file_server, stop_file_server
from core.privilege_escalation import PrivilegeEscalator
from core.scrcpy_manager import ScrcpyManager, ScrcpyOptions, get_quick_options
from core.shell_manager import ShellManager
from core.theme_manager import ThemeManager, get_theme_manager, THEMES
from core.sensitive_scanner import SensitiveScanner, SCAN_PROFILES


class FileTreeWidget(QTreeWidget):
    """支持拖拽的文件树控件"""
    files_dropped = pyqtSignal(list)  # 当文件被拖入时发出信号

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragEnabled(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            file_paths = []
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    file_paths.append(url.toLocalFile())
            if file_paths:
                self.files_dropped.emit(file_paths)
                event.acceptProposedAction()
                return
        super().dropEvent(event)


class AppListWidget(QListWidget):
    """应用列表控件，支持图标显示"""
    app_selected = pyqtSignal(str)  # 选中应用时发出信号
    files_dropped = pyqtSignal(list)  # 当文件被拖入时发出信号

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setAlternatingRowColors(True)
        self.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.setStyleSheet("""
            QListWidget {
                background-color: white;
                color: #333333;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                font-size: 14px;
                padding: 8px;
            }
            QListWidget::item {
                padding: 12px 14px;
                border-bottom: 1px solid #f0f0f0;
                min-height: 50px;
            }
            QListWidget::item:selected {
                background-color: #4CAF50;
                color: white;
            }
            QListWidget::item:hover {
                background-color: #e8f5e9;
            }
            QListWidget::item:selected:hover {
                background-color: #45a049;
            }
        """)

    def _on_item_double_clicked(self, item):
        package = item.data(Qt.UserRole)
        if package:
            self.app_selected.emit(package)

    def add_app(self, name: str, package: str, version: str, app_type: str, size: str, icon_path: str = None):
        """添加应用到列表"""
        item = QListWidgetItem()
        # 设置显示文本：图标 + 名称 + 包名 + 版本
        display_text = f"{name}\n{package}\n版本: {version} | {app_type} | {size}"
        item.setText(display_text)
        item.setData(Qt.UserRole, package)

        # 设置图标
        if icon_path and os.path.exists(icon_path):
            icon = QIcon(icon_path)
            item.setIcon(icon)
            item.setSizeHint(QSize(0, 70))  # 增大高度以适应多行文本
        else:
            # 默认图标
            item.setIcon(QIcon.fromTheme("android"))
            item.setSizeHint(QSize(0, 70))

        self.addItem(item)
        return item

    def filter_apps(self, text: str):
        """过滤应用"""
        for i in range(self.count()):
            item = self.item(i)
            if item:
                package = item.data(Qt.UserRole) or ""
                name = item.text().split("\n")[0] if item.text() else ""
                match = text.lower() in package.lower() or text.lower() in name.lower()
                item.setHidden(not match)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            file_paths = []
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    file_paths.append(url.toLocalFile())
            if file_paths:
                self.files_dropped.emit(file_paths)
                event.acceptProposedAction()
                return
        super().dropEvent(event)


class WorkerThread(QThread):
    """工作线程，用于执行耗时操作"""

    finished = pyqtSignal(dict)
    progress = pyqtSignal(str)
    data_ready = pyqtSignal(object)

    def __init__(self, func, *args, **kwargs):
        super().__init__()
        self.func = func
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            self.progress.emit("正在执行...")
            result = self.func(*self.args, **self.kwargs)
            self.finished.emit({"success": True, "result": result})
        except Exception as e:
            self.finished.emit({"success": False, "error": str(e), "exception": e})


class LogcatThread(QThread):
    """日志捕获线程"""

    log_output = pyqtSignal(str)
    finished = pyqtSignal()

    def __init__(self, adb_manager, device_id, filter_spec=None):
        super().__init__()
        self.adb = adb_manager
        self.device_id = device_id
        self.filter_spec = filter_spec or "*:V"
        self.running = False

    def run(self):
        self.running = True
        try:
            # 使用 logcat -d 获取现有日志
            result = self.adb.start_logcat(self.device_id, self.filter_spec)
            if result.get("success"):
                output = result.get("output", "")
                if output:
                    self.log_output.emit(output)
        finally:
            self.finished.emit()

    def stop(self):
        self.running = False


class ShellOutputThread(QThread):
    """Shell 输出线程 - 已废弃，使用 callback 方式"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 已废弃，不再使用


class ThemeSettingsDialog(QDialog):
    """主题设置对话框"""
    theme_changed = pyqtSignal(str)

    def __init__(self, parent=None, theme_manager=None):
        super().__init__(parent)
        self.theme_mgr = theme_manager or get_theme_manager()
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("主题设置")
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)

        layout = QVBoxLayout(self)

        # 标题
        title = QLabel("选择主题")
        title.setStyleSheet("font-size: 18px; font-weight: bold; padding: 12px;")
        layout.addWidget(title)

        # 主题列表
        self.theme_list = QListWidget()
        self.theme_list.setFlow(QListWidget.LeftToRight)
        self.theme_list.setResizeMode(QListWidget.Fixed)
        self.theme_list.setSpacing(10)
        self.theme_list.setItemAlignment(Qt.AlignTop)
        self.theme_list.setViewMode(QListWidget.IconMode)
        self.theme_list.setSelectionMode(QListWidget.SingleSelection)

        themes = self.theme_mgr.get_all_themes()
        current_theme = self.theme_mgr.current_theme

        for key, theme in themes.items():
            item = QListWidgetItem()
            item.setData(Qt.UserRole, key)
            item.setText(f"<div style='text-align: center;'><b>{theme['name']}</b><br><small>{theme['description']}</small></div>")
            item.setSizeHint(QSize(140, 80))

            # 创建预览色块
            preview = ThemePreviewWidget(theme)
            self.theme_list.addItem(item)

        layout.addWidget(self.theme_list)

        # 预览区域
        preview_label = QLabel("预览")
        preview_label.setStyleSheet("font-weight: bold; padding: 8px 0;")
        layout.addWidget(preview_label)

        self.preview_widget = QWidget()
        self.preview_widget.setMinimumHeight(120)
        layout.addWidget(self.preview_widget)

        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        apply_btn = QPushButton("应用")
        apply_btn.setObjectName("warning")
        apply_btn.clicked.connect(self.on_apply)
        btn_layout.addWidget(apply_btn)

        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self.on_ok)
        btn_layout.addWidget(ok_btn)

        layout.addLayout(btn_layout)

        # 选择当前主题
        for i in range(self.theme_list.count()):
            item = self.theme_list.item(i)
            if item.data(Qt.UserRole) == current_theme:
                self.theme_list.setCurrentItem(item)
                break

        self.theme_list.currentRowChanged.connect(self.on_theme_selected)

    def on_theme_selected(self, index):
        if index >= 0:
            item = self.theme_list.item(index)
            theme_key = item.data(Qt.UserRole)
            self.update_preview(theme_key)

    def update_preview(self, theme_key):
        theme = self.theme_mgr.get_theme(theme_key)
        colors = theme["colors"]

        # 构建预览样式
        preview_style = f"""
            QWidget {{
                background-color: {colors['window_bg']};
                border: 1px solid {colors['border']};
                border-radius: 8px;
                padding: 12px;
            }}
            QPushButton {{
                background-color: {colors['primary']};
                color: {colors['text_inverse']};
                border: none;
                padding: 8px 16px;
                border-radius: 6px;
            }}
            QLineEdit {{
                background-color: {colors['input_bg']};
                color: {colors['text_primary']};
                border: 1px solid {colors['border']};
                border-radius: 6px;
                padding: 6px;
            }}
        """
        self.preview_widget.setStyleSheet(preview_style)

        # 清空并添加预览元素
        layout = QVBoxLayout(self.preview_widget)
        layout.setContentsMargins(0, 0, 0, 0)

        preview_content = QWidget()
        preview_content.setObjectName("previewContent")
        preview_content.setStyleSheet(preview_style)

        preview_layout = QVBoxLayout(preview_content)

        # 标题
        preview_layout.addWidget(QLabel(f"预览: {theme['name']}"))

        # 按钮行
        btn_row = QHBoxLayout()
        btn_row.addWidget(QPushButton("按钮"))
        btn_row.addWidget(QPushButton("主要"))
        btn_row.addWidget(QPushButton("危险"))
        btn_row.addStretch()
        preview_layout.addLayout(btn_row)

        # 输入框
        preview_layout.addWidget(QLineEdit("输入框示例"))
        preview_layout.addStretch()

        self.preview_widget.setLayout(layout)

    def on_apply(self):
        self.apply_theme()

    def on_ok(self):
        self.apply_theme()
        self.accept()

    def apply_theme(self):
        current = self.theme_list.currentItem()
        if current:
            theme_key = current.data(Qt.UserRole)
            self.theme_changed.emit(theme_key)


class ThemePreviewWidget(QWidget):
    """主题预览小部件"""

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setFixedSize(120, 60)

    def paintEvent(self, event):
        painter = QPainter(self)
        colors = self.theme["colors"]

        # 背景
        painter.setBrush(QColor(colors['window_bg']))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(self.rect(), 8, 8)

        # 主色调条
        painter.setBrush(QColor(colors['primary']))
        painter.drawRoundedRect(0, 0, 20, 60, 4, 4)

        # 文字区域
        painter.setBrush(QColor(colors['text_primary']))
        painter.drawText(30, 15, "Aa")


class ADBQtApp(QMainWindow):
    """ADB Assistant PyQt5 主窗口"""

    def __init__(self):
        super().__init__()

        # 初始化管理器
        self.adb = ADBManager()
        self.file_mgr = FileManager(self.adb)
        self.escalator = PrivilegeEscalator(self.adb)
        self.scrcpy_mgr = ScrcpyManager(self.adb.adb_path)
        self.shell_manager = ShellManager(self.adb.adb_path)

        # 主题管理器
        self.theme_mgr = get_theme_manager()

        self.current_device = None
        self.devices = []
        self.current_path = "/sdcard/"

        # 日志线程
        self.logcat_thread = None

        # 设置窗口 - 支持调节大小
        self.setWindowTitle("ADB Assistant v2.0 - PyQt5")
        self.resize(1280, 800)
        self.setMinimumSize(900, 600)

        # 设置样式
        self.setup_style()

        # 创建UI
        self.setup_ui()

        # 创建菜单栏
        self.create_menu()

        # 初始化
        self.init_app()

        # 定时器
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.auto_refresh_devices)
        self.refresh_timer.start(5000)  # 每5秒刷新设备

        # Shell 输出缓冲，减少闪烁
        self._pending_shell_output = ""
        self._shell_flush_timer = QTimer()
        self._shell_flush_timer.timeout.connect(self._flush_shell_output)

    def setup_style(self):
        """设置应用样式 - 使用主题管理器"""
        # 使用主题管理器生成样式表
        style = self.theme_mgr.generate_stylesheet()
        self.setStyleSheet(style)

    def apply_theme(self, theme_name: str):
        """应用新主题"""
        self.theme_mgr.set_theme(theme_name)
        self.setup_style()

    def show_theme_settings(self):
        """显示主题设置对话框"""
        dialog = ThemeSettingsDialog(self, self.theme_mgr)
        dialog.theme_changed.connect(self.apply_theme)
        dialog.exec_()

    def setup_ui(self):
        """设置用户界面"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # 使用 QSplitter 实现左右面板可调节大小
        self.main_splitter = QSplitter(Qt.Horizontal)
        self.main_splitter.setHandleWidth(6)
        self.main_splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: #d0d0d0;
            }
            QSplitter::handle:hover {
                background-color: #a0a0a0;
            }
        """)

        # 左侧面板
        left_panel = self.create_left_panel()
        left_panel.setMinimumWidth(280)
        left_panel.setMaximumWidth(400)
        self.main_splitter.addWidget(left_panel)

        # 右侧面板
        right_panel = self.create_right_panel()
        self.main_splitter.addWidget(right_panel)

        # 设置初始拉伸比例
        self.main_splitter.setStretchFactor(0, 0)  # 左侧固定
        self.main_splitter.setStretchFactor(1, 1)  # 右侧扩展

        # 将 splitter 放入主布局
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.addWidget(self.main_splitter)

        # 创建状态栏
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("就绪")

    def create_left_panel(self):
        """创建左侧面板"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(5, 5, 5, 5)

        # 设备连接组
        device_group = QGroupBox("📱 设备连接")
        device_layout = QVBoxLayout()

        self.device_list = QListWidget()
        self.device_list.setMaximumHeight(120)
        device_layout.addWidget(self.device_list)

        btn_layout = QHBoxLayout()
        self.btn_scan = QPushButton("扫描")
        self.btn_connect = QPushButton("连接")
        self.btn_disconnect = QPushButton("断开")

        self.btn_scan.clicked.connect(self.scan_devices)
        self.btn_connect.clicked.connect(self.connect_device)
        self.btn_disconnect.clicked.connect(self.disconnect_device)

        btn_layout.addWidget(self.btn_scan)
        btn_layout.addWidget(self.btn_connect)
        btn_layout.addWidget(self.btn_disconnect)
        device_layout.addLayout(btn_layout)

        device_group.setLayout(device_layout)
        layout.addWidget(device_group)

        # 无线连接组
        wifi_group = QGroupBox("📡 无线连接")
        wifi_layout = QVBoxLayout()

        wifi_layout.addWidget(QLabel("IP地址:"))
        self.input_ip = QLineEdit("192.168.1.")
        wifi_layout.addWidget(self.input_ip)

        wifi_layout.addWidget(QLabel("端口:"))
        self.input_port = QLineEdit("5555")
        wifi_layout.addWidget(self.input_port)

        self.btn_wireless = QPushButton("无线连接")
        self.btn_wireless.setObjectName("warning")
        self.btn_wireless.clicked.connect(self.connect_wireless)
        wifi_layout.addWidget(self.btn_wireless)

        wifi_group.setLayout(wifi_layout)
        layout.addWidget(wifi_group)

        # ADB 状态组
        status_group = QGroupBox("🔧 状态信息")
        status_layout = QVBoxLayout()

        self.label_adb = QLabel("ADB: 检查中...")
        self.label_device = QLabel("设备: 未连接")
        self.label_root = QLabel("Root: 未知")
        self.label_scrcpy = QLabel("scrcpy: 检查中...")

        status_layout.addWidget(self.label_adb)
        status_layout.addWidget(self.label_device)
        status_layout.addWidget(self.label_root)
        status_layout.addWidget(self.label_scrcpy)

        status_group.setLayout(status_layout)
        layout.addWidget(status_group)

        # scrcpy 快速启动
        scrcpy_group = QGroupBox("🖥️ scrcpy 屏幕镜像")
        scrcpy_layout = QVBoxLayout()

        self.combo_scrcpy_preset = QComboBox()
        self.combo_scrcpy_preset.addItems(get_quick_options().keys())
        scrcpy_layout.addWidget(QLabel("预设配置:"))
        scrcpy_layout.addWidget(self.combo_scrcpy_preset)

        self.btn_start_scrcpy = QPushButton("启动 scrcpy")
        self.btn_start_scrcpy.setObjectName("warning")
        self.btn_start_scrcpy.clicked.connect(self.start_scrcpy)

        self.btn_stop_scrcpy = QPushButton("停止 scrcpy")
        self.btn_stop_scrcpy.setObjectName("danger")
        self.btn_stop_scrcpy.setEnabled(False)
        self.btn_stop_scrcpy.clicked.connect(self.stop_scrcpy)

        scrcpy_layout.addWidget(self.btn_start_scrcpy)
        scrcpy_layout.addWidget(self.btn_stop_scrcpy)

        scrcpy_group.setLayout(scrcpy_layout)
        layout.addWidget(scrcpy_group)

        # 快速操作组
        quick_group = QGroupBox("⚡ 快速操作")
        quick_layout = QVBoxLayout()

        self.btn_screenshot = QPushButton("屏幕截图")
        self.btn_screenshot.clicked.connect(self.take_screenshot)

        self.btn_reboot = QPushButton("重启设备")
        self.btn_reboot.clicked.connect(self.reboot_device)

        self.btn_install_apk = QPushButton("安装 APK")
        self.btn_install_apk.clicked.connect(self.install_apk)

        quick_layout.addWidget(self.btn_screenshot)
        quick_layout.addWidget(self.btn_reboot)
        quick_layout.addWidget(self.btn_install_apk)

        quick_group.setLayout(quick_layout)
        layout.addWidget(quick_group)

        layout.addStretch()
        return panel

    def create_right_panel(self):
        """创建右侧面板"""
        panel = QTabWidget()

        # 文件管理标签
        file_tab = self.create_file_tab()
        panel.addTab(file_tab, "📁 文件管理")

        # 应用管理标签
        app_tab = self.create_app_tab()
        panel.addTab(app_tab, "📦 应用管理")

        # 日志查看标签
        log_tab = self.create_log_tab()
        panel.addTab(log_tab, "📝 日志查看")

        # scrcpy 设置标签
        scrcpy_tab = self.create_scrcpy_tab()
        panel.addTab(scrcpy_tab, "🖥️ scrcpy 设置")

        # Shell 命令标签
        shell_tab = self.create_shell_tab()
        panel.addTab(shell_tab, "💻 Shell命令")

        # 提权工具标签
        privilege_tab = self.create_privilege_tab()
        panel.addTab(privilege_tab, "🚀 提权工具")

        # 进程管理标签
        process_tab = self.create_process_tab()
        panel.addTab(process_tab, "⚙️ 进程管理")

        # 敏感信息扫描标签
        scanner_tab = self.create_scanner_tab()
        panel.addTab(scanner_tab, "🔍 信息安全")

        return panel

    def create_file_tab(self):
        """创建文件管理标签"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 工具栏
        toolbar = QHBoxLayout()

        self.btn_refresh = QPushButton("刷新")
        self.btn_parent = QPushButton("上一级")
        self.btn_new_dir = QPushButton("新建文件夹")

        self.btn_pull = QPushButton("拉取文件")
        self.btn_push = QPushButton("推送文件")
        self.btn_delete = QPushButton("删除")

        self.btn_refresh.clicked.connect(self.refresh_files)
        self.btn_parent.clicked.connect(self.go_parent)
        self.btn_new_dir.clicked.connect(self.create_directory)
        self.btn_pull.clicked.connect(self.pull_file)
        self.btn_push.clicked.connect(self.push_file)
        self.btn_delete.clicked.connect(self.delete_file)

        toolbar.addWidget(self.btn_refresh)
        toolbar.addWidget(self.btn_parent)
        toolbar.addWidget(self.btn_new_dir)
        toolbar.addStretch()
        toolbar.addWidget(self.btn_pull)
        toolbar.addWidget(self.btn_push)
        toolbar.addWidget(self.btn_delete)

        layout.addLayout(toolbar)

        # 路径栏
        path_layout = QHBoxLayout()
        path_layout.addWidget(QLabel("当前路径:"))

        self.input_path = QLineEdit(self.current_path)

        self.btn_go = QPushButton("跳转")

        self.input_path.returnPressed.connect(self.navigate_path)
        self.btn_go.clicked.connect(self.navigate_path)

        path_layout.addWidget(self.input_path)
        path_layout.addWidget(self.btn_go)
        layout.addLayout(path_layout)

        # 快捷目录
        quick_dirs = QHBoxLayout()
        quick_dirs.addWidget(QLabel("快捷:"))
        for name, path in self.file_mgr.common_dirs.items():
            btn = QPushButton(name)
            btn.clicked.connect(lambda checked, p=path: self.navigate_to_path(p))
            quick_dirs.addWidget(btn)
        quick_dirs.addStretch()

        layout.addLayout(quick_dirs)

        # 文件列表
        self.file_tree = FileTreeWidget()
        self.file_tree.setHeaderLabels(["名称", "大小", "权限", "所有者", "修改时间"])
        self.file_tree.setColumnWidth(0, 280)
        self.file_tree.setColumnWidth(1, 80)
        self.file_tree.setColumnWidth(2, 100)
        self.file_tree.setColumnWidth(3, 80)
        self.file_tree.setColumnWidth(4, 140)
        self.file_tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.file_tree.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.file_tree.setAlternatingRowColors(True)
        self.file_tree.setStyleSheet("""
            QTreeWidget {
                background-color: white;
                color: #333333;
                border: 1px solid #cccccc;
                border-radius: 4px;
                font-size: 13px;
            }
            QTreeWidget::item {
                color: #333333;
                padding: 4px;
            }
            QTreeWidget::item:selected {
                background-color: #4CAF50;
                color: white;
            }
            QTreeWidget::item:hover {
                background-color: #e8f5e9;
            }
            QTreeWidget::item:selected:hover {
                background-color: #45a049;
            }
            QHeaderView::section {
                background-color: #4CAF50;
                color: white;
                padding: 8px;
                border: none;
                font-weight: bold;
            }
        """)

        self.file_tree.itemDoubleClicked.connect(self.on_file_double_click)
        self.file_tree.files_dropped.connect(self.on_files_dropped)
        self.file_tree.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        layout.addWidget(self.file_tree, 1)  # stretch factor 1 让文件列表填充满余下空间

        # 拖拽提示
        hint_label = QLabel("💡 提示：从 Finder 拖拽文件到此处可导入设备；双击文件夹可进入")
        hint_label.setStyleSheet("color: #888888; font-size: 11px; padding: 4px;")
        layout.addWidget(hint_label)

        # 状态标签
        self.label_file_status = QLabel("请先连接设备")
        layout.addWidget(self.label_file_status)

        return tab

    def create_app_tab(self):
        """创建应用管理标签"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 工具栏
        toolbar = QHBoxLayout()

        self.btn_refresh_apps = QPushButton("刷新列表")
        self.btn_refresh_apps.clicked.connect(self.refresh_apps)

        self.btn_install_app = QPushButton("安装 APK")
        self.btn_install_app.clicked.connect(self.install_apk)

        self.btn_uninstall_app = QPushButton("卸载选中")
        self.btn_uninstall_app.setObjectName("danger")
        self.btn_uninstall_app.clicked.connect(self.uninstall_app)

        self.btn_clear_data = QPushButton("清除数据")
        self.btn_clear_data.setObjectName("warning")
        self.btn_clear_data.clicked.connect(self.clear_app_data)

        self.btn_force_stop = QPushButton("强制停止")
        self.btn_force_stop.setObjectName("danger")
        self.btn_force_stop.clicked.connect(self.force_stop_app)

        self.btn_app_info = QPushButton("查看详情")
        self.btn_app_info.clicked.connect(self.show_app_info)

        self.btn_pull_apk = QPushButton("拉取 APK")
        self.btn_pull_apk.setObjectName("warning")
        self.btn_pull_apk.clicked.connect(self.pull_apk)

        toolbar.addWidget(self.btn_refresh_apps)
        toolbar.addWidget(self.btn_install_app)
        toolbar.addWidget(self.btn_uninstall_app)
        toolbar.addWidget(self.btn_clear_data)
        toolbar.addWidget(self.btn_force_stop)
        toolbar.addWidget(self.btn_app_info)
        toolbar.addWidget(self.btn_pull_apk)
        toolbar.addStretch()

        layout.addLayout(toolbar)

        # 搜索栏
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("搜索:"))
        self.input_app_search = QLineEdit()
        self.input_app_search.setPlaceholderText("输入包名搜索...")
        self.input_app_search.textChanged.connect(self.filter_apps)
        search_layout.addWidget(self.input_app_search)
        layout.addLayout(search_layout)

        # 应用列表 - 使用带图标的列表
        self.app_list = AppListWidget()
        self.app_list.app_selected.connect(self.on_app_selected_from_list)
        self.app_list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout.addWidget(self.app_list, 1)  # stretch factor 1 让应用列表填充满余下空间

        # 状态
        self.label_app_status = QLabel("未加载应用列表")
        layout.addWidget(self.label_app_status)

        return tab

    def create_log_tab(self):
        """创建日志查看标签"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 控制栏
        control_layout = QHBoxLayout()

        self.btn_start_log = QPushButton("刷新日志")
        self.btn_start_log.clicked.connect(self.refresh_logcat)

        self.btn_clear_log = QPushButton("清空")
        self.btn_clear_log.clicked.connect(self.clear_logcat)

        self.btn_save_log = QPushButton("保存日志")
        self.btn_save_log.clicked.connect(self.save_logcat)

        control_layout.addWidget(self.btn_start_log)
        control_layout.addWidget(self.btn_clear_log)
        control_layout.addWidget(self.btn_save_log)

        control_layout.addWidget(QLabel("过滤器:"))
        self.input_log_filter = QLineEdit()
        self.input_log_filter.setPlaceholderText("如: ActivityManager:I 或 *:V")
        self.input_log_filter.setMaximumWidth(200)
        self.input_log_filter.returnPressed.connect(self.refresh_logcat)
        control_layout.addWidget(self.input_log_filter)

        control_layout.addStretch()

        # 日志级别
        control_layout.addWidget(QLabel("级别:"))
        self.combo_log_level = QComboBox()
        self.combo_log_level.addItems(["*:V (详细)", "*:D (调试)", "*:I (信息)", "*:W (警告)", "*:E (错误)", "*:F (致命)"])
        self.combo_log_level.setCurrentIndex(2)  # 默认信息级别
        control_layout.addWidget(self.combo_log_level)

        layout.addLayout(control_layout)

        # 日志输出
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Monaco", 9))
        layout.addWidget(self.log_text)

        # 状态
        self.label_log_status = QLabel("就绪")
        layout.addWidget(self.label_log_status)

        return tab

    def create_scrcpy_tab(self):
        """创建 scrcpy 设置标签"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # scrcpy 状态
        status_group = QGroupBox("scrcpy 状态")
        status_layout = QFormLayout()

        self.label_scrcpy_status = QLabel("检查中...")
        self.label_scrcpy_version = QLabel("-")
        self.label_scrcpy_path = QLabel("-")

        status_layout.addRow("状态:", self.label_scrcpy_status)
        status_layout.addRow("版本:", self.label_scrcpy_version)
        status_layout.addRow("路径:", self.label_scrcpy_path)

        status_group.setLayout(status_layout)
        layout.addWidget(status_group)

        # 连接选项
        conn_group = QGroupBox("连接选项")
        conn_layout = QFormLayout()

        self.combo_scrcpy_device = QComboBox()
        self.combo_scrcpy_device.setEditable(True)

        self.check_scrcpy_select_usb = QCheckBox("优先 USB")
        self.check_scrcpy_select_tcpip = QCheckBox("优先 TCP/IP")

        conn_layout.addRow("设备:", self.combo_scrcpy_device)
        conn_layout.addRow("选项:", self.check_scrcpy_select_usb)
        conn_layout.addRow("", self.check_scrcpy_select_tcpip)

        conn_group.setLayout(conn_layout)
        layout.addWidget(conn_group)

        # 显示选项
        display_group = QGroupBox("显示选项")
        display_layout = QGridLayout()

        self.check_scrcpy_fullscreen = QCheckBox("全屏")
        self.check_scrcpy_always_top = QCheckBox("置顶")
        self.check_scrcpy_show_touches = QCheckBox("显示触摸")
        self.check_scrcpy_stay_awake = QCheckBox("保持唤醒")
        self.check_scrcpy_turn_screen_off = QCheckBox("关闭屏幕")

        display_layout.addWidget(self.check_scrcpy_fullscreen, 0, 0)
        display_layout.addWidget(self.check_scrcpy_always_top, 0, 1)
        display_layout.addWidget(self.check_scrcpy_show_touches, 1, 0)
        display_layout.addWidget(self.check_scrcpy_stay_awake, 1, 1)
        display_layout.addWidget(self.check_scrcpy_turn_screen_off, 2, 0)

        display_group.setLayout(display_layout)
        layout.addWidget(display_group)

        # 控制工具栏（参考AYA scrcpy工具栏）
        control_group = QGroupBox("设备控制 (scrcpy运行时可用)")
        control_layout = QHBoxLayout()

        self.btn_scrcpy_power = QPushButton("电源")
        self.btn_scrcpy_power.setToolTip("模拟电源键")
        self.btn_scrcpy_power.clicked.connect(lambda: self.send_device_key("POWER"))

        self.btn_scrcpy_home = QPushButton("HOME")
        self.btn_scrcpy_home.setToolTip("返回主屏幕")
        self.btn_scrcpy_home.clicked.connect(lambda: self.send_device_key("HOME"))

        self.btn_scrcpy_back = QPushButton("返回")
        self.btn_scrcpy_back.setToolTip("模拟返回键")
        self.btn_scrcpy_back.clicked.connect(lambda: self.send_device_key("BACK"))

        self.btn_scrcpy_appswitch = QPushButton("任务")
        self.btn_scrcpy_appswitch.setToolTip("切换应用")
        self.btn_scrcpy_appswitch.clicked.connect(lambda: self.send_device_key("APP_SWITCH"))

        self.btn_scrcpy_vol_up = QPushButton("音量+")
        self.btn_scrcpy_vol_up.setToolTip("音量增加")
        self.btn_scrcpy_vol_up.clicked.connect(lambda: self.send_device_key("VOLUME_UP"))

        self.btn_scrcpy_vol_down = QPushButton("音量-")
        self.btn_scrcpy_vol_down.setToolTip("音量减少")
        self.btn_scrcpy_vol_down.clicked.connect(lambda: self.send_device_key("VOLUME_DOWN"))

        self.btn_scrcpy_mute = QPushButton("静音")
        self.btn_scrcpy_mute.setToolTip("静音")
        self.btn_scrcpy_mute.clicked.connect(lambda: self.send_device_key("MUTE"))

        self.btn_scrcpy_screenshot = QPushButton("截图")
        self.btn_scrcpy_screenshot.setToolTip("截取当前屏幕")
        self.btn_scrcpy_screenshot.clicked.connect(self.take_screenshot)

        control_layout.addWidget(self.btn_scrcpy_power)
        control_layout.addWidget(self.btn_scrcpy_home)
        control_layout.addWidget(self.btn_scrcpy_back)
        control_layout.addWidget(self.btn_scrcpy_appswitch)
        control_layout.addWidget(self.btn_scrcpy_vol_up)
        control_layout.addWidget(self.btn_scrcpy_vol_down)
        control_layout.addWidget(self.btn_scrcpy_mute)
        control_layout.addWidget(self.btn_scrcpy_screenshot)
        control_layout.addStretch()

        # 设置控制按钮样式
        control_btn_style = """
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:pressed {
                background-color: #3d8b40;
            }
        """
        for btn in [self.btn_scrcpy_power, self.btn_scrcpy_home, self.btn_scrcpy_back,
                    self.btn_scrcpy_appswitch, self.btn_scrcpy_vol_up, self.btn_scrcpy_vol_down,
                    self.btn_scrcpy_mute, self.btn_scrcpy_screenshot]:
            btn.setStyleSheet(control_btn_style)

        control_group.setLayout(control_layout)
        layout.addWidget(control_group)

        # 视频选项
        video_group = QGroupBox("视频选项")
        video_layout = QGridLayout()

        video_layout.addWidget(QLabel("最大分辨率:"), 0, 0)
        self.combo_scrcpy_max_size = QComboBox()
        self.combo_scrcpy_max_size.addItems(["不限制", "2160p", "1440p", "1080p", "720p", "480p", "360p"])
        self.combo_scrcpy_max_size.setCurrentIndex(4)  # 默认 720p
        video_layout.addWidget(self.combo_scrcpy_max_size, 0, 1)

        video_layout.addWidget(QLabel("最大帧率:"), 1, 0)
        self.combo_scrcpy_fps = QComboBox()
        self.combo_scrcpy_fps.addItems(["不限制", "60", "45", "30", "24"])
        self.combo_scrcpy_fps.setCurrentIndex(3)  # 默认 30
        video_layout.addWidget(self.combo_scrcpy_fps, 1, 1)

        video_layout.addWidget(QLabel("码率:"), 2, 0)
        self.combo_scrcpy_bitrate = QComboBox()
        self.combo_scrcpy_bitrate.addItems(["8 Mbps", "16 Mbps", "4 Mbps", "2 Mbps", "1 Mbps"])
        self.combo_scrcpy_bitrate.setCurrentIndex(0)
        video_layout.addWidget(self.combo_scrcpy_bitrate, 2, 1)

        video_group.setLayout(video_layout)
        layout.addWidget(video_group)

        # 录制选项
        record_group = QGroupBox("录制选项")
        record_layout = QHBoxLayout()

        self.check_scrcpy_record = QCheckBox("自动录制")
        record_layout.addWidget(self.check_scrcpy_record)

        self.input_scrcpy_record_path = QLineEdit("screenrecord.mp4")
        record_layout.addWidget(self.input_scrcpy_record_path)

        record_group.setLayout(record_layout)
        layout.addWidget(record_group)

        # 提示信息
        notice_group = QGroupBox("说明")
        notice_layout = QVBoxLayout()
        notice_label = QLabel("⚠️ scrcpy 会启动独立的屏幕窗口")
        notice_label.setStyleSheet("color: #ff9800; font-weight: bold;")
        notice_layout.addWidget(notice_label)

        notice_text = QLabel("scrcpy 无法内嵌到此窗口中，会创建独立的SDL窗口。\n请在弹出的窗口中进行屏幕操作。")
        notice_text.setStyleSheet("color: #666666;")
        notice_layout.addWidget(notice_text)
        notice_group.setLayout(notice_layout)
        layout.addWidget(notice_group)

        layout.addStretch()

        # 修复 scrcpy 设置页面中所有 combo 框的字体颜色
        combo_style = """
            QComboBox {
                color: #333333;
                background-color: #ffffff;
                border: 1px solid #cccccc;
                border-radius: 4px;
                padding: 6px 10px;
                min-width: 90px;
            }
            QComboBox:hover {
                border: 1px solid #4CAF50;
            }
            QComboBox::drop-down {
                border: none;
                width: 24px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #666666;
                margin-right: 5px;
            }
            QComboBox QAbstractItemView {
                color: #333333;
                background-color: #ffffff;
                selection-background-color: #4CAF50;
            }
        """
        self.combo_scrcpy_preset.setStyleSheet(combo_style)
        self.combo_scrcpy_device.setStyleSheet(combo_style)
        self.combo_scrcpy_max_size.setStyleSheet(combo_style)
        self.combo_scrcpy_fps.setStyleSheet(combo_style)
        self.combo_scrcpy_bitrate.setStyleSheet(combo_style)

        return tab

    def create_shell_tab(self):
        """创建交互式 Shell 标签（参考 AYA 风格）"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 顶部工具栏（参考 AYA 的 LunaToolbar）
        toolbar_layout = QHBoxLayout()

        self.label_shell_status = QLabel("未连接")
        self.label_shell_status.setStyleSheet("color: #888888; font-weight: bold; padding: 4px 8px;")
        toolbar_layout.addWidget(self.label_shell_status)

        toolbar_layout.addStretch()

        # 新建会话按钮
        self.btn_shell_new = QPushButton("+ 新建")
        self.btn_shell_new.setToolTip("新建 Shell 会话")
        self.btn_shell_new.clicked.connect(self.create_new_shell)
        toolbar_layout.addWidget(self.btn_shell_new)

        # 连接/断开按钮
        self.btn_shell_connect = QPushButton("连接")
        self.btn_shell_connect.setObjectName("warning")
        self.btn_shell_connect.clicked.connect(self.toggle_shell)
        toolbar_layout.addWidget(self.btn_shell_connect)

        layout.addLayout(toolbar_layout)

        # 终端输出区域（黑底绿字，经典终端风格）
        self.shell_output = QTextEdit()
        self.shell_output.setReadOnly(True)
        self.shell_output.setFont(QFont("Monaco, Consolas, Courier New", 13))
        self.shell_output.setLineWrapMode(QTextEdit.NoWrap)  # 不自动换行，让终端自己处理
        self.shell_output.setStyleSheet("""
            QTextEdit {
                background-color: #1a1a1a;
                color: #00ff00;
                border: 1px solid #333333;
                border-radius: 6px;
                padding: 10px;
                font-family: Monaco, Consolas, 'Courier New', monospace;
                selection-background-color: #4CAF50;
            }
            QTextEdit QScrollbar {
                background: #2a2a2a;
            }
            QTextEdit QScrollbar::handle {
                background: #4a4a4a;
                border-radius: 4px;
            }
        """)
        layout.addWidget(self.shell_output)

        # 命令输入区域（终端风格）
        input_container = QWidget()
        input_layout = QHBoxLayout(input_container)
        input_layout.setContentsMargins(0, 0, 0, 0)

        # 提示符
        self.label_prompt = QLabel("adb $ ")
        self.label_prompt.setStyleSheet("""
            QLabel {
                color: #4CAF50;
                font-family: Monaco, Consolas, 'Courier New', monospace;
                font-size: 12px;
                font-weight: bold;
                padding: 8px 12px;
                background-color: #1a1a1a;
                border: none;
                border-top-left-radius: 4px;
                border-bottom-left-radius: 4px;
            }
        """)
        input_layout.addWidget(self.label_prompt)

        # 命令输入框
        self.shell_input = QLineEdit()
        self.shell_input.setFont(QFont("Monaco, Consolas", 12))
        self.shell_input.setStyleSheet("""
            QLineEdit {
                background-color: #1a1a1a;
                color: #ffffff;
                border: none;
                border-top-right-radius: 4px;
                border-bottom-right-radius: 4px;
                padding: 8px 12px;
                font-family: Monaco, Consolas, 'Courier New', monospace;
            }
            QLineEdit:focus {
                outline: none;
            }
        """)
        self.shell_input.setPlaceholderText("输入命令... (↑↓ 历史, Tab 补全, Ctrl+C 中断)")
        self.shell_input.returnPressed.connect(self.on_shell_input)
        self.shell_input.textChanged.connect(self.on_shell_input_changed)

        # 安装事件过滤器以捕获上下键
        self.shell_input.installEventFilter(self)

        # 命令历史
        self.command_history = []
        self.history_index = -1

        input_layout.addWidget(self.shell_input)

        layout.addWidget(input_container)

        # 快捷命令栏（AYA 风格的下拉菜单）
        quick_layout = QHBoxLayout()

        quick_layout.addWidget(QLabel("快捷命令:"))

        # 使用下拉菜单组织快捷命令（像 AYA 的 command palette）
        self.combo_shell_commands = QComboBox()
        self.combo_shell_commands.setMinimumWidth(200)
        self.combo_shell_commands.setStyleSheet("""
            QComboBox {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #4CAF50;
                border-radius: 4px;
                padding: 6px 12px;
            }
            QComboBox:hover {
                border: 1px solid #45a049;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #2d2d2d;
                color: #ffffff;
                selection-background-color: #4CAF50;
            }
        """)

        # 添加命令分组
        self.combo_shell_commands.addItem("=== 系统 ===", "")
        system_cmds = [
            ("重启", "reboot"),
            ("重启到 Recovery", "reboot recovery"),
            ("重启到 Bootloader", "reboot bootloader"),
            ("关机", "reboot -p"),
        ]
        for name, cmd in system_cmds:
            self.combo_shell_commands.addItem(f"  {name}", cmd)

        self.combo_shell_commands.addItem("=== 信息查询 ===", "")
        info_cmds = [
            ("内存信息", "dumpsys meminfo"),
            ("电池信息", "dumpsys battery"),
            ("CPU 信息", "cat /proc/cpuinfo"),
            ("存储信息", "df -h"),
            ("内存状态", "free -h"),
            ("系统属性", "getprop"),
            ("进程列表", "ps -A"),
        ]
        for name, cmd in info_cmds:
            self.combo_shell_commands.addItem(f"  {name}", cmd)

        self.combo_shell_commands.addItem("=== 网络 ===", "")
        net_cmds = [
            ("网络配置", "ifconfig"),
            ("网络连接", "netstat -an"),
            ("WiFi 状态", "dumpsys wifi"),
        ]
        for name, cmd in net_cmds:
            self.combo_shell_commands.addItem(f"  {name}", cmd)

        self.combo_shell_commands.addItem("=== 文件操作 ===", "")
        file_cmds = [
            ("SD 卡文件", "ls -la /sdcard"),
            ("查看 APK", "pm list packages -f"),
            ("安装包", "pm list packages"),
        ]
        for name, cmd in file_cmds:
            self.combo_shell_commands.addItem(f"  {name}", cmd)

        self.combo_shell_commands.addItem("=== 调试 ===", "")
        debug_cmds = [
            ("Activity", "dumpsys activity"),
            ("包信息", "dumpsys package"),
            ("窗口", "dumpsys window"),
            ("输入事件", "getevent -l"),
        ]
        for name, cmd in debug_cmds:
            self.combo_shell_commands.addItem(f"  {name}", cmd)

        self.combo_shell_commands.currentIndexChanged.connect(self.on_quick_command_selected)
        quick_layout.addWidget(self.combo_shell_commands)

        # 执行选中命令按钮
        btn_run = QPushButton("执行")
        btn_run.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        btn_run.clicked.connect(self.execute_quick_command)
        quick_layout.addWidget(btn_run)

        quick_layout.addStretch()

        # 中断按钮
        self.btn_shell_interrupt = QPushButton("中断")
        self.btn_shell_interrupt.setObjectName("danger")
        self.btn_shell_interrupt.setEnabled(False)
        self.btn_shell_interrupt.setToolTip("发送 Ctrl+C 中断当前命令")
        self.btn_shell_interrupt.clicked.connect(self.interrupt_shell)
        quick_layout.addWidget(self.btn_shell_interrupt)

        # 清空按钮
        btn_clear = QPushButton("清空")
        btn_clear.setToolTip("清空终端输出")
        btn_clear.clicked.connect(self.clear_shell_output)
        quick_layout.addWidget(btn_clear)

        layout.addLayout(quick_layout)

        # 底部提示
        hint_label = QLabel("提示: 连接后可执行设备上的任意命令，使用 su 获取 root 权限")
        hint_label.setStyleSheet("color: #666666; font-size: 11px; padding: 4px;")
        layout.addWidget(hint_label)

        return tab

    def on_quick_command_selected(self, index):
        """快捷命令选中"""
        pass  # 暂不处理，让用户点击执行

    def execute_quick_command(self):
        """执行选中的快捷命令"""
        cmd = self.combo_shell_commands.currentData()
        if cmd:
            self.send_shell_command(cmd)

    def create_new_shell(self):
        """创建新的 Shell 会话"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先选择设备")
            return

        # 断开现有连接
        if self.shell_manager.is_running():
            self.toggle_shell()

        # 连接新的
        self.toggle_shell()

    def clear_shell_output(self):
        """清空终端输出"""
        self.shell_output.clear()
        self.shell_output.append("<span style='color: #888888;'>--- 终端已清空 ---</span>")

    def on_shell_input_changed(self, text):
        """输入变化（检测 Tab 补全）"""
        pass

    def toggle_shell(self):
        """切换 Shell 连接状态（参考 AYA）"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先选择设备")
            return

        if self.shell_manager.is_running():
            # 断开连接
            self.shell_manager.stop_all()
            if hasattr(self, '_shell_output_timer'):
                self._shell_output_timer.stop()
            self.btn_shell_connect.setText("连接")
            self.btn_shell_connect.setObjectName("warning")
            self.label_shell_status.setText("未连接")
            self.label_shell_status.setStyleSheet("color: #888888; font-weight: bold;")
            self.btn_shell_interrupt.setEnabled(False)
            self.shell_input.setEnabled(False)
            self.label_prompt.setText("adb $ ")

            self.shell_output.append("\n<span style='color: #ff9800;'>=== Shell 已断开 ===</span>")
        else:
            # 连接新的 Shell 会话
            import uuid
            session_id = str(uuid.uuid4())[:8]

            # Shell 输出缓冲区
            self._shell_buffer = ""
            self._shell_output_timer = QTimer()
            self._shell_output_timer.timeout.connect(self._flush_shell_output)
            self._shell_output_timer.setInterval(50)  # 50ms 刷新一次

            def output_callback(text, is_error):
                # 累积到缓冲区
                self._shell_buffer += text

            self._flush_shell_output_timer = self._shell_output_timer
            self._flush_shell_output_timer.start()

            if self.shell_manager.create_session(session_id, self.current_device, output_callback):
                self.btn_shell_connect.setText("断开")
                self.btn_shell_connect.setObjectName("danger")
                self.label_shell_status.setText(f"已连接: {self.current_device}")
                self.label_shell_status.setStyleSheet("color: #4CAF50; font-weight: bold;")
                self.btn_shell_interrupt.setEnabled(True)
                self.shell_input.setEnabled(True)
                self.shell_input.setFocus()
                self.label_prompt.setText(f"adb {self.current_device[:8]} $ ")

                # 显示欢迎信息（AYA 风格）
                self.shell_output.append("""
<div style='color: #4CAF50;'>
╔══════════════════════════════════════════════════════╗
║            ADB Assistant Shell (参考 AYA)             ║
╠══════════════════════════════════════════════════════╣
║  • 上下键切换历史命令                                 ║
║  • Tab 键命令补全                                    ║
║  • Ctrl+C 中断当前命令                               ║
║  • 输入 su 获取 root 权限                            ║
╚══════════════════════════════════════════════════════╝
</div>""")
            else:
                QMessageBox.warning(self, "错误", "无法启动 Shell 会话")

    def _flush_shell_output(self):
        """刷新 Shell 输出缓冲区"""
        if not hasattr(self, '_shell_buffer') or not self._shell_buffer:
            return

        text = self._shell_buffer
        self._shell_buffer = ""

        if not text:
            return

        # 处理文本：保留控制字符但格式化显示
        # 替换制表符为空格
        text = text.replace('\t', '        ')

        # 处理行尾：统一为 \n
        text = text.replace('\r\n', '\n').replace('\r', '\n')

        # 移动光标到末尾
        cursor = self.shell_output.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.shell_output.setTextCursor(cursor)

        # 插入文本（保持原始格式）
        self.shell_output.insertPlainText(text)

        # 滚动到底部
        cursor = self.shell_output.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.shell_output.setTextCursor(cursor)

    def eventFilter(self, obj, event):
        """事件过滤器 - 处理 Shell 命令历史"""
        if obj == self.shell_input and event.type() == event.KeyPress:
            if event.key() == Qt.Key_Up:
                # 显示上一条命令
                if self.command_history and self.history_index < len(self.command_history) - 1:
                    self.history_index += 1
                    self.shell_input.setText(self.command_history[self.history_index])
                    self.shell_input.setCursorPosition(len(self.shell_input.text()))
                return True
            elif event.key() == Qt.Key_Down:
                # 显示下一条命令
                if self.history_index > 0:
                    self.history_index -= 1
                    self.shell_input.setText(self.command_history[self.history_index])
                elif self.history_index == 0:
                    self.history_index = -1
                    self.shell_input.clear()
                return True
            elif event.key() == Qt.Key_C and event.modifiers() == Qt.ControlModifier:
                # Ctrl+C 中断
                self.interrupt_shell()
                return True
        return super().eventFilter(obj, event)

    def _escape_html(self, text: str) -> str:
        """转义 HTML 特殊字符"""
        return (text.replace('&', '&amp;')
                    .replace('<', '&lt;')
                    .replace('>', '&gt;')
                    .replace('"', '&quot;')
                    .replace("'", '&#39;'))

    def _start_shell_thread(self):
        """启动 Shell 输出线程 - 已废弃"""
        pass

    def _stop_shell_thread(self):
        """停止 Shell 输出线程 - 已废弃"""
        pass

    def _flush_shell_output(self):
        """刷新 shell 输出缓冲"""
        if self._pending_shell_output:
            self.shell_output.append(self._pending_shell_output)
            self._pending_shell_output = ""
            # 滚动到底部
            cursor = self.shell_output.textCursor()
            cursor.movePosition(QTextCursor.End)
            self.shell_output.setTextCursor(cursor)

    def _on_shell_output(self, text, is_error):
        """处理 Shell 输出 - 线程安全"""
        self.shell_output.append(text)
        # 滚动到底部
        cursor = self.shell_output.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.shell_output.setTextCursor(cursor)

    def _on_shell_disconnected(self):
        """Shell 断开连接"""
        self.btn_shell_connect.setText("连接 Shell")
        self.btn_shell_connect.setObjectName("warning")
        self.label_shell_status.setText("Shell 已断开")
        self.label_shell_status.setStyleSheet("color: #888888; font-weight: bold;")
        self.btn_shell_interrupt.setEnabled(False)
        self.shell_input.setEnabled(False)
        self.shell_output.append("\n=== Shell 已断开 ===")

    def on_shell_input(self):
        """处理 Shell 输入（参考 AYA）"""
        command = self.shell_input.text()
        if not command.strip():
            return

        # 添加到命令历史
        if not self.command_history or self.command_history[0] != command:
            self.command_history.insert(0, command)
            if len(self.command_history) > 50:  # 最多保留50条
                self.command_history.pop()
        self.history_index = -1  # 重置历史索引

        # 显示命令（绿色提示符）
        self.shell_output.append(f"<span style='color: #4CAF50; font-weight: bold;'>$ {self._escape_html(command)}</span>")

        # 发送命令
        self.shell_manager.send_command(command)
        self.shell_input.clear()

        # 滚动到底部
        cursor = self.shell_output.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.shell_output.setTextCursor(cursor)

    def send_shell_command(self, command):
        """发送 Shell 命令"""
        if not self.shell_manager.is_running():
            QMessageBox.warning(self, "警告", "请先连接 Shell")
            return

        # 显示命令
        self.shell_output.append(f"<span style='color: #4CAF50; font-weight: bold;'>$ {self._escape_html(command)}</span>")
        self.shell_manager.send_command(command)

        # 滚动到底部
        cursor = self.shell_output.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.shell_output.setTextCursor(cursor)

    def interrupt_shell(self):
        """中断 Shell（发送 Ctrl+C）"""
        self.shell_manager.send_interrupt()
        self.shell_output.append("<span style='color: #ff9800;'>^C (中断)</span>")

        # 滚动到底部
        cursor = self.shell_output.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.shell_output.setTextCursor(cursor)

    def create_privilege_tab(self):
        """创建提权工具标签"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 提权方法
        method_group = QGroupBox("提权方法")
        method_layout = QVBoxLayout()

        self.radio_auto = QRadioButton("自动尝试所有方法")
        self.radio_adb_root = QRadioButton("adb root")
        self.radio_su = QRadioButton("su 命令")
        self.radio_exploit = QRadioButton("已知漏洞利用")
        self.radio_temp = QRadioButton("临时挂载")

        self.radio_auto.setChecked(True)

        method_layout.addWidget(self.radio_auto)
        method_layout.addWidget(self.radio_adb_root)
        method_layout.addWidget(self.radio_su)
        method_layout.addWidget(self.radio_exploit)
        method_layout.addWidget(self.radio_temp)

        method_group.setLayout(method_layout)
        layout.addWidget(method_group)

        # 提权目标
        target_group = QGroupBox("提权目标")
        target_layout = QVBoxLayout()

        self.radio_general = QRadioButton("通用提权")
        self.radio_file = QRadioButton("文件访问")
        self.radio_system = QRadioButton("系统分区")

        self.radio_general.setChecked(True)

        target_layout.addWidget(self.radio_general)
        target_layout.addWidget(self.radio_file)
        target_layout.addWidget(self.radio_system)

        target_group.setLayout(target_layout)
        layout.addWidget(target_group)

        # 执行按钮
        btn_layout = QHBoxLayout()
        self.btn_escalate = QPushButton("开始提权")
        self.btn_escalate.setObjectName("warning")
        self.btn_escalate.clicked.connect(self.escalate_privilege)

        self.btn_check_root = QPushButton("检查 Root")
        self.btn_check_root.clicked.connect(self.check_root_status)

        btn_layout.addWidget(self.btn_escalate)
        btn_layout.addWidget(self.btn_check_root)

        layout.addLayout(btn_layout)

        # 结果显示
        self.privilege_text = QTextEdit()
        self.privilege_text.setReadOnly(True)
        self.privilege_text.setFont(QFont("Monaco", 10))
        self.privilege_text.setMaximumHeight(150)
        layout.addWidget(self.privilege_text)

        # 设备属性
        prop_group = QGroupBox("设备关键属性")
        prop_layout = QFormLayout()

        self.label_debuggable = QLabel("-")
        self.label_secure = QLabel("-")
        self.label_rooted = QLabel("-")

        prop_layout.addRow("ro.debuggable:", self.label_debuggable)
        prop_layout.addRow("ro.secure:", self.label_secure)
        prop_layout.addRow("Root 状态:", self.label_rooted)

        prop_group.setLayout(prop_layout)
        layout.addWidget(prop_group)

        return tab

    def create_process_tab(self):
        """创建进程管理标签"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 工具栏
        toolbar = QHBoxLayout()

        self.btn_refresh_processes = QPushButton("刷新进程")
        self.btn_refresh_processes.clicked.connect(self.refresh_processes)

        self.btn_kill_process = QPushButton("结束进程")
        self.btn_kill_process.setObjectName("danger")
        self.btn_kill_process.clicked.connect(self.kill_process)

        self.btn_process_info = QPushButton("进程详情")
        self.btn_process_info.clicked.connect(self.show_process_info)

        toolbar.addWidget(self.btn_refresh_processes)
        toolbar.addWidget(self.btn_kill_process)
        toolbar.addWidget(self.btn_process_info)
        toolbar.addStretch()

        layout.addLayout(toolbar)

        # 搜索栏
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("搜索:"))
        self.input_process_search = QLineEdit()
        self.input_process_search.setPlaceholderText("输入进程名或PID搜索...")
        self.input_process_search.textChanged.connect(self.filter_processes)
        search_layout.addWidget(self.input_process_search)
        layout.addLayout(search_layout)

        # 进程列表
        self.process_table = QTableWidget()
        self.process_table.setColumnCount(5)
        self.process_table.setHorizontalHeaderLabels(["PID", "进程名", "CPU%", "内存", "线程数"])
        self.process_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.process_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.process_table.setSortingEnabled(True)
        self.process_table.setAlternatingRowColors(True)
        self.process_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.process_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.process_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.process_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.process_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.process_table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                color: #333333;
                border: 1px solid #cccccc;
                border-radius: 4px;
                font-size: 13px;
            }
            QTableWidget::item {
                color: #333333;
                padding: 4px;
            }
            QTableWidget::item:selected {
                background-color: #4CAF50;
                color: white;
            }
            QTableWidget::item:hover {
                background-color: #e8f5e9;
            }
            QHeaderView::section {
                background-color: #4CAF50;
                color: white;
                padding: 8px;
                border: none;
                font-weight: bold;
            }
        """)

        layout.addWidget(self.process_table)

        # 状态
        self.label_process_status = QLabel("未加载进程列表")
        layout.addWidget(self.label_process_status)

        return tab

    def create_scanner_tab(self):
        """创建敏感信息扫描标签"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 扫描配置区域
        config_group = QGroupBox("扫描配置")
        config_layout = QVBoxLayout()

        # 扫描模式选择
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("扫描模式:"))

        self.combo_scan_mode = QComboBox()
        for mode_name in SCAN_PROFILES.keys():
            self.combo_scan_mode.addItem(mode_name)
        self.combo_scan_mode.setCurrentText("快速扫描")
        mode_layout.addWidget(self.combo_scan_mode)

        # 自定义关键字输入
        mode_layout.addWidget(QLabel("自定义关键字:"))
        self.input_custom_keywords = QLineEdit()
        self.input_custom_keywords.setPlaceholderText("如: password, secret, api_key (逗号分隔)")
        self.input_custom_keywords.setMinimumWidth(250)
        mode_layout.addWidget(self.input_custom_keywords)

        config_layout.addLayout(mode_layout)

        # 扫描选项
        option_layout = QHBoxLayout()

        self.check_scan_content = QCheckBox("扫描文件内容")
        self.check_scan_content.setChecked(True)
        option_layout.addWidget(self.check_scan_content)

        self.check_scan_sdcard = QCheckBox("扫描 /sdcard/")
        self.check_scan_sdcard.setChecked(True)
        option_layout.addWidget(self.check_scan_sdcard)

        self.check_scan_data = QCheckBox("扫描 /data/")
        self.check_scan_data.setChecked(True)
        option_layout.addWidget(self.check_scan_data)

        self.check_scan_system = QCheckBox("扫描 /system/")
        option_layout.addWidget(self.check_scan_system)

        config_layout.addLayout(option_layout)

        config_group.setLayout(config_layout)
        layout.addWidget(config_group)

        # 扫描控制
        control_layout = QHBoxLayout()

        self.btn_start_scan = QPushButton("开始扫描")
        self.btn_start_scan.setObjectName("warning")
        self.btn_start_scan.clicked.connect(self.start_sensitive_scan)
        control_layout.addWidget(self.btn_start_scan)

        self.btn_stop_scan = QPushButton("停止")
        self.btn_stop_scan.setObjectName("danger")
        self.btn_stop_scan.setEnabled(False)
        self.btn_stop_scan.clicked.connect(self.stop_sensitive_scan)
        control_layout.addWidget(self.btn_stop_scan)

        self.btn_export_report = QPushButton("导出报告")
        self.btn_export_report.setEnabled(False)
        self.btn_export_report.clicked.connect(self.export_scan_report)
        control_layout.addWidget(self.btn_export_report)

        control_layout.addStretch()

        # 统计信息
        self.label_scan_stats = QLabel("就绪")
        control_layout.addWidget(self.label_scan_stats)

        layout.addLayout(control_layout)

        # 扫描进度
        self.scan_progress = QProgressBar()
        self.scan_progress.setMinimumHeight(20)
        layout.addWidget(self.scan_progress)

        # 结果显示区域
        results_group = QGroupBox("扫描结果")
        results_layout = QVBoxLayout()

        # 结果统计栏
        stats_layout = QHBoxLayout()
        self.label_high_risk = QLabel("高风险: 0")
        self.label_high_risk.setStyleSheet("color: #ff3b30; font-weight: bold;")
        stats_layout.addWidget(self.label_high_risk)

        self.label_medium_risk = QLabel("中风险: 0")
        self.label_medium_risk.setStyleSheet("color: #ff9500; font-weight: bold;")
        stats_layout.addWidget(self.label_medium_risk)

        self.label_low_risk = QLabel("低风险: 0")
        self.label_low_risk.setStyleSheet("color: #34c759; font-weight: bold;")
        stats_layout.addWidget(self.label_low_risk)

        stats_layout.addStretch()

        results_layout.addLayout(stats_layout)

        # 结果表格
        self.scan_results_table = QTableWidget()
        self.scan_results_table.setColumnCount(4)
        self.scan_results_table.setHorizontalHeaderLabels(["风险", "类型", "路径", "描述"])
        self.scan_results_table.setColumnWidth(0, 60)
        self.scan_results_table.setColumnWidth(1, 100)
        self.scan_results_table.setColumnWidth(2, 350)
        self.scan_results_table.setColumnWidth(3, 150)
        self.scan_results_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.scan_results_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.scan_results_table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                color: #333333;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                font-size: 12px;
            }
            QTableWidget::item {
                padding: 8px;
            }
        """)
        results_layout.addWidget(self.scan_results_table)

        results_group.setLayout(results_layout)
        layout.addWidget(results_group)

        # 扫描日志
        self.scan_log = QTextEdit()
        self.scan_log.setReadOnly(True)
        self.scan_log.setMaximumHeight(100)
        self.scan_log.setFont(QFont("Monaco", 9))
        self.scan_log.setPlaceholderText("扫描日志...")
        layout.addWidget(self.scan_log)

        # 初始化扫描器
        self.scanner = SensitiveScanner(self.adb)
        self.scan_results = []

        return tab

    def start_sensitive_scan(self):
        """开始敏感信息扫描"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        # 获取扫描模式
        mode_name = self.combo_scan_mode.currentText()
        mode_config = SCAN_PROFILES.get(mode_name, SCAN_PROFILES["快速扫描"])

        # 确定扫描路径
        paths = []
        if self.check_scan_sdcard.isChecked():
            paths.append("/sdcard/")
        if self.check_scan_data.isChecked():
            paths.append("/data/")
        if self.check_scan_system.isChecked():
            paths.append("/system/")

        if not paths:
            QMessageBox.warning(self, "警告", "请选择至少一个扫描目录")
            return

        # 更新UI状态
        self.btn_start_scan.setEnabled(False)
        self.btn_stop_scan.setEnabled(True)
        self.btn_export_report.setEnabled(False)
        self.scan_results_table.setRowCount(0)
        self.scan_results = []
        self.scan_log.clear()
        self.scan_progress.setValue(0)

        # 更新统计
        self.label_high_risk.setText("高风险: 0")
        self.label_medium_risk.setText("中风险: 0")
        self.label_low_risk.setText("低风险: 0")

        self.label_scan_stats.setText("正在扫描...")

        # 在后台线程执行扫描
        def scan():
            self.scanner = SensitiveScanner(self.adb)

            def progress_callback(msg):
                # 更新进度日志
                def update_log():
                    self.scan_log.append(msg)
                    # 滚动到底部
                    cursor = self.scan_log.textCursor()
                    cursor.movePosition(QTextCursor.End)
                    self.scan_log.setTextCursor(cursor)

                    # 更新进度条
                    self.scan_progress.setValue(self.scan_progress.value() + 1)

                # 使用 QTimer.singleShot 在主线程更新
                QTimer.singleShot(0, update_log)

            self.scanner.set_callback(progress_callback)

            # 执行扫描
            results = self.scanner.scan(
                paths=paths,
                content_scan=self.check_scan_content.isChecked()
            )

            self.scan_results = results

            # 更新统计
            high_risk = len([r for r in results if r.risk_level == "high"])
            medium_risk = len([r for r in results if r.risk_level == "medium"])
            low_risk = len([r for r in results if r.risk_level == "low"])

            def update_results():
                self.label_high_risk.setText(f"高风险: {high_risk}")
                self.label_medium_risk.setText(f"中风险: {medium_risk}")
                self.label_low_risk.setText(f"低风险: {low_risk}")

                self.scan_results_table.setRowCount(len(results))
                for i, result in enumerate(results):
                    # 风险等级
                    risk_item = QTableWidgetItem()
                    if result.risk_level == "high":
                        risk_item.setText("⚠️ 高")
                        risk_item.setBackground(QColor("#ffebee"))
                    elif result.risk_level == "medium":
                        risk_item.setText("⚡ 中")
                        risk_item.setBackground(QColor("#fff3e0"))
                    else:
                        risk_item.setText("ℹ️ 低")
                        risk_item.setBackground(QColor("#e8f5e9"))

                    self.scan_results_table.setItem(i, 0, risk_item)
                    self.scan_results_table.setItem(i, 1, QTableWidgetItem(result.file_type))
                    self.scan_results_table.setItem(i, 2, QTableWidgetItem(result.path))
                    self.scan_results_table.setItem(i, 3, QTableWidgetItem(result.description))

                self.scan_progress.setValue(100)
                self.label_scan_stats.setText(f"扫描完成，发现 {len(results)} 个敏感文件")

                self.btn_start_scan.setEnabled(True)
                self.btn_stop_scan.setEnabled(False)
                self.btn_export_report.setEnabled(len(results) > 0)

                self.scan_log.append("\n=== 扫描完成 ===")

            QTimer.singleShot(0, update_results)

        # 启动扫描线程
        import threading
        scan_thread = threading.Thread(target=scan)
        scan_thread.daemon = True
        scan_thread.start()

    def stop_sensitive_scan(self):
        """停止扫描"""
        if hasattr(self, 'scanner') and self.scanner:
            self.scanner.stop_scan()

        self.btn_start_scan.setEnabled(True)
        self.btn_stop_scan.setEnabled(False)
        self.label_scan_stats.setText("扫描已停止")
        self.scan_log.append("\n=== 扫描已停止 ===")

    def export_scan_report(self):
        """导出扫描报告"""
        if not hasattr(self, 'scanner') or not self.scanner:
            return

        report = self.scanner.generate_report()

        path, _ = QFileDialog.getSaveFileName(
            self, "保存报告",
            f"sensitive_scan_report_{time.strftime('%Y%m%d_%H%M%S')}.txt",
            "文本文件 (*.txt);;所有文件 (*.*)"
        )

        if path:
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(report)
                QMessageBox.information(self, "成功", f"报告已保存到:\n{path}")
            except Exception as e:
                QMessageBox.warning(self, "失败", f"保存失败:\n{str(e)}")

    def create_menu(self):
        """创建菜单栏"""
        menubar = self.menuBar()

        # 文件菜单
        file_menu = menubar.addMenu("文件")

        refresh_action = QAction("刷新设备", self)
        refresh_action.setShortcut("F5")
        refresh_action.triggered.connect(self.scan_devices)
        file_menu.addAction(refresh_action)

        file_menu.addSeparator()

        exit_action = QAction("退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # 设备菜单
        device_menu = menubar.addMenu("设备")

        scan_action = QAction("扫描设备", self)
        scan_action.triggered.connect(self.scan_devices)
        device_menu.addAction(scan_action)

        wireless_action = QAction("无线连接...", self)
        wireless_action.triggered.connect(self.show_wireless_dialog)
        device_menu.addAction(wireless_action)

        device_menu.addSeparator()

        reboot_action = QAction("重启设备", self)
        reboot_action.triggered.connect(self.reboot_device)
        device_menu.addAction(reboot_action)

        # 工具菜单
        tools_menu = menubar.addMenu("工具")

        screenshot_action = QAction("屏幕截图", self)
        screenshot_action.setShortcut("Ctrl+S")
        screenshot_action.triggered.connect(self.take_screenshot)
        tools_menu.addAction(screenshot_action)

        scrcpy_action = QAction("启动 scrcpy", self)
        scrcpy_action.setShortcut("Ctrl+R")
        scrcpy_action.triggered.connect(self.start_scrcpy)
        tools_menu.addAction(scrcpy_action)

        tools_menu.addSeparator()

        logcat_action = QAction("刷新日志", self)
        logcat_action.setShortcut("Ctrl+L")
        logcat_action.triggered.connect(self.refresh_logcat)
        tools_menu.addAction(logcat_action)

        # 设置菜单
        settings_menu = menubar.addMenu("设置")

        theme_action = QAction("主题设置...", self)
        theme_action.setShortcut("Ctrl+T")
        theme_action.triggered.connect(self.show_theme_settings)
        settings_menu.addAction(theme_action)

        settings_menu.addSeparator()

        # 预设主题子菜单
        theme_submenu = QMenu("预设主题", self)
        settings_menu.addMenu(theme_submenu)

        for theme_key, theme in THEMES.items():
            action = QAction(theme["name"], self)
            action.setCheckable(True)
            action.setData(theme_key)
            if theme_key == self.theme_mgr.current_theme:
                action.setChecked(True)
            action.triggered.connect(lambda checked, key=theme_key: self.apply_theme(key))
            theme_submenu.addAction(action)

        # 帮助菜单
        help_menu = menubar.addMenu("帮助")

        about_action = QAction("关于", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

        install_help_action = QAction("安装 scrcpy 指导", self)
        install_help_action.triggered.connect(self.show_scrcpy_install_help)
        help_menu.addAction(install_help_action)

    def init_app(self):
        """初始化应用"""
        self.check_adb_status()
        self.check_scrcpy_status()
        self.scan_devices()

    def check_adb_status(self):
        """检查 ADB 状态"""
        self.label_adb.setText("ADB: 检查中...")

        def check():
            return self.adb.get_devices()

        self.run_worker_thread(check, self.on_adb_check_complete)

    def on_adb_check_complete(self, result):
        """ADB 检查完成"""
        if result.get("success"):
            devices = result.get("result", [])
            if isinstance(devices, list) and len(devices) > 0:
                self.label_adb.setText(f"✅ ADB 可用 ({len(devices)} 设备)")
            else:
                self.label_adb.setText("✅ ADB 可用 (无设备)")
        else:
            self.label_adb.setText("❌ ADB 不可用")

    def check_scrcpy_status(self):
        """检查 scrcpy 状态"""
        status = self.scrcpy_mgr.get_status()

        if status["available"]:
            self.label_scrcpy_status.setText("✅ 已安装")
            self.label_scrcpy_version.setText(status["version"] or "-")
            self.label_scrcpy_path.setText(status["path"] or "-")
            self.btn_start_scrcpy.setEnabled(True)
        else:
            self.label_scrcpy_status.setText("❌ 未安装")
            self.label_scrcpy_version.setText("-")
            self.label_scrcpy_path.setText("点击帮助查看安装方法")
            self.btn_start_scrcpy.setEnabled(False)

        if status["running"]:
            self.label_scrcpy.setText("scrcpy: 运行中")
            self.btn_start_scrcpy.setEnabled(False)
            self.btn_stop_scrcpy.setEnabled(True)
        else:
            self.label_scrcpy.setText("scrcpy: 未运行")
            self.btn_stop_scrcpy.setEnabled(False)

    def scan_devices(self):
        """扫描设备"""
        self.device_list.clear()
        self.label_device.setText("设备: 扫描中...")

        # 更新设备选择下拉框
        self.combo_scrcpy_device.clear()

        def scan():
            return self.adb.get_devices()

        self.run_worker_thread(scan, self.on_scan_complete)

    def on_scan_complete(self, result):
        """扫描完成"""
        if result.get("success"):
            devices = result.get("result", [])
            self.devices = devices if isinstance(devices, list) else []

            for device in self.devices:
                item_text = f"{device['id']} ({device['type']})"
                item = QListWidgetItem(item_text)
                self.device_list.addItem(item)

                # 添加到 scrcpy 设备选择
                self.combo_scrcpy_device.addItem(device['id'])

            if self.devices:
                self.label_device.setText(f"设备: {len(self.devices)} 个已连接")
            else:
                self.label_device.setText("设备: 未连接")
        else:
            self.label_device.setText("设备: 扫描失败")

    def auto_refresh_devices(self):
        """自动刷新设备"""
        if self.device_list.count() == 0:
            self.scan_devices()

    def connect_device(self):
        """连接设备"""
        current_item = self.device_list.currentItem()
        if not current_item:
            QMessageBox.warning(self, "警告", "请先选择设备")
            return

        index = self.device_list.row(current_item)
        if index < len(self.devices):
            self.current_device = self.devices[index]['id']
            self.adb.current_device = self.current_device
            self.file_mgr.adb.current_device = self.current_device
            self.shell_manager.set_device(self.current_device)

            self.label_device.setText(f"设备: 已连接 {self.current_device}")
            self.status_bar.showMessage(f"已连接设备: {self.current_device}")

            self.check_root_status()
            self.refresh_files()

    def disconnect_device(self):
        """断开设备"""
        self.current_device = None
        self.adb.current_device = None
        self.file_mgr.adb.current_device = None
        self.shell_manager.set_device(None)
        self.label_device.setText("设备: 未连接")
        self.label_root.setText("Root: 未连接")
        self.status_bar.showMessage("已断开设备")

    def connect_wireless(self):
        """无线连接"""
        ip = self.input_ip.text().strip()
        port = self.input_port.text().strip()

        if not ip:
            QMessageBox.warning(self, "警告", "请输入 IP 地址")
            return

        self.status_bar.showMessage(f"正在连接 {ip}:{port}...")

        def connect():
            return self.adb.connect_wireless(ip, int(port) if port else 5555)

        self.run_worker_thread(connect, self.on_wireless_connect_complete)

    def on_wireless_connect_complete(self, result):
        """无线连接完成"""
        if result.get("success"):
            QMessageBox.information(self, "成功", result.get("result", {}).get("message", "连接成功"))
            self.scan_devices()
        else:
            error = result.get("error", "连接失败")
            QMessageBox.warning(self, "失败", error)

    def check_root_status(self):
        """检查 root 权限"""
        if not self.current_device:
            return

        def check():
            return self.adb.check_root_access()

        self.run_worker_thread(check, self.on_root_check_complete)

    def on_root_check_complete(self, result):
        """Root 检查完成"""
        if result.get("success"):
            root_info = result.get("result", {})
            if root_info.get("is_root"):
                self.label_root.setText(f"Root: ✅ ({root_info.get('method', '未知')})")
                self.label_rooted.setText("已 Root")
            else:
                self.label_root.setText("Root: ❌ (无权限)")
                self.label_rooted.setText("未 Root")
        else:
            self.label_root.setText("Root: 检查失败")

    def show_wireless_dialog(self):
        """显示无线连接对话框"""
        self.input_ip.setFocus()
        self.input_ip.selectAll()

    # ==================== 文件管理相关 ====================

    def refresh_files(self):
        """刷新文件列表"""
        if not self.current_device:
            self.label_file_status.setText("请先连接设备")
            return

        self.file_tree.clear()
        self.label_file_status.setText("正在加载...")

        def load():
            return self.file_mgr.list_files(self.current_path)

        self.run_worker_thread(load, self.on_files_loaded)

    def on_files_loaded(self, result):
        """文件加载完成"""
        if result.get("success"):
            files = result.get("result", [])
            self.file_tree.clear()

            for file_info in files:
                item = QTreeWidgetItem(self.file_tree)
                name = file_info.get("name", "")
                file_type = file_info.get("type", "")

                # 文件夹显示为蓝色，文件显示为灰色
                if file_type == "directory":
                    item.setText(0, f"📁 {name}")
                    # 设置为粗体
                    font = item.font(0)
                    font.setBold(True)
                    item.setFont(0, font)
                    for col in range(4):
                        item.setForeground(col, QColor("#1976D2"))  # 蓝色
                elif file_type == "link":
                    item.setText(0, f"🔗 {name}")
                    for col in range(4):
                        item.setForeground(col, QColor("#9C27B0"))  # 紫色
                else:
                    # 普通文件，根据扩展名设置颜色
                    item.setText(0, f"📄 {name}")
                    for col in range(4):
                        item.setForeground(col, QColor("#666666"))  # 灰色

                item.setText(1, file_info.get("size", ""))
                item.setText(2, file_info.get("permissions", ""))
                item.setText(3, f"{file_info.get('owner', '')}:{file_info.get('group', '')}")
                item.setText(4, file_info.get("mod_time", ""))

                item.setData(0, Qt.UserRole, file_info.get("full_path", ""))
                item.setData(0, Qt.UserRole + 1, file_type)

            self.label_file_status.setText(f"共 {len(files)} 个文件/目录")
        else:
            self.label_file_status.setText("加载失败")

    def on_file_double_click(self, item):
        """文件双击事件"""
        file_type = item.data(0, Qt.UserRole + 1)
        full_path = item.data(0, Qt.UserRole)

        if file_type == "directory":
            self.current_path = full_path
            self.input_path.setText(self.current_path)
            self.refresh_files()

    def on_files_dropped(self, file_paths):
        """处理拖拽到文件列表的文件（从电脑导入到设备）"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        # 询问用户确认
        file_count = len(file_paths)
        reply = QMessageBox.question(
            self, "确认导入",
            f"确定要将 {file_count} 个文件导入到设备当前目录吗？\n\n{self.current_path}",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        # 执行导入
        def do_push():
            results = []
            for local_path in file_paths:
                if os.path.isfile(local_path):
                    filename = os.path.basename(local_path)
                    dest_path = f"{self.current_path}/{filename}" if not self.current_path.endswith('/') else f"{self.current_path}{filename}"
                    result = self.file_mgr.push(local_path, dest_path)
                    results.append({"file": filename, "result": result})
            return results

        def on_complete(result):
            if result.get("success"):
                results = result.get("result", [])
                success_count = sum(1 for r in results if r.get("result", {}).get("success"))
                self.label_file_status.setText(f"导入完成: {success_count}/{len(results)} 个文件成功")
                self.refresh_files()
            else:
                self.label_file_status.setText(f"导入失败: {result.get('error', '未知错误')}")

        self.run_worker_thread(do_push, on_complete)

    def navigate_path(self):
        """跳转到路径"""
        path = self.input_path.text().strip()
        if path:
            self.navigate_to_path(path)

    def navigate_to_path(self, path):
        """导航到指定路径"""
        self.current_path = path
        self.input_path.setText(path)
        self.refresh_files()

    def go_parent(self):
        """返回上级目录"""
        if self.current_path != "/":
            if self.current_path.endswith("/"):
                self.current_path = self.current_path[:-1]
            parent = "/".join(self.current_path.split("/")[:-1])
            if not parent:
                parent = "/"
            self.current_path = parent
            self.input_path.setText(self.current_path)
            self.refresh_files()

    def create_directory(self):
        """创建目录"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        from PyQt5.QtWidgets import QInputDialog

        name, ok = QInputDialog.getText(self, "新建文件夹", "请输入文件夹名称:")
        if ok and name:
            remote_path = f"{self.current_path.rstrip('/')}/{name}"

            def create():
                return self.file_mgr.create_directory(remote_path)

            self.run_worker_thread(create, self.on_directory_created)

    def on_directory_created(self, result):
        """目录创建完成"""
        if result.get("success"):
            QMessageBox.information(self, "成功", "文件夹创建成功")
            self.refresh_files()
        else:
            QMessageBox.warning(self, "失败", result.get("error", "创建失败"))

    def pull_file(self):
        """拉取文件或文件夹"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        current_item = self.file_tree.currentItem()
        if not current_item:
            QMessageBox.warning(self, "警告", "请选择要拉取的文件或文件夹")
            return

        file_path = current_item.data(0, Qt.UserRole)
        file_type = current_item.data(0, Qt.UserRole + 1)

        if file_type == "directory":
            # 是文件夹，询问是否拉取整个文件夹
            folder_name = current_item.text(0).replace("📁 ", "")
            reply = QMessageBox.question(
                self, "确认拉取文件夹",
                f"确定要拉取整个文件夹 '{folder_name}' 吗？\n\n这将递归下载文件夹下所有文件",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

            # 选择保存位置
            local_dir = QFileDialog.getExistingDirectory(
                self, "选择保存位置",
                folder_name,
                QFileDialog.ShowDirsOnly
            )
            if not local_dir:
                return

            self.label_file_status.setText(f"正在拉取文件夹 {folder_name}...")

            def pull():
                return self.file_mgr.pull_directory(file_path, local_dir)

            self.run_worker_thread(pull, self.on_pull_directory_complete)
        else:
            # 普通文件
            local_path, _ = QFileDialog.getSaveFileName(
                self, "保存文件",
                current_item.text(0).replace("📄 ", "").replace("🔗 ", ""),
                "所有文件 (*.*)"
            )

            if local_path:
                def pull():
                    return self.file_mgr.pull_file(file_path, local_path)

                self.run_worker_thread(pull, self.on_pull_complete)

    def on_pull_complete(self, result):
        """文件拉取完成"""
        if result.get("success"):
            QMessageBox.information(self, "成功", f"文件已保存到:\n{result.get('result', {}).get('path', '')}")
        else:
            QMessageBox.warning(self, "失败", result.get("error", "拉取失败"))
        self.label_file_status.setText("拉取完成")

    def on_pull_directory_complete(self, result):
        """文件夹拉取完成"""
        if result.get("success"):
            stats = result.get("result", {})
            QMessageBox.information(
                self, "成功",
                f"文件夹已保存到:\n{stats.get('path', '')}\n\n"
                f"共拉取 {stats.get('file_count', 0)} 个文件"
            )
        else:
            QMessageBox.warning(self, "失败", result.get("error", "拉取失败"))
        self.label_file_status.setText("拉取完成")

    def push_file(self):
        """推送文件"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        local_path, _ = QFileDialog.getOpenFileName(self, "选择要推送的文件")

        if local_path:
            from PyQt5.QtWidgets import QInputDialog

            remote_name, ok = QInputDialog.getText(
                self, "推送文件",
                "请输入设备上的保存路径:",
                text=f"{self.current_path}{Path(local_path).name}"
            )

            if ok and remote_name:
                def push():
                    return self.file_mgr.push_file(local_path, remote_name)

                self.run_worker_thread(push, self.on_push_complete)

    def on_push_complete(self, result):
        """文件推送完成"""
        if result.get("success"):
            QMessageBox.information(self, "成功", "文件推送成功")
            self.refresh_files()
        else:
            QMessageBox.warning(self, "失败", result.get("error", "推送失败"))

    def delete_file(self):
        """删除文件"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        current_item = self.file_tree.currentItem()
        if not current_item:
            QMessageBox.warning(self, "警告", "请选择要删除的文件")
            return

        file_path = current_item.data(0, Qt.UserRole)
        file_name = current_item.text(0)

        reply = QMessageBox.question(
            self, "确认删除",
            f"确定要删除 '{file_name}' 吗?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            def delete():
                return self.file_mgr.delete_file(file_path)

            self.run_worker_thread(delete, self.on_delete_complete)

    def on_delete_complete(self, result):
        """文件删除完成"""
        if result.get("success"):
            QMessageBox.information(self, "成功", "删除成功")
            self.refresh_files()
        else:
            QMessageBox.warning(self, "失败", result.get("error", "删除失败"))

    # ==================== 应用管理相关 ====================

    def refresh_apps(self):
        """刷新应用列表"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        self.app_list.clear()
        self.label_app_status.setText("正在加载应用列表...")
        self.btn_refresh_apps.setEnabled(False)

        def load():
            return self.adb.get_installed_packages()

        self.run_worker_thread(load, self.on_apps_loaded)

    def on_apps_loaded(self, result):
        """应用列表加载完成"""
        self.btn_refresh_apps.setEnabled(True)

        if result.get("success"):
            packages = result.get("result", [])
            self.app_list.clear()

            for pkg in packages:
                package_name = pkg.get("name", "")
                apk_size = pkg.get("apk_size", 0)

                # 计算图标缓存路径（与AYA一致：packageName.apkSize.png）
                icon_path = None
                if apk_size:
                    cache_key = f"{package_name}.{apk_size}.png"
                    icon_dir = os.path.expanduser("~/.adb_assistant/icons")
                    potential_icon = os.path.join(icon_dir, cache_key)
                    if os.path.exists(potential_icon):
                        icon_path = potential_icon

                self.app_list.add_app(
                    name=pkg.get("version_name", package_name) or package_name,
                    package=package_name,
                    version=pkg.get("version_name", "") or "",
                    app_type=pkg.get("type", "user"),
                    size=pkg.get("size", "-"),
                    icon_path=icon_path
                )

            self.label_app_status.setText(f"共 {len(packages)} 个应用")
        else:
            self.label_app_status.setText("加载失败")

    def on_app_selected_from_list(self, package: str):
        """从图标列表选中应用"""
        # 显示应用详情
        self.show_app_info()

    def filter_apps(self, text):
        """过滤应用列表"""
        self.app_list.filter_apps(text)

    def get_selected_package(self):
        """获取选中的包"""
        current_item = self.app_list.currentItem()
        if current_item:
            return current_item.data(Qt.UserRole)
        return None

    def install_apk(self):
        """安装 APK"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        apk_path, _ = QFileDialog.getOpenFileName(
            self, "选择 APK 文件",
            "",
            "APK 文件 (*.apk);;所有文件 (*.*)"
        )

        if apk_path:
            self.status_bar.showMessage(f"正在安装 {Path(apk_path).name}...")

            def install():
                return self.adb.install_apk(apk_path)

            self.run_worker_thread(install, self.on_install_complete)

    def on_install_complete(self, result):
        """安装完成"""
        if result.get("success"):
            QMessageBox.information(self, "成功", "APK 安装成功")
        else:
            QMessageBox.warning(self, "失败", result.get("error", "安装失败"))

        self.status_bar.showMessage("就绪")

    def uninstall_app(self):
        """卸载应用"""
        package = self.get_selected_package()
        if not package:
            QMessageBox.warning(self, "警告", "请先选择要卸载的应用")
            return

        reply = QMessageBox.question(
            self, "确认卸载",
            f"确定要卸载 '{package}' 吗?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            def uninstall():
                return self.adb.uninstall_apk(package)

            self.run_worker_thread(uninstall, self.on_uninstall_complete)

    def on_uninstall_complete(self, result):
        """卸载完成"""
        if result.get("success"):
            QMessageBox.information(self, "成功", "应用已卸载")
            self.refresh_apps()
        else:
            QMessageBox.warning(self, "失败", result.get("error", "卸载失败"))

    def clear_app_data(self):
        """清除应用数据"""
        package = self.get_selected_package()
        if not package:
            QMessageBox.warning(self, "警告", "请先选择应用")
            return

        reply = QMessageBox.question(
            self, "确认",
            f"确定要清除 '{package}' 的数据吗?\n此操作不可恢复!",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            def clear():
                return self.adb.clear_app_data(package)

            self.run_worker_thread(clear, self.on_clear_data_complete)

    def on_clear_data_complete(self, result):
        """清除数据完成"""
        if result.get("success"):
            QMessageBox.information(self, "成功", "数据已清除")
        else:
            QMessageBox.warning(self, "失败", result.get("error", "清除失败"))

    def force_stop_app(self):
        """强制停止应用"""
        package = self.get_selected_package()
        if not package:
            QMessageBox.warning(self, "警告", "请先选择应用")
            return

        def stop():
            return self.adb.force_stop_app(package)

        self.run_worker_thread(stop, self.on_force_stop_complete)

    def on_force_stop_complete(self, result):
        """强制停止完成"""
        if result.get("success"):
            QMessageBox.information(self, "成功", "应用已停止")
        else:
            QMessageBox.warning(self, "失败", result.get("error", "停止失败"))

    def show_app_info(self):
        """显示应用详情"""
        package = self.get_selected_package()
        if not package:
            QMessageBox.warning(self, "警告", "请先选择应用")
            return

        def get_info():
            return self.adb.get_package_info(package)

        self.run_worker_thread(get_info, self.on_app_info_loaded)

    def on_app_info_loaded(self, result):
        """应用信息加载完成（增强版，显示AYA风格详情）"""
        if result.get("success"):
            info = result.get("result", {})

            # 构建详细信息（参考AYA）
            details = f"""包名: {info.get('name', '-')}
版本: {info.get('version_name', '-')} ({info.get('version_code', '-')})
类型: {'系统应用' if info.get('system') else '用户应用'}
APK路径: {info.get('apk_path', '-')}
APK大小: {info.get('size', '-')}
首次安装: {info.get('first_install_time', '-')}
最后更新: {info.get('last_update_time', '-')}
启用状态: {'是' if info.get('enabled', True) else '否'}
权限数: {info.get('permission_count', '-')}

权限列表:
"""
            perms = info.get("permissions", [])
            if perms:
                details += "\n".join(f"  - {p}" for p in perms[:30])
                if len(perms) > 30:
                    details += f"\n  ... 还有 {len(perms) - 30} 个权限"
            else:
                details += "  无"

            # 如果有本地图标路径，更新缓存
            icon_local = info.get("icon_local")
            if icon_local:
                details += f"\n\n图标: {icon_local}"

            QMessageBox.information(self, "应用详情", details)
        else:
            QMessageBox.warning(self, "失败", "无法获取应用信息")

    def pull_apk(self):
        """拉取选中的应用 APK"""
        package = self.get_selected_package()
        if not package:
            QMessageBox.warning(self, "警告", "请先选择要拉取的应用")
            return

        # 选择保存位置
        save_path, _ = QFileDialog.getSaveFileName(
            self, "保存 APK", f"{package}.apk", "APK 文件 (*.apk)"
        )
        if not save_path:
            return

        self.label_app_status.setText(f"正在拉取 {package}...")

        def do_pull():
            return self.adb.pull_apk(package, save_path)

        self.run_worker_thread(do_pull, self.on_pull_apk_complete)

    def on_pull_apk_complete(self, result):
        """拉取 APK 完成"""
        if result.get("success"):
            path = result.get("path", "")
            method = result.get("method", "direct")
            QMessageBox.information(
                self, "成功",
                f"APK 已保存到:\n{path}\n\n方法: {method}"
            )
            self.label_app_status.setText("拉取完成")
        else:
            QMessageBox.warning(
                self, "失败",
                f"拉取失败: {result.get('message', '未知错误')}\n\n"
                "提示: 部分应用禁止被提取，可能需要 root 权限"
            )
            self.label_app_status.setText("拉取失败")

    # ==================== 进程管理 ====================

    def refresh_processes(self):
        """刷新进程列表"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        self.label_process_status.setText("正在加载进程列表...")
        self.btn_refresh_processes.setEnabled(False)

        def load():
            return self.adb.get_running_processes()

        self.run_worker_thread(load, self.on_processes_loaded)

    def on_processes_loaded(self, result):
        """进程列表加载完成"""
        self.btn_refresh_processes.setEnabled(True)

        if result.get("success"):
            processes = result.get("result", [])
            self.process_table.setRowCount(0)

            for proc in processes:
                row = self.process_table.rowCount()
                self.process_table.insertRow(row)

                self.process_table.setItem(row, 0, QTableWidgetItem(proc.get("pid", "")))
                self.process_table.setItem(row, 1, QTableWidgetItem(proc.get("name", "")))
                self.process_table.setItem(row, 2, QTableWidgetItem(proc.get("cpu", "0")))
                self.process_table.setItem(row, 3, QTableWidgetItem(proc.get("mem", "0")))
                self.process_table.setItem(row, 4, QTableWidgetItem(proc.get("threads", "1")))

            self.label_process_status.setText(f"共 {len(processes)} 个进程")
        else:
            self.label_process_status.setText("加载失败")

    def filter_processes(self, text):
        """过滤进程列表"""
        for row in range(self.process_table.rowCount()):
            name_item = self.process_table.item(row, 1)
            pid_item = self.process_table.item(row, 0)
            if name_item and pid_item:
                match = text.lower() in name_item.text().lower() or text in pid_item.text()
                self.process_table.setRowHidden(row, not match)

    def get_selected_process(self):
        """获取选中的进程"""
        current_row = self.process_table.currentRow()
        if current_row >= 0:
            pid_item = self.process_table.item(current_row, 0)
            name_item = self.process_table.item(current_row, 1)
            if pid_item and name_item:
                return {"pid": pid_item.text(), "name": name_item.text()}
        return None

    def kill_process(self):
        """结束选中的进程"""
        proc = self.get_selected_process()
        if not proc:
            QMessageBox.warning(self, "警告", "请先选择要结束的进程")
            return

        pid = proc["pid"]
        name = proc["name"]

        reply = QMessageBox.question(
            self, "确认结束进程",
            f"确定要结束进程吗？\n\nPID: {pid}\n名称: {name}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        def kill():
            return self.adb.kill_process(pid)

        self.run_worker_thread(kill, self.on_kill_process_complete)

    def on_kill_process_complete(self, result):
        """结束进程完成"""
        if result.get("success"):
            QMessageBox.information(self, "成功", f"进程已结束\n{result.get('message', '')}")
            self.refresh_processes()
        else:
            QMessageBox.warning(self, "失败", f"结束进程失败: {result.get('message', '未知错误')}")

    def show_process_info(self):
        """显示进程详情"""
        proc = self.get_selected_process()
        if not proc:
            QMessageBox.warning(self, "警告", "请先选择进程")
            return

        # 获取更详细的进程信息
        def get_info():
            result = self.adb.execute_command(f"shell ps -p {proc['pid']} -o pid,ppid,uid,gid,name,threads")
            return result

        self.run_worker_thread(get_info, self.on_process_info_loaded)

    def on_process_info_loaded(self, result):
        """进程详情加载完成"""
        if result.get("success"):
            info = result.get("output", "")
            QMessageBox.information(self, "进程详情", f"详细信息:\n{info}")
        else:
            QMessageBox.warning(self, "失败", "无法获取进程详情")

    # ==================== 日志相关 ====================

    def refresh_logcat(self):
        """刷新日志"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        filter_spec = self.input_log_filter.text().strip() or None

        self.btn_start_log.setEnabled(False)
        self.label_log_status.setText("正在读取日志...")

        def get_log():
            return self.adb.start_logcat(self.current_device, filter_spec)

        self.run_worker_thread(get_log, self.on_logcat_loaded)

    def on_logcat_loaded(self, result):
        """日志加载完成"""
        self.btn_start_log.setEnabled(True)

        if result.get("success"):
            output = result.get("result", {}).get("output", "")
            self.log_text.setPlainText(output)
            self.label_log_status.setText(f"日志已加载 ({len(output)} 字符)")
        else:
            self.label_log_status.setText("日志读取失败")

    def clear_logcat(self):
        """清空日志"""
        self.log_text.clear()
        self.label_log_status.setText("已清空")

    def save_logcat(self):
        """保存日志"""
        if not self.log_text.toPlainText():
            QMessageBox.warning(self, "警告", "没有可保存的日志")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "保存日志",
            f"logcat_{self.current_device}_{time.strftime('%Y%m%d_%H%M%S')}.txt",
            "文本文件 (*.txt);;所有文件 (*.*)"
        )

        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(self.log_text.toPlainText())
                QMessageBox.information(self, "成功", f"日志已保存到:\n{path}")
            except Exception as e:
                QMessageBox.warning(self, "失败", str(e))

    # ==================== scrcpy 相关 ====================

    def start_scrcpy(self):
        """启动 scrcpy"""
        # 检查 scrcpy 是否可用
        if not self.scrcpy_mgr.is_scrcpy_available():
            install_info = self.scrcpy_mgr.install_scrcpy()
            instructions = "\n".join(install_info.get("instructions", []))
            QMessageBox.warning(
                self, "scrcpy 未安装",
                f"请先安装 scrcpy:\n\n{instructions}"
            )
            return

        # 获取设备序列号
        device_serial = self.current_device
        if not device_serial:
            device_serial = self.combo_scrcpy_device.currentText().strip()

        if not device_serial:
            QMessageBox.warning(self, "警告", "请先选择连接的设备")
            return

        # 验证设备是否真的可用
        devices = self.adb.get_devices()
        device_ids = [d['id'] for d in devices]
        if device_serial not in device_ids:
            QMessageBox.warning(self, "警告", f"设备 {device_serial} 未连接或不可用\n请刷新设备列表并重新选择")
            return

        if self.scrcpy_mgr.is_running:
            QMessageBox.warning(self, "警告", "scrcpy 已在运行中")
            return

        # 构建选项
        options = ScrcpyOptions()
        options.serial = device_serial
        options.window_title = f"ADB Assistant - {device_serial}"

        # 从 UI 获取选项
        if self.check_scrcpy_fullscreen.isChecked():
            options.fullscreen = True
        if self.check_scrcpy_always_top.isChecked():
            options.always_on_top = True
        if self.check_scrcpy_show_touches.isChecked():
            options.show_touches = True
        if self.check_scrcpy_stay_awake.isChecked():
            options.stay_awake = True
        if self.check_scrcpy_turn_screen_off.isChecked():
            options.turn_screen_off = True

        # 解析分辨率
        size_map = {"不限制": 0, "2160p": 2160, "1440p": 1440, "1080p": 1080, "720p": 720, "480p": 480, "360p": 360}
        options.max_size = size_map.get(self.combo_scrcpy_max_size.currentText(), 720)

        # 解析帧率
        fps_map = {"不限制": 0, "60": 60, "45": 45, "30": 30, "24": 24}
        options.max_fps = fps_map.get(self.combo_scrcpy_fps.currentText(), 30)

        # 解析码率
        bitrate_map = {"8 Mbps": 8000000, "16 Mbps": 16000000, "4 Mbps": 4000000, "2 Mbps": 2000000, "1 Mbps": 1000000}
        options.video_bit_rate = bitrate_map.get(self.combo_scrcpy_bitrate.currentText(), 8000000)

        # 录制选项
        if self.check_scrcpy_record.isChecked():
            options.record = self.input_scrcpy_record_path.text().strip() or "screenrecord.mp4"

        # 启动
        result = self.scrcpy_mgr.start(options, device_serial)

        if result.get("success"):
            self.status_bar.showMessage("scrcpy 已启动，请查看弹出的窗口")
            self.btn_start_scrcpy.setEnabled(False)
            self.btn_stop_scrcpy.setEnabled(True)
            self.label_scrcpy.setText("scrcpy: 运行中")

            # 创建自定义消息框确保文字可见
            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("scrcpy 已启动")
            msg_box.setText('<b style="color: #333333;">scrcpy 窗口已打开！</b>')
            msg_box.setInformativeText('<b style="color: #333333;">请查看屏幕上的 scrcpy 窗口</b>')
            msg_box.setDetailedText(
                "1. 如果 scrcpy 窗口没有显示，请检查屏幕边缘\n"
                "2. scrcpy 创建的是独立窗口，可能在其他虚拟桌面\n"
                "3. 如果无法控制设备：\n"
                "   - 在手机上确认授权对话框\n"
                "   - 设置 > 开发者选项 > USB调试(安全设置) 开启\n"
                "4. scrcpy 窗口关闭后，点击\"停止 scrcpy\"按钮"
            )
            msg_box.setStyleSheet("""
                QMessageBox {
                    background-color: #ffffff;
                }
                QMessageBox QLabel {
                    color: #333333;
                    background-color: transparent;
                }
                QPushButton {
                    background-color: #4CAF50;
                    color: white;
                    border: none;
                    padding: 8px 16px;
                    border-radius: 4px;
                    min-width: 80px;
                }
                QPushButton:hover {
                    background-color: #45a049;
                }
            """)
            msg_box.exec_()
        else:
            error = result.get("error", "未知错误")
            if "未安装" in error or "not found" in error.lower():
                self.show_scrcpy_install_help()
            else:
                QMessageBox.warning(self, "启动失败", error)

    def stop_scrcpy(self):
        """停止 scrcpy"""
        result = self.scrcpy_mgr.stop()

        if result.get("success"):
            self.status_bar.showMessage("scrcpy 已停止")
            self.btn_start_scrcpy.setEnabled(True)
            self.btn_stop_scrcpy.setEnabled(False)
            self.label_scrcpy.setText("scrcpy: 已停止")
        else:
            QMessageBox.warning(self, "停止失败", result.get("error", "未知错误"))

    def show_scrcpy_install_help(self):
        """显示 scrcpy 安装帮助"""
        install_info = self.scrcpy_mgr.install_scrcpy()
        instructions = "\n".join(install_info.get("instructions", [])) if install_info.get("instructions") else "请访问 https://github.com/Genymobile/scrcpy"

        QMessageBox.information(
            self, "scrcpy 安装指导",
            f"当前系统: {install_info.get('system', '未知')}\n\n{instructions}"
        )

    # ==================== Shell 相关 ====================

    def execute_command(self):
        """执行命令"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        command = self.input_command.text().strip()
        if not command:
            return

        self.output_text.append(f"<span style='color: blue;'>&gt; {command}</span>")

        def execute():
            return self.adb.execute_command(command, shell=True)

        self.run_worker_thread(execute, self.on_command_complete)

    def on_command_complete(self, result):
        """命令执行完成"""
        if result.get("success"):
            output = result.get("result", {}).get("output", "")
            if output:
                self.output_text.append(output)
            else:
                self.output_text.append("<i>(无输出)</i>")
        else:
            error = result.get("error", "执行失败")
            self.output_text.append(f"<span style='color: red;'>❌ {error}</span>")

        self.output_text.append("")

    def set_command(self, command):
        """设置命令"""
        self.input_command.setText(command)

    # ==================== 提权相关 ====================

    def escalate_privilege(self):
        """提权操作"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        method = "auto"
        if self.radio_adb_root.isChecked():
            method = "adb_root"
        elif self.radio_su.isChecked():
            method = "su_cmd"
        elif self.radio_exploit.isChecked():
            method = "exploit"
        elif self.radio_temp.isChecked():
            method = "temp_mount"

        target = "general"
        if self.radio_file.isChecked():
            target = "file_access"
        elif self.radio_system.isChecked():
            target = "system_partition"

        self.privilege_text.clear()
        self.privilege_text.append("🚀 开始提权...")
        self.privilege_text.append(f"方法: {method}")
        self.privilege_text.append(f"目标: {target}")
        self.privilege_text.append("")

        def escalate():
            return self.escalator.auto_escalate(target)

        self.run_worker_thread(escalate, self.on_escalate_complete)

    def on_escalate_complete(self, result):
        """提权完成"""
        if result.get("success"):
            res = result.get("result", {})
            if res.get("success"):
                self.privilege_text.append("✅ 提权成功!")
                self.privilege_text.append(f"方法: {res.get('method')}")
                self.privilege_text.append(f"消息: {res.get('message')}")
                self.check_root_status()
            else:
                self.privilege_text.append("❌ 提权失败")
                self.privilege_text.append(f"消息: {res.get('message')}")
        else:
            self.privilege_text.append(f"❌ 错误: {result.get('error')}")

        self.privilege_text.append("")
        self.privilege_text.append("📋 尝试记录:")

        if result.get("success"):
            res = result.get("result", {})
            for attempt in res.get("attempts", []):
                icon = "✅" if attempt.get("success") else "❌"
                self.privilege_text.append(f"  {icon} {attempt.get('method')}: {attempt.get('message')}")

    # ==================== 其他功能 ====================

    def send_device_key(self, key: str):
        """
        发送按键事件到设备（参考AYA的scrcpy控制功能）

        Args:
            key: 按键名称，如 POWER, HOME, BACK, APP_SWITCH, VOLUME_UP, VOLUME_DOWN, MUTE
        """
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        # 按键映射表
        key_codes = {
            "POWER": "26",
            "HOME": "3",
            "BACK": "4",
            "APP_SWITCH": "187",  # 最近任务键
            "VOLUME_UP": "24",
            "VOLUME_DOWN": "25",
            "MUTE": "164",  # 静音键
            "VOLUME_MUTE": "164",
            "MENU": "82",
            "SEARCH": "84",
            "CAMERA": "27",
            "ENTER": "66",
            "DELETE": "67",
        }

        key_code = key_codes.get(key.upper())
        if not key_code:
            QMessageBox.warning(self, "警告", f"未知的按键: {key}")
            return

        result = self.adb.execute_command(f"shell input keyevent {key_code}")

        if not result.get("success"):
            self.status_bar.showMessage(f"按键 {key} 发送失败")
        else:
            self.status_bar.showMessage(f"按键 {key} 已发送")

    def take_screenshot(self):
        """屏幕截图"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "保存截图",
            f"screenshot_{self.current_device}.png",
            "PNG 图像 (*.png);;所有文件 (*.*)"
        )

        if path:
            self.status_bar.showMessage("正在截图...")

            def shot():
                return self.adb.take_screenshot(path)

            self.run_worker_thread(shot, self.on_screenshot_complete)

    def on_screenshot_complete(self, result):
        """截图完成"""
        self.status_bar.showMessage("就绪")

        if result.get("success"):
            QMessageBox.information(self, "成功", f"截图已保存:\n{result.get('result', {}).get('path', '')}")
        else:
            QMessageBox.warning(self, "失败", result.get("error", "截图失败"))

    def reboot_device(self):
        """重启设备"""
        if not self.current_device:
            QMessageBox.warning(self, "警告", "请先连接设备")
            return

        reply = QMessageBox.question(
            self, "确认重启",
            "确定要重启设备吗?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.status_bar.showMessage("正在重启设备...")

            def reboot():
                return self.adb.reboot_device()

            self.run_worker_thread(reboot, self.on_reboot_complete)

    def on_reboot_complete(self, result):
        """重启完成"""
        self.status_bar.showMessage("就绪")

        if result.get("success"):
            QMessageBox.information(self, "成功", "设备重启中...")
            self.disconnect_device()
        else:
            QMessageBox.warning(self, "失败", result.get("error", "重启失败"))

    def show_about(self):
        """显示关于信息"""
        QMessageBox.about(self, "关于 ADB Assistant",
            "ADB Assistant v2.0\n\n"
            "功能强大的 Android 调试工具\n\n"
            "功能列表:\n"
            "• 设备连接管理\n"
            "• 文件管理\n"
            "• 应用管理\n"
            "• scrcpy 屏幕镜像\n"
            "• 日志查看\n"
            "• 自动提权\n"
            "• Shell 命令\n\n"
            "推荐使用 PyQt5 版本以获得最佳体验"
        )

    def run_worker_thread(self, func, callback):
        """运行工作线程"""
        worker = WorkerThread(func)
        worker.finished.connect(callback)
        worker.finished.connect(lambda r: self.status_bar.showMessage("就绪"))
        worker.start()
        # 保存引用防止被垃圾回收
        if not hasattr(self, '_workers'):
            self._workers = []
        self._workers.append(worker)

    def closeEvent(self, event):
        """窗口关闭事件 - 正确清理资源"""
        # 停止定时器
        if hasattr(self, 'refresh_timer') and self.refresh_timer.isActive():
            self.refresh_timer.stop()

        # 停止 scrcpy
        if hasattr(self, 'scrcpy_mgr') and self.scrcpy_mgr:
            self.scrcpy_mgr.stop()

        # 停止 shell
        if hasattr(self, 'shell_manager') and self.shell_manager:
            self.shell_manager.stop_shell()

        # 停止 shell 输出线程
        if hasattr(self, 'shell_output_thread') and self.shell_output_thread:
            self._stop_shell_thread()

        # 停止日志线程
        if hasattr(self, 'logcat_thread') and self.logcat_thread:
            if self.logcat_thread.isRunning():
                self.logcat_thread.stop()
                self.logcat_thread.wait(1000)  # 等待最多1秒

        # 等待所有工作线程完成
        if hasattr(self, '_workers'):
            for worker in self._workers:
                if worker.isRunning():
                    worker.quit()
                    worker.wait(1000)

        event.accept()

    def centerWindow(self):
        """窗口居中显示"""
        from PyQt5.QtWidgets import QDesktopWidget
        screen = QDesktopWidget().screenGeometry()
        size = self.geometry()
        self.move((screen.width() - size.width()) // 2,
                   (screen.height() - size.height()) // 2)


def main():
    """主函数"""
    if not PYQT5_AVAILABLE:
        print("❌ PyQt5 未安装")
        print("\n请安装依赖:")
        print("  pip install pyqt5")
        print("\n或使用以下命令一键安装:")
        print("  pip install -r requirements_qt.txt")

        req_file = Path(__file__).parent / "requirements_qt.txt"
        with open(req_file, 'w') as f:
            f.write("PyQt5>=5.15.0\n")

        print(f"\n已创建 {req_file}")

        response = input("\n是否立即安装? (y/N): ").strip().lower()
        if response == 'y':
            import subprocess
            subprocess.run([sys.executable, "-m", "pip", "install", "--break-system-packages", "-r", str(req_file)])

        print("\n请重新运行程序")
        return

    app = QApplication(sys.argv)
    app.setApplicationName("ADB Assistant")

    # 强制使用浅色主题，解决 macOS Dark Mode 问题
    app.setStyle("Fusion")
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QPalette, QColor
    palette = QPalette()
    palette.setColor(QPalette.Base, QColor(255, 255, 255))
    palette.setColor(QPalette.Text, QColor(51, 51, 51))
    palette.setColor(QPalette.WindowText, QColor(51, 51, 51))
    palette.setColor(QPalette.Button, QColor(240, 240, 240))
    palette.setColor(QPalette.Inactive, QPalette.Base, QColor(255, 255, 255))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(128, 128, 128))
    app.setPalette(palette)

    # 设置全局样式表
    app.setStyleSheet("""
        QMessageBox {
            background-color: #ffffff;
        }
        QMessageBox QLabel {
            color: #333333;
            background-color: transparent;
        }
        QMessageBox QPushButton {
            background-color: #4CAF50;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            min-width: 80px;
        }
        QMessageBox QPushButton:hover {
            background-color: #45a049;
        }
        QLabel {
            color: #333333;
            background-color: transparent;
        }
    """)

    window = ADBQtApp()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
