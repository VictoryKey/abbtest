# ADB Assistant - 快速开始指南

## 🚀 只需3步即可开始

### 第1步：打开终端
```bash
cd ~/Desktop/adb_assistant
```

### 第2步：运行启动器
```bash
python launch.py
```

### 第3步：选择界面
启动器会显示一个菜单，请根据你的需求选择：

```
🖥️  选择启动界面:
  1. PyQt5 桌面版 (推荐) - 原生桌面应用
  2. Web 版 (浏览器访问) - 在浏览器中打开
  3. CLI 终端版 - 纯命令行界面
  4. 简单终端模式 - 基础ADB命令
  
🔧 工具:
  5. 安装所有依赖
  6. 显示系统信息
  0. 退出
```

## 📋 详细步骤

### 选项1：PyQt5桌面版 (推荐)
如果选择选项1，但PyQt5未安装，启动器会询问是否安装：
```
是否立即安装? (y/N):
```
输入 `y` 并按Enter，等待安装完成即可。

### 选项2：Web版
如果选择选项2，但Flask未安装，启动器会询问是否安装：
```
是否立即安装? (y/N):
```
输入 `y` 并按Enter，等待安装完成。

安装完成后，会自动打开浏览器访问：
```
http://localhost:5000
```

### 选项5：一键安装所有依赖
如果你想一次性安装所有依赖，可以选择选项5：
```
📦 安装所有依赖
将安装:
  - Flask (Web界面)
  - PyQt5 (桌面界面)
  - 其他依赖
```

## 🔧 系统要求

### 必需
- Python 3.8+
- ADB命令行工具 (Android Debug Bridge)

### 可选依赖
- **PyQt5**: 用于桌面界面
- **Flask**: 用于Web界面

### 安装ADB (如果未安装)

#### macOS
```bash
brew install android-platform-tools
```

#### Linux (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install adb
```

#### Windows
1. 下载 [Android SDK Platform Tools](https://developer.android.com/studio/releases/platform-tools)
2. 解压到某个目录
3. 将该目录添加到系统PATH

## 🚨 故障排除

### 1. "ADB未找到"
程序会检测ADB状态并给出提示。你可以：
- 安装ADB（见上文）
- 或继续使用程序（部分功能需要ADB）

### 2. "依赖安装失败"
尝试使用国内镜像：
```bash
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements_all.txt
```

### 3. "界面无法启动"
尝试其他界面：
- 如果PyQt5有问题，使用Web版
- 如果Web版有问题，使用CLI版
- CLI版应该总是可用的

### 4. 运行诊断
```bash
python diagnose.py
```
获取详细的系统兼容性报告。

## 📱 连接设备

### USB连接
1. 在Android设备上启用"开发者选项"
   - 设置 > 关于手机 > 连续点击"版本号"7次
2. 启用"USB调试"
   - 设置 > 开发者选项 > USB调试
3. 用USB线连接电脑
4. 在设备上点击"允许USB调试"

### 无线连接
1. 确保设备和电脑在同一WiFi网络
2. 在设备上启用"无线调试"
3. 使用程序的无线连接功能

## 🎯 功能概览

### 已实现功能
- ✅ 设备扫描与连接
- ✅ 文件管理（上传、下载、删除）
- ✅ Shell命令执行
- ✅ 自动提权工具
- ✅ 屏幕截图
- ✅ 应用安装/卸载
- ✅ 多种界面选择

### 界面对比
| 特性 | PyQt5桌面版 | Web版 | CLI版 |
|------|------------|-------|-------|
| 安装难度 | 中等 | 简单 | 简单 |
| 兼容性 | 优秀 | 优秀 | 优秀 |
| 响应速度 | 快 | 中等 | 快 |
| 学习曲线 | 简单 | 简单 | 中等 |
| 推荐度 | ★★★★★ | ★★★★☆ | ★★★☆☆ |

## 📞 获取帮助

1. **查看详细文档**：
   ```bash
   cat README.md
   ```

2. **运行测试**：
   ```bash
   python test_simple.py
   ```

3. **常见问题**：查看README.md的"故障排除"部分

## 🎉 开始使用吧！

现在你已经准备好了一切，只需：
```bash
cd ~/Desktop/adb_assistant
python launch.py
```

选择你喜欢的界面，开始调试Android设备！

---

**提示**: 如果遇到任何问题，请先运行 `python diagnose.py` 获取系统信息。
