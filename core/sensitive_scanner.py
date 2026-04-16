#!/usr/bin/env python3
"""
敏感信息扫描器 - 自动搜索设备中的敏感信息
"""

import os
import re
from typing import List, Dict, Optional, Callable
from dataclasses import dataclass


@dataclass
class SensitiveFile:
    """敏感文件信息"""
    path: str
    file_type: str
    risk_level: str  # high, medium, low
    description: str
    match_content: str = ""


class SensitiveScanner:
    """敏感信息扫描器"""

    # 敏感文件模式
    SENSITIVE_PATTERNS = {
        # 密钥和证书文件
        "ssh_key": {
            "patterns": [r"\.pem$", r"\.key$", r"\.crt$", r"\.cer$", r"\.p12$", r"\.pfx$"],
            "paths": ["/sdcard/", "/data/", "/system/", "/.ssh/", "/home/"],
            "risk": "high",
            "description": "密钥或证书文件"
        },
        "aws_key": {
            "patterns": [r"aws_", r"credentials", r"\.env$"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "high",
            "description": "AWS 凭证文件"
        },
        "api_key": {
            "patterns": [r"api[_-]?key", r"apikey", r"secret[_-]?key"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "high",
            "description": "API 密钥"
        },
        "password_file": {
            "patterns": [r"password", r"passwd", r"shadow", r"\.vnc"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "high",
            "description": "密码相关文件"
        },
        "wallet": {
            "patterns": [r"wallet", r"keystore", r"\..*wallet.*"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "high",
            "description": "加密货币钱包"
        },
        "database": {
            "patterns": [r"\.db$", r"\.sqlite", r"\.sql$"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "medium",
            "description": "数据库文件"
        },
        "config_file": {
            "patterns": [r"\.conf$", r"\.cfg$", r"\.ini$", r"\.json$", r"\.xml$", r"\.yaml$", r"\.yml$"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "medium",
            "description": "配置文件"
        },
        "log_file": {
            "patterns": [r"\.log$", r"\.txt$"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "low",
            "description": "日志文件"
        },
        "backup": {
            "patterns": [r"backup", r"\.bak$", r"\.backup", r"\.tar\.gz$", r"\.zip$"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "high",
            "description": "备份文件"
        },
        # 个人隐私信息
        "photo_private": {
            "patterns": [r"private", r"secret", r"hidden", r"\.nomedia"],
            "paths": ["/sdcard/DCIM/", "/sdcard/Pictures/", "/sdcard/Download/"],
            "risk": "medium",
            "description": "私人照片/视频"
        },
        "id_card": {
            "patterns": [r"idcard", r"身份证", r"passport", r"护照", r"driver.*licence"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "high",
            "description": "身份证件"
        },
        "bank_info": {
            "patterns": [r"bank", r"credit.*card", r"银行卡", r"信用卡"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "high",
            "description": "银行信息"
        },
        "chat_record": {
            "patterns": [r"chat", r"message", r"wechat", r"whatsapp", r"telegram", r"聊天记录"],
            "paths": ["/sdcard/", "/data/"],
            "risk": "high",
            "description": "聊天记录"
        },
        "browser_data": {
            "patterns": [r"browser", r"chrome", r"firefox", r"history", r"bookmark"],
            "paths": ["/sdcard/", "/data/data/"],
            "risk": "medium",
            "description": "浏览器数据"
        },
        "wifi_password": {
            "patterns": [r"wpa_supplicant", r"wifi", r"network"],
            "paths": ["/data/misc/wifi/", "/sdcard/"],
            "risk": "high",
            "description": "WiFi 密码"
        },
        "system_config": {
            "patterns": [r"build\.prop", r"default\.prop", r"system\.cfg"],
            "paths": ["/system/", "/data/"],
            "risk": "medium",
            "description": "系统配置文件"
        },
    }

    # 敏感内容关键字（在文件内容中搜索）
    SENSITIVE_CONTENT_KEYWORDS = [
        # 凭据
        r"password\s*=\s*['\"][^'\"]+['\"]",
        r"passwd\s*=\s*['\"][^'\"]+['\"]",
        r"api[_-]?key\s*=\s*['\"][^'\"]+['\"]",
        r"secret\s*=\s*['\"][^'\"]+['\"]",
        r"token\s*=\s*['\"][^'\"]+['\"]",
        r"aws[_-]?access[_-]?key\s*=\s*[^'\"]+",
        r"aws[_-]?secret[_-]?key\s*=\s*[^'\"]+",

        # 私钥
        r"-----BEGIN\s+(RSA\s+)?PRIVATE\s+KEY-----",
        r"-----BEGIN\s+EC\s+PRIVATE\s+KEY-----",
        r"-----BEGIN\s+DSA\s+PRIVATE\s+KEY-----",
        r"-----BEGIN\s+OPENSSH\s+PRIVATE\s+KEY-----",

        # 证书
        r"-----BEGIN\s+CERTIFICATE-----",

        # JWT Token
        r"eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",

        # 银行卡
        r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",

        # 身份证号
        r"\b\d{17}[\dXx]\b",

        # 手机号
        r"\b1[3-9]\d{9}\b",

        # 邮箱
        r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    ]

    # 默认搜索目录
    DEFAULT_SEARCH_PATHS = [
        "/sdcard/",
        "/data/",
        "/system/",
    ]

    def __init__(self, adb_manager):
        self.adb = adb_manager
        self.scan_results: List[SensitiveFile] = []
        self.is_scanning = False
        self.scan_callback: Optional[Callable] = None

    def set_callback(self, callback: Callable):
        """设置扫描进度回调"""
        self.scan_callback = callback

    def scan(self, paths: List[str] = None, patterns: List[str] = None,
             content_scan: bool = True, progress_callback: Callable = None) -> List[SensitiveFile]:
        """
        执行扫描

        Args:
            paths: 要扫描的路径列表
            patterns: 要匹配的文件模式
            content_scan: 是否扫描文件内容
            progress_callback: 进度回调

        Returns:
            List[SensitiveFile]: 发现的敏感文件列表
        """
        self.scan_results = []
        self.is_scanning = True
        self.scan_callback = progress_callback

        if paths is None:
            paths = self.DEFAULT_SEARCH_PATHS

        for path in paths:
            if not self.is_scanning:
                break
            self._scan_path(path, patterns, content_scan)

        self.is_scanning = False
        return self.scan_results

    def _scan_path(self, path: str, patterns: List[str] = None, content_scan: bool = True):
        """扫描指定路径"""
        # 发送进度
        if self.scan_callback:
            self.scan_callback(f"正在扫描: {path}")

        # 获取目录列表
        result = self.adb.execute_command(f"shell find {path} -type f 2>/dev/null", shell=False, timeout=60)

        if not result.get("success"):
            return

        files = result.get("output", "").strip().split('\n')

        for file_path in files:
            if not self.is_scanning:
                break
            if not file_path.strip():
                continue

            # 检查文件名模式
            for category, info in self.SENSITIVE_PATTERNS.items():
                for pattern in info["patterns"]:
                    if re.search(pattern, file_path, re.IGNORECASE):
                        # 检查路径是否在允许的目录内
                        for search_path in info["paths"]:
                            if search_path in file_path:
                                sensitive_file = SensitiveFile(
                                    path=file_path,
                                    file_type=category,
                                    risk_level=info["risk"],
                                    description=info["description"]
                                )
                                self.scan_results.append(sensitive_file)

                                # 如果需要扫描内容
                                if content_scan:
                                    self._scan_file_content(file_path)

                                if self.scan_callback:
                                    self.scan_callback(f"发现: {file_path}")

                                break  # 找到一个匹配就停止检查其他模式

    def _scan_file_content(self, file_path: str):
        """扫描文件内容"""
        # 只扫描小文件（< 1MB）以避免性能问题
        size_result = self.adb.execute_command(f"shell ls -l {file_path}", shell=False)
        if size_result.get("success"):
            parts = size_result.get("output", "").strip().split()
            if len(parts) >= 5:
                try:
                    size = int(parts[4])
                    if size > 1024 * 1024:  # 1MB
                        return
                except:
                    pass

        # 读取文件内容
        result = self.adb.execute_command(f"shell cat {file_path}", shell=False, timeout=10)
        if result.get("success"):
            content = result.get("output", "")

            for keyword in self.SENSITIVE_CONTENT_KEYWORDS:
                matches = re.findall(keyword, content, re.IGNORECASE)
                if matches:
                    # 更新已存在的记录或创建新记录
                    for sf in self.scan_results:
                        if sf.path == file_path:
                            sf.match_content = f"匹配关键字: {keyword[:30]}..."
                            sf.risk_level = "high"
                            break

    def stop_scan(self):
        """停止扫描"""
        self.is_scanning = False

    def get_high_risk_files(self) -> List[SensitiveFile]:
        """获取高风险文件"""
        return [f for f in self.scan_results if f.risk_level == "high"]

    def get_results_by_type(self, file_type: str) -> List[SensitiveFile]:
        """按类型获取结果"""
        return [f for f in self.scan_results if f.file_type == file_type]

    def generate_report(self) -> str:
        """生成扫描报告"""
        if not self.scan_results:
            return "未发现敏感信息"

        report = ["=" * 50]
        report.append("敏感信息扫描报告")
        report.append("=" * 50)

        # 按风险级别分组
        high_risk = self.get_high_risk_files()
        medium_risk = [f for f in self.scan_results if f.risk_level == "medium"]
        low_risk = [f for f in self.scan_results if f.risk_level == "low"]

        report.append(f"\n总计发现: {len(self.scan_results)} 个敏感文件")
        report.append(f"  - 高风险: {len(high_risk)}")
        report.append(f"  - 中风险: {len(medium_risk)}")
        report.append(f"  - 低风险: {len(low_risk)}")

        if high_risk:
            report.append("\n" + "=" * 50)
            report.append("⚠️  高风险文件:")
            report.append("=" * 50)
            for sf in high_risk:
                report.append(f"\n  [{sf.risk_level.upper()}] {sf.description}")
                report.append(f"  路径: {sf.path}")
                if sf.match_content:
                    report.append(f"  匹配: {sf.match_content}")

        if medium_risk:
            report.append("\n" + "=" * 50)
            report.append("⚡ 中风险文件:")
            report.append("=" * 50)
            for sf in medium_risk:
                report.append(f"\n  [{sf.risk_level.upper()}] {sf.description}")
                report.append(f"  路径: {sf.path}")

        return "\n".join(report)


# 预设的扫描配置文件
SCAN_PROFILES = {
    "全面扫描": {
        "paths": ["/sdcard/", "/data/", "/system/", "/mnt/", "/storage/"],
        "content_scan": True,
        "description": "扫描所有常见敏感目录"
    },
    "快速扫描": {
        "paths": ["/sdcard/", "/data/data/"],
        "content_scan": False,
        "description": "仅扫描主要目录，不扫描文件内容"
    },
    "密钥扫描": {
        "paths": ["/sdcard/", "/data/", "/system/", "/.ssh/"],
        "patterns": ["pem", "key", "crt", "cer", "p12", "pfx", "ssh"],
        "content_scan": True,
        "description": "仅扫描密钥和证书文件"
    },
    "隐私扫描": {
        "paths": ["/sdcard/DCIM/", "/sdcard/Pictures/", "/sdcard/Download/", "/sdcard/WhatsApp/"],
        "patterns": ["private", "secret", "chat", "message"],
        "content_scan": False,
        "description": "扫描个人隐私文件"
    },
    "凭证扫描": {
        "paths": ["/sdcard/", "/data/"],
        "patterns": ["password", "credential", "api_key", "token", "secret"],
        "content_scan": True,
        "description": "扫描凭据和密钥"
    }
}


if __name__ == "__main__":
    # 测试
    print("敏感信息扫描器")
    print("=" * 50)

    scanner = SensitiveScanner(None)

    print("\n扫描配置:")
    for name, config in SCAN_PROFILES.items():
        print(f"  {name}: {config['description']}")

    print("\n敏感文件类型:")
    for category, info in scanner.SENSITIVE_PATTERNS.items():
        print(f"  {category}: {info['description']} (风险: {info['risk']})")
