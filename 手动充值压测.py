#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动充值压测脚本 - 支持自动API/手动输入验证码
完整流程：用户检查 → 发送验证码 → 获取验证码（自动/手动）→ 提交充值 → 查询结果 → 压测
"""

import requests
import uuid
import time
import threading
import random
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from statistics import mean, stdev
from typing import Dict, Tuple

# ==============================================================================
# 【核心配置区】- 根据需求修改
# ==============================================================================
CONFIG = {
    # 基础API配置
    "base_url": "https://robogo.d-robotics.cc/api",
    "auth_token": "eyJhbGciOiJSUzI1NiIsImtpZCI6Inl4LXl5ZHMta2V5IiwidHlwIjoiSldUIn0.eyJ1c2VyX2lkIjoiM2QxMzQ4NzItM2M0OC00ZmMxLTliODctNjc3YmRlZjBhM2I0IiwidXNlcm5hbWUiOiJ0YW9oYW5neXUxIiwiaXNzIjoidXNlci1jZW50ZXIiLCJzdWIiOiJ0YW9oYW5neXUxIiwiZXhwIjoxNzY0MzIxNDcxLCJuYmYiOjE3NjM3MTY2NzEsImlhdCI6MTc2MzcxNjY3MX0.UWY_pnRkBKEo9aiH-JhU5uuzytlh3ljHD4cMsGXduDq9yijebCY8cjT9B8mazsUK3V5PY3izVvXLb6ypCIDN9KB4hx5ghCTeNC-mcvI2vr-V4dRKQo6XaGP0GgkJF_HJhQrJFVwkmHI-zJtJ85Cl7eP7vAyWy4rSPiFdrbJrU5ohjLVx2ZBEpq5MKkOaOqyZL58TN6XH924YfLVdBgwkwifAUEFIpoATCWOFXQ0fcrlA8Bq8fiQx2o4QWENKuohO4yhSCa-5859YyGazguKcZqssYdJ15oKr4K1fw5iHtes3-l-37BKZ0RKCK0hek_yhO1XKFfYuSvgDAXq2SdZM0w",
    "username": "taohangyu1",
    "recharge_amount": 1,
    "description": "充值测试",
    
    # 验证码模式配置（auto=自动API获取，manual=手动输入，manual_batch=手动预填列表）
    "verification_mode": "manual",  # 切换模式：auto/manual/manual_batch
    
    # 自动验证码API配置（仅auto模式需要）
    "verification_api": {
        "url": "https://your-verification-code-api.com/get-code",
        "method": "POST",
        "headers": {"Authorization": "Bearer your-token", "Content-Type": "application/json"},
        "params": {"phone": "13687224936", "username": "taohangyu1"},
        "max_retry": 5,
        "retry_interval": 2
    },
    
    # 手动批量验证码列表（仅manual_batch模式需要）
    "manual_code_list": ["123456", "654321", "789012", "345678"],
    
    # 压测配置
    "load_test": {
        "concurrency": 5,
        "total_requests": 10,
        "wait_before_get_code": 2,
        "timeout": 15
    }
}

# ==============================================================================
# 【全局变量】
# ==============================================================================
REQUEST_HEADERS = {
    "Authorization": f"Bearer {CONFIG['auth_token']}",
    "Pragma": "no-cache",
    "SourceApp": "artificer",
    "Content-Type": "application/json"
}

STATS = {"success": 0, "failed": 0, "response_times": [], "lock": threading.Lock()}
MANUAL_CODE_INDEX = 0  # 手动批量模式的索引
CODE_INDEX_LOCK = threading.Lock()

# ==============================================================================
# 【核心功能类】
# ==============================================================================
class RechargeTester:
    """充值测试类（支持自动/手动验证码）"""
    
    @staticmethod
    def _api_request(method: str, url: str, headers: dict = None, 
                    params: dict = None, json: dict = None) -> Tuple[bool, dict]:
        """通用API请求"""
        try:
            headers = headers or {}
            if method.upper() == "GET":
                resp = requests.get(url, headers=headers, params=params, timeout=CONFIG["load_test"]["timeout"])
            else:
                resp = requests.post(url, headers=headers, json=json, timeout=CONFIG["load_test"]["timeout"])
            return resp.status_code == 200, resp.json() if resp.text else {}
        except Exception as e:
            print(f"API请求异常: {str(e)}")
            return False, {"error": str(e)}
    
    def check_user(self) -> bool:
        """检查用户"""
        url = f"{CONFIG['base_url']}/dcloudUserApi/user/checkArtificer"
        success, _ = self._api_request("POST", url, REQUEST_HEADERS, json={"usernames": [CONFIG['username']]})
        return success
    
    def send_code(self) -> Tuple[bool, str]:
        """发送验证码"""
        url = f"{CONFIG['base_url']}/artificerApi/agent/recharge/send-code"
        idempotent_key = str(uuid.uuid4())
        data = {
            "idempotent_key": idempotent_key,
            "orders": [{"username": CONFIG['username'], "amount": CONFIG['recharge_amount']}],
            "description": CONFIG['description']
        }
        success, _ = self._api_request("POST", url, REQUEST_HEADERS, json=data)
        return success, idempotent_key
    
    def get_verification_code(self, task_id: int = 0) -> str:
        """获取验证码（根据模式自动切换）"""
        mode = CONFIG["verification_mode"]
        
        # 1. 自动API模式
        if mode == "auto":
            return self._get_code_auto()
        
        # 2. 手动输入模式（单次）
        elif mode == "manual":
            if CONFIG["load_test"]["concurrency"] > 1 or CONFIG["load_test"]["total_requests"] > 1:
                print(f"\n⚠️  手动模式下不支持并发，自动切换为单次测试！")
                CONFIG["load_test"]["total_requests"] = 1
            return self._get_code_manual(task_id)
        
        # 3. 手动批量模式（预填列表）
        elif mode == "manual_batch":
            return self._get_code_manual_batch()
        
        else:
            raise Exception(f"未知的验证码模式: {mode}")
    
    def _get_code_auto(self) -> str:
        """自动从API获取验证码"""
        api_conf = CONFIG["verification_api"]
        retry_count = 0
        
        while retry_count < api_conf["max_retry"]:
            try:
                if api_conf["method"].upper() == "GET":
                    success, result = self._api_request("GET", api_conf["url"], api_conf["headers"], params=api_conf["params"])
                else:
                    success, result = self._api_request("POST", api_conf["url"], api_conf["headers"], json=api_conf["params"])
                
                if success:
                    # 提取验证码
                    code = None
                    if "code" in result:
                        code = str(result["code"])
                    elif "verification_code" in result:
                        code = str(result["verification_code"])
                    elif "content" in result:
                        match = re.search(r'(\d{4,6})', result["content"])
                        code = match.group(1) if match else None
                    
                    if code:
                        print(f"✅ 自动获取验证码: {code}")
                        return code
            except Exception as e:
                print(f"❌ 自动获取验证码异常: {str(e)}")
            
            retry_count += 1
            time.sleep(api_conf["retry_interval"])
        
        raise Exception("自动获取验证码失败")
    
    def _get_code_manual(self, task_id: int) -> str:
        """手动输入验证码"""
        while True:
            code = input(f"\n📱 任务{task_id}请输入收到的验证码: ")
            if code and re.match(r'^\d{4,6}$', code):
                return code
            print("❌ 验证码格式错误（需4-6位数字），请重新输入！")
    
    def _get_code_manual_batch(self) -> str:
        """从预填列表获取验证码（批量测试用）"""
        global MANUAL_CODE_INDEX
        with CODE_INDEX_LOCK:
            if MANUAL_CODE_INDEX >= len(CONFIG["manual_code_list"]):
                raise Exception("手动验证码列表已用尽！")
            code = CONFIG["manual_code_list"][MANUAL_CODE_INDEX]
            MANUAL_CODE_INDEX += 1
        print(f"📋 使用预填验证码: {code}")
        return code
    
    def submit_recharge(self, idempotent_key: str, code: str) -> Tuple[bool, str]:
        """提交充值"""
        url = f"{CONFIG['base_url']}/artificerApi/agent/recharge/batch"
        data = {
            "idempotent_key": idempotent_key,
            "orders": [{"username": CONFIG['username'], "amount": CONFIG['recharge_amount']}],
            "description": CONFIG['description'],
            "verification_code": code
        }
        success, result = self._api_request("POST", url, REQUEST_HEADERS, json=data)
        batch_id = result.get("batch_id") or result.get("id", "") if success else ""
        return success, batch_id
    
    def check_result(self, batch_id: str) -> bool:
        """检查充值结果"""
        if not batch_id:
            return False
        url = f"{CONFIG['base_url']}/artificerApi/agent/recharge/batch/{batch_id}"
        success, result = self._api_request("GET", url, REQUEST_HEADERS)
        return success and (result.get("status") == "success" or result.get("code") == 0)
    
    def run_single_task(self, task_id: int) -> None:
        """执行单次充值任务"""
        start_time = time.time()
        try:
            print(f"\n========== 任务{task_id}开始 ==========")
            
            # 1. 检查用户
            if not self.check_user():
                raise Exception("用户检查失败")
            print("✅ 用户检查通过")
            
            # 2. 发送验证码
            send_ok, key = self.send_code()
            if not send_ok:
                raise Exception("发送验证码失败")
            print(f"✅ 发送验证码成功 (ID: {key[:8]}...)")
            
            # 3. 等待验证码发送
            time.sleep(CONFIG["load_test"]["wait_before_get_code"])
            
            # 4. 获取验证码（自动/手动）
            code = self.get_verification_code(task_id)
            
            # 5. 提交充值
            recharge_ok, batch_id = self.submit_recharge(key, code)
            if not recharge_ok:
                raise Exception("提交充值失败")
            print(f"✅ 提交充值成功 (批次ID: {batch_id})")
            
            # 6. 检查结果
            if not self.check_result(batch_id):
                raise Exception("充值结果异常")
            print(f"✅ 任务{task_id}充值完成！")
            
            # 更新统计
            with STATS["lock"]:
                STATS["success"] += 1
                STATS["response_times"].append(time.time() - start_time)
        
        except Exception as e:
            print(f"❌ 任务{task_id}失败: {str(e)}")
            with STATS["lock"]:
                STATS["failed"] += 1

# ==============================================================================
# 【压测执行】
# ==============================================================================
def main():
    """主函数"""
    print("🚀 充值测试工具启动")
    print(f"🔧 当前模式: {CONFIG['verification_mode']}")
    print(f"📊 压测配置: 并发{CONFIG['load_test']['concurrency']} | 总请求{CONFIG['load_test']['total_requests']}")
    print("="*50)
    
    tester = RechargeTester()
    
    # 执行压测/单次任务
    start_time = time.time()
    if CONFIG["load_test"]["total_requests"] == 1:
        # 单次任务
        tester.run_single_task(1)
    else:
        # 并发压测
        with ThreadPoolExecutor(max_workers=CONFIG["load_test"]["concurrency"]) as executor:
            futures = [executor.submit(tester.run_single_task, i+1) for i in range(CONFIG["load_test"]["total_requests"])]
            for future in as_completed(futures):
                future.result()
    
    # 输出报告
    total_time = time.time() - start_time
    print("\n" + "="*50)
    print("📊 测试结果报告")
    print("="*50)
    print(f"总请求: {CONFIG['load_test']['total_requests']}")
    print(f"成功: {STATS['success']} | 失败: {STATS['failed']}")
    print(f"成功率: {STATS['success']/max(CONFIG['load_test']['total_requests'],1)*100:.2f}%")
    print(f"总耗时: {total_time:.2f}秒")
    if STATS["response_times"]:
        print(f"平均响应时间: {mean(STATS['response_times']):.2f}秒")
    print("="*50)

# ==============================================================================
# 【程序入口】
# ==============================================================================
if __name__ == "__main__":
    main()