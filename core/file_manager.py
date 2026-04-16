#!/usr/bin/env python3
"""
文件管理器 - 处理Android设备文件操作
支持自动提权文件访问
"""

import os
import re
import stat
import time
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from datetime import datetime

from .adb_manager import ADBManager


class FileManager:
    """Android设备文件管理器"""
    
    def __init__(self, adb_manager: ADBManager):
        """
        初始化文件管理器
        
        Args:
            adb_manager: ADB管理器实例
        """
        self.adb = adb_manager
        self.current_path = "/sdcard/"
        self.file_cache = {}
        
        # 常用系统目录
        self.common_dirs = {
            "SD卡": "/sdcard/",
            "根目录": "/",
            "系统分区": "/system/",
            "数据分区": "/data/",
            "应用数据": "/data/data/",
            "缓存目录": "/data/local/tmp/",
            "系统应用": "/system/app/",
            "供应商分区": "/vendor/",
            "恢复分区": "/recovery/",
            "启动分区": "/boot/",
        }
        
        # 需要root权限的目录
        self.protected_dirs = [
            "/data/",
            "/system/",
            "/vendor/",
            "/proc/",
            "/sys/",
            "/root/",
            "/dev/",
            "/acct/",
            "/config/",
        ]
    
    def list_files(self, path: str = None, show_hidden: bool = False) -> List[Dict]:
        """
        列出目录内容
        
        Args:
            path: 目录路径，如为None则使用当前路径
            show_hidden: 是否显示隐藏文件
            
        Returns:
            list: 文件信息字典列表
        """
        target_path = path or self.current_path
        
        # 检查是否有权限访问
        if self._is_protected_directory(target_path):
            access_result = self._try_access_protected_dir(target_path)
            if not access_result["success"]:
                return [{
                    "name": "权限不足",
                    "type": "error",
                    "permissions": "---------",
                    "size": "0",
                    "mod_time": "",
                    "message": access_result["message"]
                }]
        
        # 执行ls命令
        if show_hidden:
            command = f"ls -la {target_path}"
        else:
            command = f"ls -l {target_path}"

        result = self.adb.execute_command(command, shell=True)

        if not result["success"]:
            return [{
                "name": "错误",
                "type": "error",
                "permissions": "---------",
                "size": "0",
                "mod_time": "",
                "message": result["error"]
            }]

        files = []
        lines = result["output"].strip().split('\n')

        # 解析ls -l输出
        for line in lines:
            if not line.strip() or line.startswith("total"):
                continue

            # 解析文件信息
            # 格式: -rw-rw---- 1 owner group size YYYY-MM-DD HH:MM filename
            # 或者: drwxr-xr-x 2 owner group size YYYY-MM-DD HH:MM dirname
            parts = line.split(None, 7)
            if len(parts) >= 7:
                perms = parts[0]
                # links = parts[1]  # 忽略链接数
                owner = parts[2]
                group = parts[3]
                size = parts[4]
                date_str = f"{parts[5]} {parts[6]}"
                name = parts[7] if len(parts) > 7 else ""

                # 确定文件类型
                if perms[0] == 'd':
                    file_type = "directory"
                elif perms[0] == 'l':
                    file_type = "link"
                elif perms[0] == '-':
                    file_type = "file"
                elif perms[0] == 'b' or perms[0] == 'c':
                    file_type = "device"
                else:
                    file_type = "unknown"

                # 处理符号链接
                if '->' in name:
                    name_parts = name.split('->')
                    name = name_parts[0].strip()
                    link_target = name_parts[1].strip() if len(name_parts) > 1 else ""
                else:
                    link_target = ""
                
                # 跳过隐藏文件（如果需要）
                if not show_hidden and name.startswith('.'):
                    continue
                
                files.append({
                    "name": name,
                    "type": file_type,
                    "permissions": perms,
                    "owner": owner,
                    "group": group,
                    "size": size,
                    "mod_time": date_str,
                    "link_target": link_target,
                    "full_path": self._join_path(target_path, name)
                })
        
        # 缓存结果
        self.file_cache[target_path] = {
            "timestamp": time.time(),
            "files": files
        }
        
        return files
    
    def pull_file(self, remote_path: str, local_path: str = None, 
                  use_root: bool = True) -> Dict:
        """
        从设备拉取文件
        
        Args:
            remote_path: 设备上的文件路径
            local_path: 本地保存路径，如为None则使用文件名
            use_root: 是否尝试使用root权限
            
        Returns:
            dict: 拉取结果
        """
        if not remote_path:
            return {"success": False, "message": "远程路径不能为空"}
        
        # 确定本地保存路径
        if local_path is None:
            local_path = Path.cwd() / Path(remote_path).name
        else:
            local_path = Path(local_path)
        
        # 确保目录存在
        local_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 检查文件是否存在
        file_exists = self._check_file_exists(remote_path)
        if not file_exists:
            return {"success": False, "message": f"文件不存在: {remote_path}"}
        
        # 尝试拉取文件
        attempts = []
        
        # 方法1: 普通拉取
        result = self.adb.execute_command(f"pull {remote_path} {local_path}")
        attempts.append({
            "method": "normal",
            "success": result["success"],
            "message": result["output"] or result["error"]
        })
        
        if result["success"]:
            return {
                "success": True,
                "message": f"文件已拉取到: {local_path}",
                "path": str(local_path),
                "attempts": attempts
            }
        
        # 方法2: 使用root权限（如果需要）
        if use_root and self._is_protected_file(remote_path):
            # 尝试多种提权方法
            pull_methods = [
                self._pull_with_root,
                self._pull_with_su,
                self._pull_via_temp_copy,
                self._pull_with_dd,
            ]
            
            for method in pull_methods:
                method_result = method(remote_path, local_path)
                attempts.append(method_result)
                
                if method_result["success"]:
                    return {
                        "success": True,
                        "message": f"使用{method_result['method']}拉取成功",
                        "path": str(local_path),
                        "attempts": attempts
                    }
        
        return {
            "success": False,
            "message": "所有拉取方法都失败",
            "attempts": attempts
        }

    def pull_directory(self, remote_dir: str, local_dir: str = None,
                       use_root: bool = True) -> Dict:
        """
        从设备拉取整个文件夹

        Args:
            remote_dir: 设备上的文件夹路径
            local_dir: 本地保存路径，如为None则使用当前目录
            use_root: 是否尝试使用root权限

        Returns:
            dict: 拉取结果
        """
        import os

        if not remote_dir:
            return {"success": False, "message": "远程路径不能为空"}

        # 确定本地保存路径
        if local_dir is None:
            local_dir = Path.cwd() / Path(remote_dir).name
        else:
            local_dir = Path(local_dir)

        # 创建本地目录
        local_dir.mkdir(parents=True, exist_ok=True)

        # 先列出目录内容
        files_result = self.list_files(remote_dir)
        if not files_result:
            return {"success": False, "message": f"无法列出目录: {remote_dir}"}

        file_count = 0
        error_count = 0
        errors = []

        for file_info in files_result:
            file_name = file_info.get("name", "")
            file_type = file_info.get("type", "")
            full_remote_path = f"{remote_dir}/{file_name}" if not remote_dir.endswith("/") else f"{remote_dir}{file_name}"

            if file_type == "directory":
                # 递归拉取子目录
                sub_local_dir = local_dir / file_name
                sub_result = self.pull_directory(full_remote_path, str(sub_local_dir), use_root)
                if sub_result.get("success"):
                    file_count += sub_result.get("file_count", 0)
                    error_count += sub_result.get("error_count", 0)
                else:
                    error_count += 1
                    errors.append(f"子目录 {file_name}: {sub_result.get('message', '失败')}")
            else:
                # 拉取文件
                local_file_path = local_dir / file_name
                result = self.pull_file(full_remote_path, str(local_file_path), use_root)
                if result.get("success"):
                    file_count += 1
                else:
                    error_count += 1
                    errors.append(f"{file_name}: {result.get('message', '失败')}")

        return {
            "success": error_count == 0,
            "path": str(local_dir),
            "file_count": file_count,
            "error_count": error_count,
            "errors": errors[:10] if errors else []  # 最多显示10个错误
        }

    def push_file(self, local_path: str, remote_path: str,
                  use_root: bool = True) -> Dict:
        """
        推送文件到设备
        
        Args:
            local_path: 本地文件路径
            remote_path: 设备上的目标路径
            use_root: 是否尝试使用root权限
            
        Returns:
            dict: 推送结果
        """
        local_path = Path(local_path)
        if not local_path.exists():
            return {"success": False, "message": f"本地文件不存在: {local_path}"}
        
        # 方法1: 普通推送
        result = self.adb.execute_command(f"push {local_path} {remote_path}")
        
        if result["success"]:
            return {
                "success": True,
                "message": f"文件已推送到: {remote_path}",
                "path": remote_path
            }
        
        # 方法2: 使用root权限（如果需要）
        if use_root and self._is_protected_directory(Path(remote_path).parent):
            # 尝试推送到临时位置，然后移动
            temp_path = f"/data/local/tmp/temp_push_{int(time.time())}"
            
            # 推送到临时目录
            temp_result = self.adb.execute_command(f"push {local_path} {temp_path}")
            
            if temp_result["success"]:
                # 移动到目标位置（需要root）
                move_result = self._execute_with_root(f"mv {temp_path} {remote_path}")
                
                if move_result["success"]:
                    return {
                        "success": True,
                        "message": f"通过临时文件推送成功",
                        "path": remote_path
                    }
                else:
                    # 如果移动失败，删除临时文件
                    self.adb.execute_command(f"shell rm {temp_path}")
        
        return {
            "success": False,
            "message": result["error"] or "推送失败",
            "path": remote_path
        }
    
    def delete_file(self, remote_path: str, use_root: bool = True) -> Dict:
        """删除文件/目录"""
        # 检查文件是否存在
        if not self._check_file_exists(remote_path):
            return {"success": False, "message": "文件不存在"}
        
        # 方法1: 普通删除
        result = self.adb.execute_command(f"shell rm -rf {remote_path}")
        
        if result["success"]:
            return {"success": True, "message": "删除成功"}
        
        # 方法2: 使用root权限
        if use_root:
            root_result = self._execute_with_root(f"rm -rf {remote_path}")
            if root_result["success"]:
                return {"success": True, "message": "使用root权限删除成功"}
        
        return {"success": False, "message": result["error"] or "删除失败"}
    
    def create_directory(self, remote_path: str, use_root: bool = True) -> Dict:
        """创建目录"""
        # 方法1: 普通创建
        result = self.adb.execute_command(f"shell mkdir -p {remote_path}")
        
        if result["success"]:
            return {"success": True, "message": "目录创建成功"}
        
        # 方法2: 使用root权限
        if use_root:
            root_result = self._execute_with_root(f"mkdir -p {remote_path}")
            if root_result["success"]:
                return {"success": True, "message": "使用root权限创建目录成功"}
        
        return {"success": False, "message": result["error"] or "创建目录失败"}
    
    def read_file_content(self, remote_path: str, encoding: str = "utf-8",
                         use_root: bool = True) -> Dict:
        """
        读取文件内容
        
        Args:
            remote_path: 文件路径
            encoding: 文件编码
            use_root: 是否使用root权限
            
        Returns:
            dict: {
                "success": bool,
                "content": str,
                "size": int,
                "message": str
            }
        """
        if not self._check_file_exists(remote_path):
            return {"success": False, "content": "", "size": 0, "message": "文件不存在"}
        
        # 检查文件大小（避免读取大文件）
        size_result = self.get_file_info(remote_path)
        if size_result["success"] and size_result.get("size", 0) > 10 * 1024 * 1024:  # 10MB
            return {"success": False, "content": "", "size": 0, "message": "文件过大，请直接下载"}
        
        # 方法1: 普通读取
        result = self.adb.execute_command(f"shell cat {remote_path}")
        
        if result["success"]:
            return {
                "success": True,
                "content": result["output"],
                "size": len(result["output"]),
                "message": "读取成功"
            }
        
        # 方法2: 使用root权限
        if use_root:
            root_result = self._execute_with_root(f"cat {remote_path}")
            if root_result["success"]:
                return {
                    "success": True,
                    "content": root_result["output"],
                    "size": len(root_result["output"]),
                    "message": "使用root权限读取成功"
                }
        
        return {
            "success": False,
            "content": "",
            "size": 0,
            "message": result["error"] or "读取失败"
        }
    
    def get_file_info(self, remote_path: str) -> Dict:
        """获取文件详细信息"""
        # 使用stat命令
        result = self.adb.execute_command(f"shell stat {remote_path}")
        
        if not result["success"]:
            # 尝试ls命令
            result = self.adb.execute_command(f"shell ls -la {remote_path}")
            if not result["success"]:
                return {"success": False, "message": "无法获取文件信息"}
        
        # 解析stat输出
        stat_info = {}
        lines = result["output"].strip().split('\n')
        
        for line in lines:
            if ':' in line:
                key, value = line.split(':', 1)
                stat_info[key.strip()] = value.strip()
        
        # 获取文件类型
        file_type = "unknown"
        if "regular file" in result["output"].lower():
            file_type = "file"
        elif "directory" in result["output"].lower():
            file_type = "directory"
        elif "symbolic link" in result["output"].lower():
            file_type = "link"
        
        # 获取权限
        permissions = ""
        perm_match = re.search(r'Access:\s*\((\d+)/(\S+)\)', result["output"])
        if perm_match:
            permissions = perm_match.group(2)
        
        # 获取大小
        size = 0
        size_match = re.search(r'Size:\s*(\d+)', result["output"])
        if size_match:
            size = int(size_match.group(1))
        
        return {
            "success": True,
            "type": file_type,
            "permissions": permissions,
            "size": size,
            "stat": stat_info,
            "raw_output": result["output"]
        }
    
    def search_files(self, pattern: str, search_path: str = "/",
                    max_results: int = 100) -> List[Dict]:
        """
        搜索文件
        
        Args:
            pattern: 搜索模式（支持通配符）
            search_path: 搜索起始路径
            max_results: 最大结果数
            
        Returns:
            list: 匹配的文件列表
        """
        # 使用find命令
        command = f"find {search_path} -name '{pattern}' 2>/dev/null | head -{max_results}"
        result = self.adb.execute_command(command, shell=True)
        
        if not result["success"]:
            return []
        
        files = []
        for line in result["output"].strip().split('\n'):
            if line.strip():
                file_path = line.strip()
                info = self.get_file_info(file_path)
                
                if info["success"]:
                    files.append({
                        "path": file_path,
                        "name": Path(file_path).name,
                        "type": info["type"],
                        "size": info.get("size", 0)
                    })
        
        return files
    
    def _is_protected_directory(self, path: str) -> bool:
        """检查是否为受保护目录"""
        path = path.rstrip('/')
        for protected_dir in self.protected_dirs:
            protected_dir = protected_dir.rstrip('/')
            if path == protected_dir or path.startswith(protected_dir + '/'):
                return True
        return False
    
    def _is_protected_file(self, path: str) -> bool:
        """检查是否为受保护文件"""
        return self._is_protected_directory(str(Path(path).parent))
    
    def _check_file_exists(self, path: str) -> bool:
        """检查文件是否存在"""
        result = self.adb.execute_command(f"shell test -e {path} && echo 'exists'")
        return result["success"] and "exists" in result["output"]
    
    def _try_access_protected_dir(self, path: str) -> Dict:
        """尝试访问受保护目录"""
        # 方法1: 直接访问
        result = self.adb.execute_command(f"shell ls {path} 2>&1")
        if result["success"] and "permission denied" not in result["output"].lower():
            return {"success": True, "message": "可直接访问"}
        
        # 方法2: 使用root权限
        root_result = self._execute_with_root(f"ls {path}")
        if root_result["success"]:
            return {"success": True, "message": "使用root权限访问"}
        
        # 方法3: 尝试临时提权
        # 这里可以调用提权模块
        return {"success": False, "message": "无法访问受保护目录"}
    
    def _execute_with_root(self, command: str) -> Dict:
        """使用root权限执行命令"""
        # 尝试adb root
        root_result = self.adb.execute_command("root")
        if root_result["success"] and "restarting" in root_result["output"].lower():
            # 需要重新连接
            time.sleep(3)
        
        # 尝试su命令
        su_commands = [
            f"su -c '{command}'",
            f"su 0 {command}",
            f"su root {command}"
        ]
        
        for su_cmd in su_commands:
            result = self.adb.execute_command(f"shell {su_cmd}")
            if result["success"]:
                return result
        
        return {"success": False, "output": "", "error": "无法获取root权限"}
    
    def _pull_with_root(self, remote_path: str, local_path: Path) -> Dict:
        """使用root权限拉取文件"""
        result = self._execute_with_root(f"cat {remote_path}")
        if result["success"]:
            try:
                with open(local_path, 'wb') as f:
                    f.write(result["output"].encode('utf-8'))
                return {"success": True, "method": "root_cat", "message": "通过root cat拉取"}
            except Exception as e:
                return {"success": False, "method": "root_cat", "message": str(e)}
        return {"success": False, "method": "root_cat", "message": result["error"]}
    
    def _pull_with_su(self, remote_path: str, local_path: Path) -> Dict:
        """使用su命令拉取文件"""
        # 尝试通过su执行dd命令
        dd_command = f"dd if={remote_path}"
        result = self._execute_with_root(dd_command)
        
        if result["success"]:
            try:
                # dd输出包含统计信息，需要提取实际数据
                output = result["output"]
                # 简单的提取方法：取第一行之后的内容
                lines = output.split('\n')
                data_lines = lines[:-2] if len(lines) > 2 else lines  # 跳过最后两行统计
                content = '\n'.join(data_lines)
                
                with open(local_path, 'wb') as f:
                    f.write(content.encode('utf-8'))
                return {"success": True, "method": "su_dd", "message": "通过su dd拉取"}
            except Exception as e:
                return {"success": False, "method": "su_dd", "message": str(e)}
        return {"success": False, "method": "su_dd", "message": result["error"]}
    
    def _pull_via_temp_copy(self, remote_path: str, local_path: Path) -> Dict:
        """通过临时拷贝拉取文件"""
        # 复制到可访问的临时位置
        temp_path = f"/data/local/tmp/temp_pull_{int(time.time())}"
        
        # 使用root权限复制
        copy_result = self._execute_with_root(f"cp {remote_path} {temp_path}")
        if not copy_result["success"]:
            return {"success": False, "method": "temp_copy", "message": "复制到临时位置失败"}
        
        # 拉取临时文件
        result = self.adb.execute_command(f"pull {temp_path} {local_path}")
        
        # 清理临时文件
        self._execute_with_root(f"rm {temp_path}")
        
        if result["success"]:
            return {"success": True, "method": "temp_copy", "message": "通过临时文件拉取"}
        return {"success": False, "method": "temp_copy", "message": result["error"]}
    
    def _pull_with_dd(self, remote_path: str, local_path: Path) -> Dict:
        """使用dd命令拉取文件（绕过某些限制）"""
        # 获取文件大小
        size_result = self.get_file_info(remote_path)
        if not size_result["success"]:
            return {"success": False, "method": "dd", "message": "无法获取文件大小"}
        
        size = size_result.get("size", 0)
        if size == 0:
            return {"success": False, "method": "dd", "message": "文件大小为0"}
        
        # 使用dd分块读取
        block_size = 1024 * 1024  # 1MB
        blocks = (size + block_size - 1) // block_size
        
        try:
            with open(local_path, 'wb') as f:
                for i in range(blocks):
                    offset = i * block_size
                    dd_command = f"dd if={remote_path} bs={block_size} skip={i} count=1 2>/dev/null"
                    result = self._execute_with_root(dd_command)
                    
                    if not result["success"]:
                        return {"success": False, "method": "dd", "message": f"读取块{i}失败"}
                    
                    # dd输出包含数据，可能还有统计信息
                    content = result["output"]
                    # 简单的处理方法：写入所有输出
                    f.write(content.encode('utf-8', errors='ignore'))
            
            return {"success": True, "method": "dd", "message": "通过dd分块拉取"}
        except Exception as e:
            return {"success": False, "method": "dd", "message": str(e)}
    
    def _join_path(self, base: str, name: str) -> str:
        """拼接路径"""
        if base.endswith('/'):
            return base + name
        else:
            return base + '/' + name


if __name__ == "__main__":
    # 测试代码
    adb_manager = ADBManager()
    file_manager = FileManager(adb_manager)
    
    print("📁 测试文件管理器")
    
    # 获取设备
    devices = adb_manager.get_devices()
    if devices:
        adb_manager.current_device = devices[0]["id"]
        
        print(f"\n📂 列出 {file_manager.current_path} 目录:")
        files = file_manager.list_files()
        for file_info in files[:5]:  # 只显示前5个
            print(f"  {file_info['type'][0]} {file_info['permissions']} {file_info['owner']:8} {file_info['size']:8} {file_info['name']}")
        
        if len(files) > 5:
            print(f"  ... 共 {len(files)} 个文件/目录")
        
        print("\n🔍 检查root权限...")
        root_status = adb_manager.check_root_access()
        print(f"  Root: {root_status['is_root']}")
        
        print("\n📝 测试文件读取（/sdcard/如果存在）:")
        test_file = None
        for file_info in files:
            if file_info["type"] == "file" and file_info["name"].endswith(".txt"):
                test_file = file_info["full_path"]
                break
        
        if test_file:
            content_result = file_manager.read_file_content(test_file)
            if content_result["success"]:
                print(f"  读取成功，大小: {content_result['size']} 字节")
                preview = content_result["content"][:100]
                print(f"  预览: {preview}...")
            else:
                print(f"  读取失败: {content_result['message']}")
        else:
            print("  未找到.txt测试文件")
    else:
        print("❌ 未连接设备")
