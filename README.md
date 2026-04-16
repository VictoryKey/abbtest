# ADB Assistant - Android调试工具

> 一个功能完整的ADB图形界面工具，支持设备连接、文件管理、自动提权等功能。

## 🚀 快速开始

### 1. 确保已安装ADB
```bash
# macOS
brew install android-platform-tools

# Ubuntu/Debian
sudo apt install adb

# Windows
# 下载 Android SDK Platform Tools
```

### 2. 启动ADB Assistant
```bash
cd ~/Desktop/adb_assistant
python launch.py
```

### 3. 选择界面
程序提供多种界面选择：
- **PyQt5桌面版** (推荐，兼容性好)
- **Web版** (浏览器访问)
- **CLI终端版** (命令行)
- **简单终端模式** (基础ADB命令)

### 4. 首次启动
首次启动会自动安装所需依赖，或提示安装：
```bash
# 手动安装所有依赖
pip install -r requirements_all.txt
```

## 📱 功能特性

### 🔗 设备连接
- 自动扫描USB设备
- 无线连接 (WiFi ADB)
- 多设备管理
- 设备状态监控

### 📁 文件管理
- 图形化文件浏览器
- 拖拽式上传下载
- 文件/目录操作 (新建、删除、重命名)
- 权限查看

### 🚀 自动提权
- 智能Root权限获取
- 多种提权方法自动尝试
- 临时挂载系统分区
- 安全权限验证

### 💻 Shell工具
- 交互式命令行
- 常用命令快捷执行
- 实时命令输出
- 命令历史记录

### 🔧 实用工具
- 屏幕截图
- 应用安装/卸载
- 日志查看
- 系统信息查看
- 设备重启

## 🖥️ 界面选择

### 1. PyQt5桌面版 (推荐)
```bash
python qt_ui.py
```
**特点：**
- 原生桌面应用体验
- macOS兼容性好
- 响应速度快
- 离线使用

### 2. Web版 (Flask)
```bash
python web_ui.py
```
访问: http://localhost:5000

**特点：**
- 跨平台浏览器访问
- 现代Web界面
- 实时通信
- 移动设备友好

### 3. CLI终端版
```bash
python cli_interface.py
```
**特点：**
- 纯命令行操作
- 适合远程SSH
- 脚本集成友好
- 资源占用低

### 4. 简单终端模式
```bash
# 通过启动器选择
```
**特点：**
- 直接ADB命令
- 无需学习新界面
- 快速操作

## 🛠️ 项目结构
```
adb_assistant/
├── core/                    # 核心模块
│   ├── adb_manager.py      # ADB设备管理
│   ├── file_manager.py     # 文件操作
│   └── privilege_escalation.py  # 提权工具
├── qt_ui.py                # PyQt5桌面界面
├── web_ui.py               # Flask Web界面
├── cli_interface.py        # CLI命令行界面
├── launch.py               # 统一启动器
├── diagnose.py             # 系统诊断工具
├── run.py                  # 原Tkinter界面 (macOS 10.12可能不支持)
├── requirements_*.txt      # 依赖文件
└── README.md               # 本文件
```

## 📦 依赖管理

### 按需安装
```bash
# PyQt5桌面版
pip install -r requirements_qt.txt

# Web版
pip install -r requirements_web.txt

# 所有依赖
pip install -r requirements_all.txt
```

### 依赖文件内容
- **requirements_qt.txt**: `PyQt5>=5.15.0`
- **requirements_web.txt**: `Flask>=2.0.0, flask-cors>=3.0.0`
- **requirements_all.txt**: 包含全部依赖

## 🚨 注意事项

### 1. 系统兼容性
- **PyQt5**: macOS 10.12+ ✅ (推荐)
- **Tkinter**: macOS 10.12 ❌ (不支持)
- **Web版**: 所有系统 ✅

### 2. ADB配置
1. 确保设备已开启USB调试
2. 首次连接需在设备上授权
3. 无线连接需要设备与电脑在同一网络

### 3. 权限提示
- 提权操作需要设备已解锁Bootloader
- 某些操作需要Root权限
- 文件操作注意权限限制

## 🔧 故障排除

### 常见问题

#### 1. "ADB未找到"
```bash
# 检查ADB安装
which adb

# 添加ADB到PATH
export PATH="$PATH:$HOME/Library/Android/sdk/platform-tools"
```

#### 2. "无法连接设备"
- 检查USB线缆
- 确认USB调试已开启
- 设备上点击"允许USB调试"

#### 3. "界面启动失败"
```bash
# 运行诊断脚本
python diagnose.py

# 尝试其他界面
python launch.py  # 选择不同界面
```

#### 4. "依赖安装失败"
```bash
# 使用国内镜像
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements_qt.txt

# 或使用conda
conda install pyqt
```

### 诊断工具
```bash
python diagnose.py
```
提供详细的系统兼容性报告。

## 📄 许可证
MIT License - 自由使用、修改、分发

## 🤝 贡献
欢迎提交Issue和Pull Request！

## 📞 支持
如有问题，请：
1. 运行 `python diagnose.py` 获取系统信息
2. 查看本README的故障排除部分
3. 提交Issue时附上诊断信息

## 🎯 开发计划
- [ ] 应用管理界面
- [ ] 脚本录制/回放
- [ ] 批量文件操作
- [ ] 主题自定义
- [ ] 多语言支持

---

**提示**: 如果遇到macOS兼容性问题，请优先使用 **PyQt5桌面版** 或 **Web版**。
