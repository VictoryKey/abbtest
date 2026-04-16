#!/usr/bin/env python3
"""
ADB Assistant Web 界面
使用 Flask + HTML5，兼容所有 macOS 版本
"""

import sys
import json
import threading
import webbrowser
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

try:
    from flask import Flask, render_template, jsonify, request
    from flask_socketio import SocketIO
    FLASK_AVAILABLE = True
except ImportError:
    FLASK_AVAILABLE = False

from core.adb_manager import ADBManager
from core.file_manager import FileManager
from core.privilege_escalation import PrivilegeEscalator


class ADBWebUI:
    """ADB Web界面服务器"""
    
    def __init__(self, host='127.0.0.1', port=5000):
        self.host = host
        self.port = port
        self.adb = ADBManager()
        self.file_mgr = FileManager(self.adb)
        self.escalator = PrivilegeEscalator(self.adb)
        
        if FLASK_AVAILABLE:
            self.app = Flask(__name__)
            self.app.config['SECRET_KEY'] = 'adb_assistant_secret'
            self.socketio = SocketIO(self.app)
            self.setup_routes()
        else:
            print("❌ Flask未安装，请运行: pip install flask flask-socketio")
            sys.exit(1)
    
    def setup_routes(self):
        """设置Flask路由"""
        
        @self.app.route('/')
        def index():
            """主页面"""
            return render_template('index.html')
        
        @self.app.route('/api/devices', methods=['GET'])
        def get_devices():
            """获取设备列表"""
            devices = self.adb.get_devices()
            return jsonify({"success": True, "devices": devices})
        
        @self.app.route('/api/device/connect', methods=['POST'])
        def connect_device():
            """连接设备"""
            data = request.json
            device_id = data.get('device_id')
            
            if device_id:
                self.adb.current_device = device_id
                return jsonify({"success": True, "message": f"已连接设备: {device_id}"})
            return jsonify({"success": False, "message": "未提供设备ID"})
        
        @self.app.route('/api/device/disconnect', methods=['POST'])
        def disconnect_device():
            """断开设备"""
            self.adb.current_device = None
            return jsonify({"success": True, "message": "已断开设备"})
        
        @self.app.route('/api/wireless/connect', methods=['POST'])
        def connect_wireless():
            """无线连接"""
            data = request.json
            ip = data.get('ip')
            port = data.get('port', 5555)
            
            if ip:
                result = self.adb.connect_wireless(ip, port)
                return jsonify(result)
            return jsonify({"success": False, "message": "未提供IP地址"})
        
        @self.app.route('/api/files/list', methods=['GET'])
        def list_files():
            """列出文件"""
            path = request.args.get('path', '/sdcard/')
            show_hidden = request.args.get('show_hidden', 'false').lower() == 'true'
            
            files = self.file_mgr.list_files(path, show_hidden)
            return jsonify({"success": True, "path": path, "files": files})
        
        @self.app.route('/api/files/pull', methods=['POST'])
        def pull_file():
            """拉取文件"""
            data = request.json
            remote_path = data.get('remote_path')
            local_path = data.get('local_path')
            use_root = data.get('use_root', True)
            
            if remote_path:
                result = self.file_mgr.pull_file(remote_path, local_path, use_root)
                return jsonify(result)
            return jsonify({"success": False, "message": "未提供远程文件路径"})
        
        @self.app.route('/api/files/push', methods=['POST'])
        def push_file():
            """推送文件"""
            # 注意：Web界面上传文件需要不同的处理方式
            data = request.json
            local_path = data.get('local_path')
            remote_path = data.get('remote_path')
            use_root = data.get('use_root', True)
            
            if local_path and remote_path:
                result = self.file_mgr.push_file(local_path, remote_path, use_root)
                return jsonify(result)
            return jsonify({"success": False, "message": "未提供完整路径"})
        
        @self.app.route('/api/privilege/escalate', methods=['POST'])
        def escalate_privilege():
            """提权操作"""
            data = request.json
            method = data.get('method', 'auto')
            target = data.get('target', 'general')
            
            result = self.escalator.auto_escalate(target)
            return jsonify(result)
        
        @self.app.route('/api/command/execute', methods=['POST'])
        def execute_command():
            """执行命令"""
            data = request.json
            command = data.get('command')
            shell = data.get('shell', True)
            
            if command:
                result = self.adb.execute_command(command, shell=shell)
                return jsonify(result)
            return jsonify({"success": False, "message": "未提供命令"})
        
        @self.app.route('/api/screenshot', methods=['POST'])
        def take_screenshot():
            """截取屏幕"""
            save_path = request.json.get('save_path')
            result = self.adb.take_screenshot(save_path)
            return jsonify(result)
        
        @self.app.route('/api/device/info', methods=['GET'])
        def get_device_info():
            """获取设备信息"""
            device_id = request.args.get('device_id')
            info = self.adb.get_device_info(device_id)
            return jsonify(info)
        
        @self.app.route('/api/root/check', methods=['GET'])
        def check_root():
            """检查root权限"""
            device_id = request.args.get('device_id')
            result = self.adb.check_root_access(device_id)
            return jsonify(result)
    
    def run(self):
        """启动Web服务器"""
        print("=" * 50)
        print("   ADB Assistant Web 界面")
        print("=" * 50)
        print(f"\n🌐 服务器地址: http://{self.host}:{self.port}")
        print("📱 请在浏览器中打开以上地址")
        print("\n🔄 启动中...")
        
        # 自动打开浏览器
        def open_browser():
            import time
            time.sleep(1)
            webbrowser.open(f"http://{self.host}:{self.port}")
        
        threading.Thread(target=open_browser, daemon=True).start()
        
        # 启动Flask服务器
        try:
            self.socketio.run(self.app, host=self.host, port=self.port, debug=False)
        except KeyboardInterrupt:
            print("\n👋 服务器已停止")
        except Exception as e:
            print(f"❌ 服务器启动失败: {e}")
            import traceback
            traceback.print_exc()


def check_flask_dependencies():
    """检查Flask依赖"""
    try:
        import flask
        import flask_socketio
        return True
    except ImportError:
        return False


def main():
    """主函数"""
    print("🔧 ADB Assistant Web 界面")
    print("\n正在检查依赖...")
    
    if not check_flask_dependencies():
        print("\n❌ 缺少Flask依赖")
        print("\n请安装依赖:")
        print("  pip install flask flask-socketio")
        print("\n或使用以下命令一键安装:")
        print("  pip install -r requirements_web.txt")
        
        # 创建web专用requirements文件
        web_req = Path(__file__).parent / "requirements_web.txt"
        with open(web_req, 'w') as f:
            f.write("flask>=2.0.0\nflask-socketio>=5.0.0\n")
        
        print(f"\n已创建 requirements_web.txt")
        response = input("\n是否立即安装? (y/N): ").strip().lower()
        if response == 'y':
            import subprocess
            subprocess.run([sys.executable, "-m", "pip", "install", "--break-system-packages", "-r", str(web_req)])
    
    # 创建HTML模板目录
    templates_dir = Path(__file__).parent / "templates"
    templates_dir.mkdir(exist_ok=True)
    
    # 创建HTML模板文件
    create_html_template(templates_dir / "index.html")
    
    # 启动Web服务器
    ui = ADBWebUI()
    ui.run()


def create_html_template(file_path):
    """创建HTML模板"""
    html_content = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ADB Assistant - Web界面</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            color: #333;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }
        
        header {
            background: rgba(255, 255, 255, 0.9);
            border-radius: 15px;
            padding: 25px;
            margin-bottom: 20px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.1);
            text-align: center;
        }
        
        h1 {
            color: #2c3e50;
            margin-bottom: 10px;
            font-size: 2.2em;
        }
        
        .subtitle {
            color: #7f8c8d;
            font-size: 1.1em;
            margin-bottom: 20px;
        }
        
        .status-bar {
            display: flex;
            gap: 15px;
            justify-content: center;
            flex-wrap: wrap;
            margin-top: 15px;
        }
        
        .status-item {
            background: #f8f9fa;
            padding: 10px 20px;
            border-radius: 10px;
            font-weight: 500;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        
        .status-item.success {
            color: #27ae60;
            background: #d5f4e6;
        }
        
        .status-item.error {
            color: #e74c3c;
            background: #fadbd8;
        }
        
        .status-item.warning {
            color: #f39c12;
            background: #fef5e7;
        }
        
        .main-content {
            display: grid;
            grid-template-columns: 300px 1fr;
            gap: 20px;
        }
        
        .sidebar {
            background: rgba(255, 255, 255, 0.9);
            border-radius: 15px;
            padding: 20px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.1);
        }
        
        .content-area {
            background: rgba(255, 255, 255, 0.9);
            border-radius: 15px;
            padding: 20px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.1);
        }
        
        .panel {
            margin-bottom: 25px;
        }
        
        .panel-title {
            font-size: 1.3em;
            color: #2c3e50;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 2px solid #eee;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .device-list {
            list-style: none;
            margin-bottom: 20px;
        }
        
        .device-item {
            padding: 15px;
            background: #f8f9fa;
            border-radius: 10px;
            margin-bottom: 10px;
            cursor: pointer;
            transition: all 0.3s ease;
            border: 2px solid transparent;
        }
        
        .device-item:hover {
            background: #e8f4fc;
            transform: translateY(-2px);
        }
        
        .device-item.selected {
            background: #d4edda;
            border-color: #28a745;
        }
        
        .device-id {
            font-family: monospace;
            font-weight: bold;
            color: #2c3e50;
        }
        
        .device-status {
            font-size: 0.9em;
            color: #6c757d;
            margin-top: 5px;
        }
        
        .btn {
            display: inline-block;
            padding: 12px 24px;
            background: #3498db;
            color: white;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 1em;
            font-weight: 500;
            transition: all 0.3s ease;
            text-decoration: none;
            text-align: center;
        }
        
        .btn:hover {
            background: #2980b9;
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(52, 152, 219, 0.3);
        }
        
        .btn-success {
            background: #27ae60;
        }
        
        .btn-success:hover {
            background: #219653;
            box-shadow: 0 5px 15px rgba(39, 174, 96, 0.3);
        }
        
        .btn-danger {
            background: #e74c3c;
        }
        
        .btn-danger:hover {
            background: #c0392b;
            box-shadow: 0 5px 15px rgba(231, 76, 60, 0.3);
        }
        
        .btn-warning {
            background: #f39c12;
        }
        
        .btn-warning:hover {
            background: #d68910;
            box-shadow: 0 5px 15px rgba(243, 156, 18, 0.3);
        }
        
        .btn-block {
            display: block;
            width: 100%;
            margin-bottom: 10px;
        }
        
        .form-group {
            margin-bottom: 15px;
        }
        
        .form-label {
            display: block;
            margin-bottom: 5px;
            color: #495057;
            font-weight: 500;
        }
        
        .form-control {
            width: 100%;
            padding: 10px;
            border: 2px solid #ddd;
            border-radius: 8px;
            font-size: 1em;
            transition: border-color 0.3s ease;
        }
        
        .form-control:focus {
            outline: none;
            border-color: #3498db;
        }
        
        .tab-container {
            margin-top: 20px;
        }
        
        .tab-buttons {
            display: flex;
            gap: 5px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }
        
        .tab-btn {
            padding: 12px 24px;
            background: #f8f9fa;
            border: none;
            border-radius: 8px 8px 0 0;
            cursor: pointer;
            font-weight: 500;
            color: #6c757d;
            transition: all 0.3s ease;
        }
        
        .tab-btn:hover {
            background: #e9ecef;
            color: #495057;
        }
        
        .tab-btn.active {
            background: white;
            color: #3498db;
            border-bottom: 3px solid #3498db;
        }
        
        .tab-content {
            display: none;
            animation: fadeIn 0.3s ease;
        }
        
        .tab-content.active {
            display: block;
        }
        
        .file-list {
            max-height: 500px;
            overflow-y: auto;
            border: 2px solid #eee;
            border-radius: 8px;
            padding: 10px;
        }
        
        .file-item {
            padding: 12px;
            border-bottom: 1px solid #eee;
            display: flex;
            align-items: center;
            gap: 15px;
            transition: background 0.2s ease;
        }
        
        .file-item:hover {
            background: #f8f9fa;
        }
        
        .file-icon {
            font-size: 1.5em;
            width: 30px;
            text-align: center;
        }
        
        .file-name {
            flex: 1;
            font-weight: 500;
        }
        
        .file-size {
            color: #6c757d;
            font-size: 0.9em;
            min-width: 80px;
            text-align: right;
        }
        
        .file-permissions {
            font-family: monospace;
            color: #e74c3c;
            min-width: 100px;
        }
        
        .command-input {
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
        }
        
        .command-input input {
            flex: 1;
            padding: 12px;
            border: 2px solid #ddd;
            border-radius: 8px;
            font-family: monospace;
        }
        
        .output-area {
            background: #2c3e50;
            color: #ecf0f1;
            padding: 15px;
            border-radius: 8px;
            font-family: monospace;
            white-space: pre-wrap;
            max-height: 400px;
            overflow-y: auto;
            font-size: 0.9em;
        }
        
        .log-line {
            margin-bottom: 5px;
            padding: 5px;
            border-left: 3px solid transparent;
        }
        
        .log-line.info {
            border-left-color: #3498db;
        }
        
        .log-line.success {
            border-left-color: #27ae60;
        }
        
        .log-line.error {
            border-left-color: #e74c3c;
        }
        
        .log-line.warning {
            border-left-color: #f39c12;
        }
        
        .loading {
            display: inline-block;
            width: 20px;
            height: 20px;
            border: 3px solid #f3f3f3;
            border-top: 3px solid #3498db;
            border-radius: 50%;
            animation: spin 1s linear infinite;
        }
        
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        @media (max-width: 768px) {
            .main-content {
                grid-template-columns: 1fr;
            }
            
            .tab-buttons {
                overflow-x: auto;
                flex-wrap: nowrap;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>📱 ADB Assistant</h1>
            <p class="subtitle">Android调试工具 - Web界面</p>
            <div class="status-bar">
                <div id="status-adb" class="status-item">🔍 检查ADB...</div>
                <div id="status-device" class="status-item warning">📱 未连接设备</div>
                <div id="status-root" class="status-item">🔐 检查权限...</div>
            </div>
        </header>
        
        <div class="main-content">
            <div class="sidebar">
                <div class="panel">
                    <h3 class="panel-title">🔗 设备连接</h3>
                    <div id="device-list" class="device-list">
                        <!-- 设备列表将通过JS动态加载 -->
                        <div class="device-item">
                            <div class="loading"></div> 扫描设备中...
                        </div>
                    </div>
                    
                    <button id="btn-scan" class="btn btn-block">🔄 扫描设备</button>
                    <button id="btn-disconnect" class="btn btn-block btn-danger">❌ 断开连接</button>
                </div>
                
                <div class="panel">
                    <h3 class="panel-title">📡 无线连接</h3>
                    <div class="form-group">
                        <label class="form-label">IP地址</label>
                        <input type="text" id="input-ip" class="form-control" placeholder="192.168.1.100" value="192.168.1.">
                    </div>
                    <div class="form-group">
                        <label class="form-label">端口</label>
                        <input type="number" id="input-port" class="form-control" placeholder="5555" value="5555">
                    </div>
                    <button id="btn-wireless" class="btn btn-block btn-success">📶 无线连接</button>
                </div>
                
                <div class="panel">
                    <h3 class="panel-title">🚀 快速操作</h3>
                    <button id="btn-screenshot" class="btn btn-block">📸 屏幕截图</button>
                    <button id="btn-root" class="btn btn-block btn-warning">🔓 尝试提权</button>
                    <button id="btn-reboot" class="btn btn-block">🔄 重启设备</button>
                </div>
            </div>
            
            <div class="content-area">
                <div class="tab-container">
                    <div class="tab-buttons">
                        <button class="tab-btn active" data-tab="files">📁 文件管理</button>
                        <button class="tab-btn" data-tab="shell">💻 Shell命令</button>
                        <button class="tab-btn" data-tab="apps">📦 应用管理</button>
                        <button class="tab-btn" data-tab="logs">📝 系统日志</button>
                        <button class="tab-btn" data-tab="privilege">🚀 提权工具</button>
                    </div>
                    
                    <div id="tab-files" class="tab-content active">
                        <div class="panel">
                            <h3 class="panel-title">📂 文件浏览器</h3>
                            <div class="form-group">
                                <div style="display: flex; gap: 10px;">
                                    <input type="text" id="file-path" class="form-control" value="/sdcard/" placeholder="输入路径...">
                                    <button id="btn-go-path" class="btn">跳转</button>
                                    <button id="btn-refresh-files" class="btn">刷新</button>
                                </div>
                            </div>
                            <div id="file-list" class="file-list">
                                <!-- 文件列表将通过JS动态加载 -->
                                <div class="file-item">
                                    <div class="loading"></div> 加载文件列表...
                                </div>
                            </div>
                            <div style="margin-top: 15px; display: flex; gap: 10px;">
                                <button id="btn-pull-file" class="btn btn-success">📥 拉取文件</button>
                                <button id="btn-push-file" class="btn">📤 推送文件</button>
                                <button id="btn-delete-file" class="btn btn-danger">🗑️ 删除</button>
                            </div>
                        </div>
                    </div>
                    
                    <div id="tab-shell" class="tab-content">
                        <div class="panel">
                            <h3 class="panel-title">💻 ADB Shell</h3>
                            <div class="form-group">
                                <div class="command-input">
                                    <input type="text" id="input-command" class="form-control" placeholder="输入ADB命令..." value="ls -la /sdcard/">
                                    <button id="btn-execute" class="btn btn-success">执行</button>
                                </div>
                            </div>
                            <div id="command-output" class="output-area">
                                # 命令输出将显示在这里
                                # 连接设备后即可开始使用
                            </div>
                        </div>
                    </div>
                    
                    <div id="tab-apps" class="tab-content">
                        <div class="panel">
                            <h3 class="panel-title">📦 应用管理</h3>
                            <div id="app-list">
                                <p>应用管理功能开发中...</p>
                                <p>请先连接设备</p>
                            </div>
                        </div>
                    </div>
                    
                    <div id="tab-logs" class="tab-content">
                        <div class="panel">
                            <h3 class="panel-title">📝 系统日志 (logcat)</h3>
                            <div id="logcat-output" class="output-area">
                                # 系统日志输出
                                # 点击开始按钮开始捕获日志
                            </div>
                            <div style="margin-top: 15px; display: flex; gap: 10px;">
                                <button id="btn-start-log" class="btn btn-success">▶️ 开始日志</button>
                                <button id="btn-stop-log" class="btn btn-danger">⏹️ 停止日志</button>
                                <button id="btn-clear-log" class="btn">🧹 清空日志</button>
                            </div>
                        </div>
                    </div>
                    
                    <div id="tab-privilege" class="tab-content">
                        <div class="panel">
                            <h3 class="panel-title">🚀 提权工具</h3>
                            <div class="form-group">
                                <label class="form-label">提权方法</label>
                                <select id="select-priv-method" class="form-control">
                                    <option value="auto">自动尝试所有方法</option>
                                    <option value="adb_root">adb root</option>
                                    <option value="su_cmd">su 命令</option>
                                    <option value="temp_root">临时root</option>
                                    <option value="remount">重新挂载分区</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label class="form-label">提权目标</label>
                                <select id="select-priv-target" class="form-control">
                                    <option value="general">通用提权</option>
                                    <option value="file_access">文件访问权限</option>
                                    <option value="system_partition">系统分区访问</option>
                                </select>
                            </div>
                            <button id="btn-escalate" class="btn btn-warning btn-block">🚀 开始提权</button>
                            <div id="privilege-result" class="output-area" style="margin-top: 15px; min-height: 200px;">
                                # 提权结果将显示在这里
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        // 全局状态
        let currentDevice = null;
        let currentPath = '/sdcard/';
        let logStream = null;
        
        // 更新状态显示
        function updateStatus(elementId, text, type = '') {
            const element = document.getElementById(elementId);
            element.textContent = text;
            element.className = 'status-item ' + type;
        }
        
        // API调用函数
        async function apiCall(endpoint, method = 'GET', data = null) {
            const options = {
                method: method,
                headers: {
                    'Content-Type': 'application/json'
                }
            };
            
            if (data && (method === 'POST' || method === 'PUT')) {
                options.body = JSON.stringify(data);
            }
            
            try {
                const response = await fetch(`/api${endpoint}`, options);
                return await response.json();
            } catch (error) {
                console.error('API调用失败:', error);
                return { success: false, message: '网络请求失败: ' + error.message };
            }
        }
        
        // 检查ADB状态
        async function checkADBStatus() {
            updateStatus('status-adb', '🔍 检查ADB状态...');
            
            // 简单测试ADB
            const result = await apiCall('/devices');
            if (result.success) {
                updateStatus('status-adb', '✅ ADB可用', 'success');
                return true;
            } else {
                updateStatus('status-adb', '❌ ADB不可用', 'error');
                return false;
            }
        }
        
        // 加载设备列表
        async function loadDevices() {
            const deviceList = document.getElementById('device-list');
            deviceList.innerHTML = '<div class="device-item"><div class="loading"></div> 扫描设备中...</div>';
            
            const result = await apiCall('/devices');
            
            if (result.success && result.devices && result.devices.length > 0) {
                deviceList.innerHTML = '';
                
                result.devices.forEach(device => {
                    const deviceDiv = document.createElement('div');
                    deviceDiv.className = 'device-item';
                    deviceDiv.innerHTML = `
                        <div>
                            <div class="device-id">${device.id}</div>
                            <div class="device-status">${device.type} - ${device.status}</div>
                        </div>
                    `;
                    
                    deviceDiv.onclick = () => selectDevice(device.id);
                    deviceList.appendChild(deviceDiv);
                });
                
                updateStatus('status-device', `📱 找到 ${result.devices.length} 个设备`, 'success');
            } else {
                deviceList.innerHTML = '<div class="device-item">❌ 未找到设备</div>';
                updateStatus('status-device', '📱 未连接设备', 'warning');
            }
        }
        
        // 选择设备
        async function selectDevice(deviceId) {
            currentDevice = deviceId;
            
            // 高亮选中的设备
            document.querySelectorAll('.device-item').forEach(item => {
                item.classList.remove('selected');
            });
            event.target.closest('.device-item').classList.add('selected');
            
            // 连接设备
            const result = await apiCall('/device/connect', 'POST', { device_id: deviceId });
            
            if (result.success) {
                updateStatus('status-device', `📱 已连接: ${deviceId}`, 'success');
                
                // 检查root权限
                await checkRootPermission();
                
                // 加载文件列表
                await loadFiles();
            } else {
                alert('连接失败: ' + result.message);
            }
        }
        
        // 检查root权限
        async function checkRootPermission() {
            updateStatus('status-root', '🔐 检查权限...');
            
            const result = await apiCall('/root/check');
            
            if (result.success && result.is_root) {
                updateStatus('status-root', `✅ Root权限: ${result.method}`, 'success');
            } else {
                updateStatus('status-root', '⚠️ 无Root权限', 'warning');
            }
        }
        
        // 无线连接
        async function connectWireless() {
            const ip = document.getElementById('input-ip').value.trim();
            const port = document.getElementById('input-port').value.trim();
            
            if (!ip) {
                alert('请输入IP地址');
                return;
            }
            
            updateStatus('status-device', `📡 正在连接 ${ip}:${port}...`);
            
            const result = await apiCall('/wireless/connect', 'POST', { ip, port });
            
            if (result.success) {
                alert('无线连接成功: ' + result.message);
                await loadDevices();
            } else {
                alert('无线连接失败: ' + result.message);
            }
        }
        
        // 加载文件列表
        async function loadFiles() {
            if (!currentDevice) {
                alert('请先连接设备');
                return;
            }
            
            const fileList = document.getElementById('file-list');
            fileList.innerHTML = '<div class="file-item"><div class="loading"></div> 加载文件列表...</div>';
            
            const result = await apiCall(`/files/list?path=${encodeURIComponent(currentPath)}`);
            
            if (result.success) {
                fileList.innerHTML = '';
                
                if (result.files.length === 0) {
                    fileList.innerHTML = '<div class="file-item">📁 目录为空</div>';
                    return;
                }
                
                result.files.forEach(file => {
                    const fileDiv = document.createElement('div');
                    fileDiv.className = 'file-item';
                    
                    let icon = '📄';
                    if (file.type === 'directory') icon = '📁';
                    if (file.type === 'link') icon = '🔗';
                    if (file.type === 'error') icon = '❌';
                    
                    fileDiv.innerHTML = `
                        <div class="file-icon">${icon}</div>
                        <div class="file-name">${file.name}</div>
                        <div class="file-permissions">${file.permissions || '---------'}</div>
                        <div class="file-size">${file.size || '0'}</div>
                    `;
                    
                    if (file.type === 'directory') {
                        fileDiv.onclick = () => {
                            currentPath = file.full_path;
                            document.getElementById('file-path').value = currentPath;
                            loadFiles();
                        };
                        fileDiv.style.cursor = 'pointer';
                    }
                    
                    fileList.appendChild(fileDiv);
                });
            } else {
                fileList.innerHTML = `<div class="file-item">❌ 加载失败: ${result.message}</div>`;
            }
        }
        
        // 执行命令
        async function executeCommand() {
            if (!currentDevice) {
                alert('请先连接设备');
                return;
            }
            
            const command = document.getElementById('input-command').value.trim();
            if (!command) {
                alert('请输入命令');
                return;
            }
            
            const outputArea = document.getElementById('command-output');
            outputArea.innerHTML += `\n> ${command}\n`;
            
            const result = await apiCall('/command/execute', 'POST', { command, shell: true });
            
            if (result.success) {
                outputArea.innerHTML += `${result.output || result.message}\n`;
            } else {
                outputArea.innerHTML += `❌ 错误: ${result.error || result.message}\n`;
            }
            
            outputArea.scrollTop = outputArea.scrollHeight;
        }
        
        // 提权操作
        async function escalatePrivilege() {
            if (!currentDevice) {
                alert('请先连接设备');
                return;
            }
            
            const method = document.getElementById('select-priv-method').value;
            const target = document.getElementById('select-priv-target').value;
            
            const resultArea = document.getElementById('privilege-result');
            resultArea.innerHTML = '🚀 正在尝试提权...\n\n';
            
            const result = await apiCall('/privilege/escalate', 'POST', { method, target });
            
            if (result.success) {
                resultArea.innerHTML += `✅ 提权成功!\n`;
                resultArea.innerHTML += `方法: ${result.method}\n`;
                resultArea.innerHTML += `消息: ${result.message}\n\n`;
                
                resultArea.innerHTML += '尝试记录:\n';
                result.attempts.forEach((attempt, i) => {
                    const icon = attempt.success ? '✅' : '❌';
                    resultArea.innerHTML += `${i+1}. ${icon} ${attempt.method}: ${attempt.message}\n`;
                });
                
                // 更新权限状态
                await checkRootPermission();
            } else {
                resultArea.innerHTML += `❌ 提权失败\n`;
                resultArea.innerHTML += `消息: ${result.message}\n\n`;
                
                if (result.attempts) {
                    resultArea.innerHTML += '尝试记录:\n';
                    result.attempts.forEach((attempt, i) => {
                        const icon = attempt.success ? '✅' : '❌';
                        resultArea.innerHTML += `${i+1}. ${icon} ${attempt.method}: ${attempt.message}\n`;
                    });
                }
            }
        }
        
        // 截屏
        async function takeScreenshot() {
            if (!currentDevice) {
                alert('请先连接设备');
                return;
            }
            
            const result = await apiCall('/screenshot', 'POST', { save_path: 'screenshot.png' });
            
            if (result.success) {
                alert('截图成功: ' + result.message);
            } else {
                alert('截图失败: ' + result.message);
            }
        }
        
        // 标签页切换
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.onclick = function() {
                // 移除所有active类
                document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
                
                // 添加active类
                this.classList.add('active');
                const tabId = this.getAttribute('data-tab');
                document.getElementById(`tab-${tabId}`).classList.add('active');
                
                // 如果切换到文件标签，刷新文件列表
                if (tabId === 'files') {
                    loadFiles();
                }
            };
        });
        
        // 初始化
        document.addEventListener('DOMContentLoaded', async function() {
            // 检查ADB状态
            await checkADBStatus();
            
            // 加载设备列表
            await loadDevices();
            
            // 绑定按钮事件
            document.getElementById('btn-scan').onclick = loadDevices;
            document.getElementById('btn-disconnect').onclick = () => {
                currentDevice = null;
                updateStatus('status-device', '📱 未连接设备', 'warning');
                updateStatus('status-root', '🔐 未连接设备', 'warning');
                alert('已断开设备连接');
            };
            
            document.getElementById('btn-wireless').onclick = connectWireless;
            document.getElementById('btn-screenshot').onclick = takeScreenshot;
            document.getElementById('btn-root').onclick = escalatePrivilege;
            document.getElementById('btn-reboot').onclick = () => {
                alert('重启功能开发中...');
            };
            
            document.getElementById('btn-go-path').onclick = () => {
                currentPath = document.getElementById('file-path').value;
                loadFiles();
            };
            
            document.getElementById('btn-refresh-files').onclick = loadFiles;
            document.getElementById('btn-pull-file').onclick = () => {
                alert('文件拉取功能开发中...');
            };
            
            document.getElementById('btn-push-file').onclick = () => {
                alert('文件推送功能开发中...');
            };
            
            document.getElementById('btn-delete-file').onclick = () => {
                alert('文件删除功能开发中...');
            };
            
            document.getElementById('btn-execute').onclick = executeCommand;
            document.getElementById('input-command').onkeypress = (e) => {
                if (e.key === 'Enter') executeCommand();
            };
            
            document.getElementById('btn-escalate').onclick = escalatePrivilege;
            
            // 日志相关按钮
            document.getElementById('btn-start-log').onclick = () => {
                alert('日志功能开发中...');
            };
            
            document.getElementById('btn-stop-log').onclick = () => {
                alert('日志功能开发中...');
            };
            
            document.getElementById('btn-clear-log').onclick = () => {
                document.getElementById('logcat-output').innerHTML = '# 系统日志输出\n# 点击开始按钮开始捕获日志';
            };
            
            // 初始加载文件列表
            if (currentDevice) {
                await loadFiles();
            }
        });
    </script>
</body>
</html>"""
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(html_content)


if __name__ == "__main__":
    main()
