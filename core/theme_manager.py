#!/usr/bin/env python3
"""
主题管理器 - macOS 风格和用户自定义主题
支持浅色/深色/自定义主题
"""

from typing import Dict, Optional
from PyQt5.QtCore import QSettings

# 预设主题
THEMES = {
    "macos_light": {
        "name": "macOS Light",
        "description": "经典 macOS 浅色风格",
        "colors": {
            # 背景
            "window_bg": "#f5f5f7",
            "widget_bg": "#ffffff",
            "sidebar_bg": "#f0f0f0",

            # 主色调
            "primary": "#007AFF",
            "primary_hover": "#0056cc",
            "primary_light": "#e8f4ff",

            # 成功/警告/危险
            "success": "#34c759",
            "warning": "#ff9500",
            "danger": "#ff3b30",

            # 文字
            "text_primary": "#1d1d1f",
            "text_secondary": "#86868b",
            "text_inverse": "#ffffff",

            # 边框
            "border": "#d2d2d7",
            "border_light": "#e5e5ea",

            # 阴影
            "shadow": "rgba(0,0,0,0.1)",

            # Tab
            "tab_bg": "#e8e8ed",
            "tab_selected": "#ffffff",

            # 输入框
            "input_bg": "#ffffff",
            "input_border": "#d2d2d7",

            # 滚动条
            "scrollbar": "#c7c7cc",
            "scrollbar_hover": "#8e8e93",
        },
        "effects": {
            "border_radius": "8px",
            "shadow_strength": "light",
            "blur_effects": True,
            "animations": True,
        }
    },

    "macos_dark": {
        "name": "macOS Dark",
        "description": "macOS 深色风格",
        "colors": {
            "window_bg": "#1e1e1e",
            "widget_bg": "#2d2d2d",
            "sidebar_bg": "#252525",

            "primary": "#0a84ff",
            "primary_hover": "#409cff",
            "primary_light": "#1a3a5c",

            "success": "#30d158",
            "warning": "#ff9f0a",
            "danger": "#ff453a",

            "text_primary": "#f5f5f7",
            "text_secondary": "#98989d",
            "text_inverse": "#1d1d1f",

            "border": "#3d3d3d",
            "border_light": "#48484a",

            "shadow": "rgba(0,0,0,0.4)",

            "tab_bg": "#333333",
            "tab_selected": "#2d2d2d",

            "input_bg": "#3d3d3d",
            "input_border": "#48484a",

            "scrollbar": "#5d5d5d",
            "scrollbar_hover": "#787880",
        },
        "effects": {
            "border_radius": "8px",
            "shadow_strength": "medium",
            "blur_effects": False,
            "animations": True,
        }
    },

    "green_hacker": {
        "name": "绿色黑客",
        "description": "经典黑客帝国风格",
        "colors": {
            "window_bg": "#0d0d0d",
            "widget_bg": "#1a1a1a",
            "sidebar_bg": "#0f0f0f",

            "primary": "#00ff00",
            "primary_hover": "#00cc00",
            "primary_light": "#003300",

            "success": "#00ff00",
            "warning": "#ffff00",
            "danger": "#ff0000",

            "text_primary": "#00ff00",
            "text_secondary": "#00aa00",
            "text_inverse": "#000000",

            "border": "#003300",
            "border_light": "#005500",

            "shadow": "rgba(0,255,0,0.1)",

            "tab_bg": "#0f0f0f",
            "tab_selected": "#1a1a1a",

            "input_bg": "#0a0a0a",
            "input_border": "#00ff00",

            "scrollbar": "#003300",
            "scrollbar_hover": "#00ff00",
        },
        "effects": {
            "border_radius": "4px",
            "shadow_strength": "none",
            "blur_effects": False,
            "animations": False,
        }
    },

    "purple_violet": {
        "name": "紫色浪漫",
        "description": "优雅紫色主题",
        "colors": {
            "window_bg": "#f8f5ff",
            "widget_bg": "#ffffff",
            "sidebar_bg": "#ede5ff",

            "primary": "#8b5cf6",
            "primary_hover": "#7c3aed",
            "primary_light": "#ede5ff",

            "success": "#10b981",
            "warning": "#f59e0b",
            "danger": "#ef4444",

            "text_primary": "#1f2937",
            "text_secondary": "#6b7280",
            "text_inverse": "#ffffff",

            "border": "#ddd6fe",
            "border_light": "#ede5ff",

            "shadow": "rgba(139,92,246,0.15)",

            "tab_bg": "#ede5ff",
            "tab_selected": "#ffffff",

            "input_bg": "#ffffff",
            "input_border": "#c4b5fd",

            "scrollbar": "#c4b5fd",
            "scrollbar_hover": "#8b5cf6",
        },
        "effects": {
            "border_radius": "12px",
            "shadow_strength": "medium",
            "blur_effects": True,
            "animations": True,
        }
    },

    "ocean_blue": {
        "name": "海洋蓝",
        "description": "清新海洋风格",
        "colors": {
            "window_bg": "#f0f9ff",
            "widget_bg": "#ffffff",
            "sidebar_bg": "#e0f2fe",

            "primary": "#0ea5e9",
            "primary_hover": "#0284c7",
            "primary_light": "#e0f2fe",

            "success": "#22c55e",
            "warning": "#f59e0b",
            "danger": "#ef4444",

            "text_primary": "#0c4a6e",
            "text_secondary": "#64748b",
            "text_inverse": "#ffffff",

            "border": "#bae6fd",
            "border_light": "#e0f2fe",

            "shadow": "rgba(14,165,233,0.15)",

            "tab_bg": "#e0f2fe",
            "tab_selected": "#ffffff",

            "input_bg": "#ffffff",
            "input_border": "#7dd3fc",

            "scrollbar": "#7dd3fc",
            "scrollbar_hover": "#0ea5e9",
        },
        "effects": {
            "border_radius": "10px",
            "shadow_strength": "light",
            "blur_effects": True,
            "animations": True,
        }
    },

    "nordic": {
        "name": "北欧极简",
        "description": "冷淡极简北欧风格",
        "colors": {
            "window_bg": "#eceff4",
            "widget_bg": "#ffffff",
            "sidebar_bg": "#e5e9f0",

            "primary": "#5c6bc0",
            "primary_hover": "#3f51b5",
            "primary_light": "#e8eaf6",

            "success": "#66bb6a",
            "warning": "#ffa726",
            "danger": "#ef5350",

            "text_primary": "#2c3e50",
            "text_secondary": "#7f8c8d",
            "text_inverse": "#ffffff",

            "border": "#d0d7de",
            "border_light": "#e5e9f0",

            "shadow": "rgba(92,107,192,0.1)",

            "tab_bg": "#e5e9f0",
            "tab_selected": "#ffffff",

            "input_bg": "#ffffff",
            "input_border": "#d0d7de",

            "scrollbar": "#b0bec5",
            "scrollbar_hover": "#5c6bc0",
        },
        "effects": {
            "border_radius": "6px",
            "shadow_strength": "light",
            "blur_effects": False,
            "animations": True,
        }
    },
}


class ThemeManager:
    """主题管理器"""

    def __init__(self):
        self.settings = QSettings("ADBAssistant", "ADBAssistant")
        self.current_theme = self.settings.value("theme", "macos_light")
        self.custom_colors = {}

    def get_theme(self, theme_name: str = None) -> Dict:
        """获取主题配置"""
        if theme_name is None:
            theme_name = self.current_theme

        theme = THEMES.get(theme_name, THEMES["macos_light"]).copy()
        theme["name_key"] = theme_name

        # 合并自定义颜色
        if theme_name == "custom" and self.custom_colors:
            base = THEMES["macos_light"].copy()
            base["colors"].update(self.custom_colors)
            theme = base

        return theme

    def get_all_themes(self) -> Dict:
        """获取所有可用主题"""
        return THEMES

    def set_theme(self, theme_name: str):
        """设置当前主题"""
        if theme_name in THEMES:
            self.current_theme = theme_name
            self.settings.setValue("theme", theme_name)
        elif theme_name == "custom":
            self.current_theme = "custom"

    def save_custom_colors(self, colors: Dict):
        """保存自定义颜色"""
        self.custom_colors = colors
        self.current_theme = "custom"
        self.settings.setValue("custom_colors", colors)

    def generate_stylesheet(self, theme_name: str = None) -> str:
        """生成完整的 QSS 样式表"""
        theme = self.get_theme(theme_name)
        colors = theme["colors"]
        effects = theme["effects"]
        radius = effects.get("border_radius", "8px")

        # 动画时间
        anim_duration = "200ms" if effects.get("animations") else "0ms"

        # 使用普通字符串拼接避免 f-string 解析问题
        ss = """
        /* 全局样式 */
        QMainWindow, QWidget {
            background-color: %s;
            color: %s;
        }

        /* 标签 - 减少内边距 */
        QLabel {
            color: %s;
            background: transparent;
            padding: 2px 4px;
        }

        /* 按钮 - 固定高度防止文字被截 */
        QPushButton {
            background-color: %s;
            color: %s;
            border: none;
            padding: 6px 14px;
            border-radius: %s;
            font-weight: 500;
            font-size: 12px;
            min-height: 24px;
        }
        QPushButton:hover {
            background-color: %s;
        }
        QPushButton:pressed {
            background-color: %s;
        }
        QPushButton:disabled {
            background-color: %s;
            color: %s;
        }
        QPushButton#danger {
            background-color: %s;
        }
        QPushButton#danger:hover {
            background-color: #e63529;
        }
        QPushButton#warning {
            background-color: %s;
        }
        QPushButton#warning:hover {
            background-color: #e08e00;
        }

        /* 输入框 */
        QLineEdit, QTextEdit, QListWidget, QTreeWidget, QTableWidget {
            background-color: %s;
            color: %s;
            border: 1px solid %s;
            border-radius: %s;
            padding: 6px;
            font-size: 12px;
        }
        QLineEdit:focus, QTextEdit:focus {
            border: 2px solid %s;
        }
        QLineEdit {
            padding: 6px 8px;
        }

        /* 列表 */
        QListWidget::item {
            padding: 8px 10px;
            border-bottom: 1px solid %s;
            border-radius: 0;
        }
        QListWidget::item:selected {
            background-color: %s;
            color: %s;
        }
        QListWidget::item:hover:!selected {
            background-color: %s;
        }

        /* 树形控件 */
        QTreeWidget {
            background-color: %s;
            border: 1px solid %s;
            border-radius: %s;
        }
        QTreeWidget::item:selected {
            background-color: %s;
        }
        QTreeWidget::item:hover {
            background-color: %s;
        }

        /* Tab 组件 */
        QTabWidget::pane {
            border: 1px solid %s;
            background-color: %s;
            border-radius: %s;
            margin-top: -1px;
        }
        QTabBar::tab {
            background-color: %s;
            color: %s;
            padding: 6px 16px;
            margin-right: 2px;
            border-top-left-radius: %s;
            border-top-right-radius: %s;
            font-size: 12px;
            font-weight: 500;
            min-height: 20px;
        }
        QTabBar::tab:selected {
            background-color: %s;
            color: %s;
            font-weight: 700;
            border: 1px solid %s;
            border-bottom: none;
        }
        QTabBar::tab:hover:!selected {
            background-color: %s;
            color: %s;
        }

        /* 分组框 */
        QGroupBox {
            background-color: %s;
            border: 1px solid %s;
            border-radius: %s;
            margin-top: 10px;
            padding: 10px;
            padding-top: 14px;
            font-weight: 600;
            font-size: 12px;
        }
        QGroupBox::title {
            color: %s;
            subcontrol-origin: margin;
            left: 8px;
            padding: 0 6px;
            background-color: %s;
        }

        /* 滚动条 */
        QScrollBar:vertical {
            background: transparent;
            width: 12px;
            border-radius: 6px;
            margin: 2px;
        }
        QScrollBar::handle:vertical {
            background-color: %s;
            border-radius: 6px;
            min-height: 30px;
        }
        QScrollBar::handle:vertical:hover {
            background-color: %s;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px;
        }
        QScrollBar:horizontal {
            background: transparent;
            height: 12px;
            border-radius: 6px;
            margin: 2px;
        }
        QScrollBar::handle:horizontal {
            background-color: %s;
            border-radius: 6px;
            min-width: 30px;
        }
        QScrollBar::handle:horizontal:hover {
            background-color: %s;
        }
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
            width: 0px;
        }

        /* 菜单栏 */
        QMenuBar {
            background-color: %s;
            color: %s;
            border-bottom: 1px solid %s;
            padding: 4px;
        }
        QMenuBar::item:selected {
            background-color: %s;
            color: %s;
            border-radius: 4px;
        }
        QMenu {
            background-color: %s;
            color: %s;
            border: 1px solid %s;
            border-radius: %s;
            padding: 6px;
        }
        QMenu::item {
            padding: 8px 24px;
            border-radius: 4px;
        }
        QMenu::item:selected {
            background-color: %s;
            color: %s;
        }
        QMenu::separator {
            height: 1px;
            background-color: %s;
            margin: 6px 0;
        }

        /* 状态栏 */
        QStatusBar {
            background-color: %s;
            color: %s;
            border-top: none;
            padding: 6px 12px;
            font-weight: 500;
        }

        /* 工具栏 */
        QToolBar {
            background-color: %s;
            border: none;
            spacing: 8px;
            padding: 8px;
        }

        /* 下拉框 */
        QComboBox {
            background-color: %s;
            color: %s;
            border: 1px solid %s;
            border-radius: %s;
            padding: 8px 12px;
            font-size: 13px;
        }
        QComboBox:hover {
            border-color: %s;
        }
        QComboBox::drop-down {
            border: none;
            width: 24px;
        }
        QComboBox::down-arrow {
            image: none;
            border-left: 5px solid transparent;
            border-right: 5px solid transparent;
            border-top: 6px solid %s;
            margin-right: 8px;
        }
        QComboBox QAbstractItemView {
            background-color: %s;
            color: %s;
            border: 1px solid %s;
            selection-background-color: %s;
            selection-color: %s;
            padding: 6px;
        }

        /* 复选框 */
        QCheckBox {
            color: %s;
            spacing: 8px;
            font-size: 13px;
            padding: 4px 8px;
        }
        QCheckBox::indicator {
            width: 18px;
            height: 18px;
            border-radius: 4px;
            border: 2px solid %s;
            background-color: %s;
        }
        QCheckBox::indicator:checked {
            background-color: %s;
            border-color: %s;
        }
        QCheckBox:hover::indicator {
            border-color: %s;
        }

        /* 单选框 */
        QRadioButton {
            color: %s;
            spacing: 8px;
            font-size: 13px;
            padding: 4px 8px;
        }
        QRadioButton::indicator {
            width: 18px;
            height: 18px;
            border-radius: 9px;
            border: 2px solid %s;
            background-color: %s;
        }
        QRadioButton::indicator:checked {
            background-color: %s;
            border-color: %s;
        }

        /* 进度条 */
        QProgressBar {
            background-color: %s;
            color: %s;
            border: none;
            border-radius: %s;
            height: 8px;
            text-align: center;
        }
        QProgressBar::chunk {
            background-color: %s;
            border-radius: %s;
        }

        /* 工具提示 */
        QToolTip {
            background-color: %s;
            color: %s;
            border: none;
            border-radius: 4px;
            padding: 6px 10px;
            font-size: 12px;
        }

        /* 表头 */
        QHeaderView::section {
            background-color: %s;
            color: %s;
            padding: 10px;
            border: none;
            border-bottom: 2px solid %s;
            font-weight: 600;
        }

        /* 表格 */
        QTableWidget::item:selected {
            background-color: %s;
            color: %s;
        }

        /* 工具栏按钮 */
        QToolButton {
            background-color: transparent;
            border: none;
            border-radius: %s;
            padding: 8px;
        }
        QToolButton:hover {
            background-color: %s;
        }

        /* 滑块 */
        QSlider::groove:horizontal {
            height: 4px;
            background-color: %s;
            border-radius: 2px;
        }
        QSlider::handle:horizontal {
            width: 16px;
            background-color: %s;
            border-radius: 8px;
            margin: -6px 0;
        }
        """ % (
            # 按顺序填入所有颜色值
            colors['window_bg'], colors['text_primary'],  # QMainWindow
            colors['text_primary'],  # QLabel
            colors['primary'], colors['text_inverse'], radius,  # QPushButton
            colors['primary_hover'], colors['primary_hover'],  # QPushButton hover/pressed
            colors['border'], colors['text_secondary'],  # QPushButton disabled
            colors['danger'],  # QPushButton#danger
            colors['warning'],  # QPushButton#warning
            colors['input_bg'], colors['text_primary'], colors['input_border'], radius,  # 输入框
            colors['primary'],  # 输入框聚焦
            colors['border_light'],  # 列表项边框
            colors['primary_light'], colors['primary'], colors['border_light'],  # 列表选中/悬停
            colors['widget_bg'], colors['border'], radius,  # QTreeWidget
            colors['primary_light'], colors['border_light'],  # QTreeWidget 选中/悬停
            colors['border'], colors['widget_bg'], radius,  # QTabWidget
            colors['tab_bg'], colors['text_secondary'], radius, radius,  # QTabBar
            colors['tab_selected'], colors['primary'], colors['border'],  # QTabBar 选中
            colors['tab_selected'], colors['text_primary'],  # QTabBar 悬停
            colors['widget_bg'], colors['border_light'], radius,  # QGroupBox
            colors['primary'], colors['widget_bg'],  # QGroupBox 标题
            colors['scrollbar'], colors['scrollbar_hover'],  # 滚动条
            colors['scrollbar'], colors['scrollbar_hover'],  # 滚动条横向
            colors['sidebar_bg'], colors['text_primary'], colors['border'],  # QMenuBar
            colors['primary_light'], colors['primary'],  # QMenuBar 项
            colors['widget_bg'], colors['text_primary'], colors['border'], radius,  # QMenu
            colors['primary_light'], colors['primary'],  # QMenu 项
            colors['border_light'],  # QMenu 分隔线
            colors['primary'], colors['text_inverse'],  # QStatusBar
            colors['sidebar_bg'],  # QToolBar
            colors['input_bg'], colors['text_primary'], colors['border'], radius,  # QComboBox
            colors['primary'],  # QComboBox hover
            colors['text_secondary'],  # QComboBox 下拉箭头
            colors['widget_bg'], colors['text_primary'], colors['border'],
            colors['primary_light'], colors['primary'],  # QComboBox 下拉视图
            colors['text_primary'],  # QCheckBox
            colors['border'], colors['input_bg'], colors['primary'], colors['primary'],  # QCheckBox 指示器
            colors['primary'],  # QCheckBox 悬停
            colors['text_primary'],  # QRadioButton
            colors['border'], colors['input_bg'], colors['primary'], colors['primary'],  # QRadioButton 指示器
            colors['border_light'], colors['text_primary'], radius,  # QProgressBar
            colors['primary'], radius,  # QProgressBar chunk
            colors['text_primary'], colors['text_inverse'],  # QToolTip
            colors['sidebar_bg'], colors['text_primary'], colors['primary'],  # QHeaderView
            colors['primary_light'], colors['primary'],  # QTableWidget
            radius, colors['border_light'],  # QToolButton
            colors['border'],  # QSlider groove
            colors['primary'],  # QSlider handle
        )

        return ss

    def get_color(self, key: str, theme_name: str = None) -> str:
        """获取主题颜色"""
        theme = self.get_theme(theme_name)
        return theme["colors"].get(key, "#000000")


# 全局实例
_theme_manager: Optional[ThemeManager] = None


def get_theme_manager() -> ThemeManager:
    """获取全局主题管理器"""
    global _theme_manager
    if _theme_manager is None:
        _theme_manager = ThemeManager()
    return _theme_manager


if __name__ == "__main__":
    tm = ThemeManager()
    print("可用主题:")
    for key, theme in tm.get_all_themes().items():
        print(f"  {key}: {theme['name']} - {theme['description']}")

    print("\n生成 macOS Light 样式表长度:", len(tm.generate_stylesheet("macos_light")))
