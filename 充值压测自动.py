#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动充值压测脚本 - 集成验证码API自动获取
完整流程：用户检查 → 发送验证码 → API自动获取验证码 → 提交充值 → 查询结果 → 并发压测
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
# 【配置区】- 根据实际情况修改以下参数
# ==============================================================================
# 基础API配置
CONFIG = {
    "base_url": "https://robogo-dev.d-robotics.cc/api",
    "auth_token": "eyJhbGciOiJSUzI1NiIsImtpZCI6Inl4LXl5ZHMta2V5IiwidHlwIjoiSldUIn0.eyJ1c2VyX2lkIjoiM2QxMzQ4NzItM2M0OC00ZmMxLTliODctNjc3YmRlZjBhM2I0IiwidXNlcm5hbWUiOiJ0YW9oYW5neXUxIiwiaXNzIjoidXNlci1jZW50ZXIiLCJzdWIiOiJ0YW9oYW5neXUxIiwiZXhwIjoxNzY0MzIxNDcxLCJuYmYiOjE3NjM3MTY2NzEsImlhdCI6MTc2MzcxNjY3MX0.UWY_pnRkBKEo9aiH-JhU5uuzytlh3ljHD4cMsGXduDq9yijebCY8cjT9B8mazsUK3V5PY3izVvXLb6ypCIDN9KB4hx5ghCTeNC-mcvI2vr-V4dRKQo6XaGP0GgkJF_HJhQrJFVwkmHI-zJtJ85Cl7eP7vAyWy4rSPiFdrbJrU5ohjLVx2ZBEpq5MKkOaOqyZL58TN6XH924YfLVdBgwkwifAUEFIpoATCWOFXQ0fcrlA8Bq8fiQx2o4QWENKuohO4yhSCa-5859YyGazguKcZqssYdJ15oKr4K1fw5iHtes3-l-37BKZ0RKCK0hek_yhO1XKFfYuSvgDAXq2SdZM0w",
    "username": "taohangyu1",
    "recharge_amount": 1,
    "description": "自动充值测试"
}

# 验证码API配置（自动获取）
VERIFICATION_CODE_CONFIG = {
    "api_url": "https://your-verification-code-api.com/get-code",  # 替换为实际验证码API地址
    "method": "POST",  # GET/POST
    "headers": {
        "Authorization": "Bearer your-api-token",  # 替换为验证码API的认证信息
        "Content-Type": "application/json"
    },
    "params": {
        "phone": "13687224936",  # 接收验证码的手机号
        "username": CONFIG["username"],
        "timeout": 30
    },
    "max_retry": 5,
    "retry_interval": 2,
    "wait_before_get": 2  # 发送验证码后等待时间
}

# 压测配置
LOAD_TEST_CONFIG = {
    "concurrency": 5,  # 并发数
    "total_requests": 10,  # 总请求数
    "timeout": 15  # 请求超时时间（秒）
}

# ==============================================================================
# 【全局变量】
# ==============================================================================
# 请求头
REQUEST_HEADERS = {
    "Authorization": f"Bearer {CONFIG['auth_token']}",
    "Pragma": "no-cache",
    "SourceApp": "artificer",
    "Content-Type": "application/json"
}

# 统计数据（线程安全）
STATS = {
    "success": 0,
    "failed": 0,
    "response_times": [],
    "lock": threading.Lock()
}

# ==============================================================================
# 【核心功能实现】
# ==============================================================================
class AutoRechargeTester:
    """自动充值压测类"""
    
    @staticmethod
    def _api_request(method: str, url: str, headers: dict = None, 
                    params: dict = None, json: dict = None) -> Tuple[bool, dict]:
        """通用API请求方法"""
        try:
            headers = headers or {}
            if method.upper() == "GET":
                response = requests.get(
                    url, headers=headers, params=params, 
                    timeout=LOAD_TEST_CONFIG["timeout"]
                )
            else:
                response = requests.post(
                    url, headers=headers, json=json, 
                    timeout=LOAD_TEST_CONFIG["timeout"]
                )
            
            result = response.json() if response.text else {}
            return response.status_code == 200, result
            
        except Exception as e:
            print(f"API请求异常: {str(e)}")
            return False, {"error": str(e)}
    
    def check_user(self) -> bool:
        """检查用户是否存在"""
        url = f"{CONFIG['base_url']}/dcloudUserApi/user/checkArtificer"
        success, _ = self._api_request(
            "POST", url, REQUEST_HEADERS,
            json={"usernames": [CONFIG['username']]}
        )
        return success
    
    def send_verification_code(self) -> Tuple[bool, str]:
        """发送充值验证码"""
        url = f"{CONFIG['base_url']}/artificerApi/agent/recharge/send-code"
        idempotent_key = str(uuid.uuid4())
        
        success, _ = self._api_request(
            "POST", url, REQUEST_HEADERS,
            json={
                "idempotent_key": idempotent_key,
                "orders": [{"username": CONFIG['username'], "amount": CONFIG['recharge_amount']}],
                "description": CONFIG['description']
            }
        )
        return success, idempotent_key
    
    def auto_get_verification_code(self) -> str:
        """自动从API获取验证码"""
        config = VERIFICATION_CODE_CONFIG
        retry_count = 0
        
        while retry_count < config["max_retry"]:
            try:
                # 根据配置的请求方法获取验证码
                if config["method"].upper() == "GET":
                    success, result = self._api_request(
                        "GET", config["api_url"], config["headers"],
                        params=config["params"]
                    )
                else:
                    success, result = self._api_request(
                        "POST", config["api_url"], config["headers"],
                        json=config["params"]
                    )
                
                if success:
                    # 智能提取验证码（支持多种格式）
                    code = None
                    
                    # 直接字段提取
                    if "code" in result:
                        code = str(result["code"])
                    elif "verification_code" in result:
                        code = str(result["verification_code"])
                    elif "data" in result:
                        data = result["data"]
                        code = str(data.get("code", data.get("verification_code", "")))
                    
                    # 从短信内容中提取6位数字
                    if not code and ("content" in result or "message" in result):
                        content = result.get("content", "") or result.get("message", "")
                        match = re.search(r'(\d{4,6})', content)
                        if match:
                            code = match.group(1)
                    
                    # 验证验证码有效性
                    if code and len(code) >= 4:
                        print(f"✅ 自动获取验证码成功: {code}")
                        return code
                
                print(f"❌ 获取验证码失败，响应: {result}")
                
            except Exception as e:
                print(f"❌ 获取验证码异常: {str(e)}")
            
            retry_count += 1
            wait_time = config["retry_interval"] + random.uniform(0, 1)
            print(f"🔄 重试获取验证码 ({retry_count}/{config['max_retry']})，等待{wait_time:.1f}秒...")
            time.sleep(wait_time)
        
        raise Exception(f"❌ 验证码获取失败（超过{config['max_retry']}次重试）")
    
    def submit_recharge(self, idempotent_key: str, verification_code: str) -> Tuple[bool, str]:
        """提交充值请求"""
        url = f"{CONFIG['base_url']}/artificerApi/agent/recharge/batch"
        
        success, result = self._api_request(
            "POST", url, REQUEST_HEADERS,
            json={
                "idempotent_key": idempotent_key,
                "orders": [{"username": CONFIG['username'], "amount": CONFIG['recharge_amount']}],
                "description": CONFIG['description'],
                "verification_code": verification_code
            }
        )
        
        batch_id = result.get("batch_id") or result.get("id", "") if success else ""
        return success, batch_id
    
    def check_recharge_result(self, batch_id: str) -> bool:
        """检查充值结果"""
        if not batch_id:
            return False
            
        url = f"{CONFIG['base_url']}/artificerApi/agent/recharge/batch/{batch_id}"
        success, result = self._api_request("GET", url, REQUEST_HEADERS)
        
        if success:
            # 判断充值是否成功（适配多种返回格式）
            return any([
                result.get("status") == "success",
                result.get("code") == 0,
                result.get("success") is True,
                result.get("status") == "completed"
            ])
        return False
    
    def get_account_info(self) -> Dict:
        """获取账户信息"""
        url = f"{CONFIG['base_url']}/artificerApi/account"
        _, result = self._api_request("GET", url, REQUEST_HEADERS)
        return result
    
    def run_single_recharge(self, task_id: int) -> None:
        """执行单次充值流程"""
        tester = AutoRechargeTester()
        start_time = time.time()
        
        try:
            print(f"\n📌 任务{task_id}开始执行充值流程")
            
            # 1. 检查用户
            if not tester.check_user():
                raise Exception("用户不存在或检查失败")
            print(f"✅ 任务{task_id}用户检查通过")
            
            # 2. 发送验证码
            send_success, idempotent_key = tester.send_verification_code()
            if not send_success:
                raise Exception("发送验证码失败")
            print(f"✅ 任务{task_id}验证码发送成功 (ID: {idempotent_key[:8]}...)")
            
            # 3. 等待验证码发送
            wait_time = VERIFICATION_CODE_CONFIG["wait_before_get"] + random.uniform(0, 1)
            print(f"⏳ 等待{wait_time:.1f}秒让验证码发送...")
            time.sleep(wait_time)
            
            # 4. 自动获取验证码
            verification_code = tester.auto_get_verification_code()
            
            # 5. 提交充值
            recharge_success, batch_id = tester.submit_recharge(idempotent_key, verification_code)
            if not recharge_success:
                raise Exception("提交充值请求失败")
            print(f"✅ 任务{task_id}充值请求提交成功 (批次ID: {batch_id})")
            
            # 6. 检查充值结果
            if not tester.check_recharge_result(batch_id):
                raise Exception("充值结果验证失败")
            print(f"✅ 任务{task_id}充值流程完成，状态正常")
            
            # 更新统计数据（线程安全）
            with STATS["lock"]:
                STATS["success"] += 1
                STATS["response_times"].append(time.time() - start_time)
                
        except Exception as e:
            print(f"❌ 任务{task_id}执行失败: {str(e)}")
            with STATS["lock"]:
                STATS["failed"] += 1

# ==============================================================================
# 【压测执行】
# ==============================================================================
def run_load_test():
    """执行压测主函数"""
    print("🚀 启动自动充值压测工具")
    print("="*60)
    print(f"📋 配置信息:")
    print(f"   API地址: {CONFIG['base_url']}")
    print(f"   测试用户: {CONFIG['username']}")
    print(f"   充值金额: {CONFIG['recharge_amount']}")
    print(f"   并发数: {LOAD_TEST_CONFIG['concurrency']}")
    print(f"   总请求数: {LOAD_TEST_CONFIG['total_requests']}")
    print("="*60)
    
    # 初始化测试器
    tester = AutoRechargeTester()
    
    # 显示初始账户信息
    print("\n💰 初始账户信息:")
    account_info = tester.get_account_info()
    print(account_info)
    
    # 执行压测
    test_start_time = time.time()
    
    with ThreadPoolExecutor(max_workers=LOAD_TEST_CONFIG["concurrency"]) as executor:
        # 提交所有任务
        futures = [
            executor.submit(tester.run_single_recharge, i+1) 
            for i in range(LOAD_TEST_CONFIG["total_requests"])
        ]
        
        # 等待所有任务完成
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as e:
                print(f"⚠️  任务执行异常: {str(e)}")
    
    # 计算统计数据
    test_duration = time.time() - test_start_time
    
    # 显示最终账户信息
    print("\n💰 最终账户信息:")
    final_account_info = tester.get_account_info()
    print(final_account_info)
    
    # 输出压测报告
    print("\n" + "="*60)
    print("📊 压测结果统计报告")
    print("="*60)
    print(f"总请求数: {LOAD_TEST_CONFIG['total_requests']}")
    print(f"成功数: {STATS['success']}")
    print(f"失败数: {STATS['failed']}")
    print(f"成功率: {STATS['success']/max(LOAD_TEST_CONFIG['total_requests'], 1)*100:.2f}%")
    print(f"总耗时: {test_duration:.2f}秒")
    print(f"QPS: {LOAD_TEST_CONFIG['total_requests']/test_duration:.2f} req/s")
    
    if STATS["response_times"]:
        print(f"\n响应时间统计:")
        print(f"平均响应时间: {mean(STATS['response_times']):.2f}秒")
        print(f"响应时间标准差: {stdev(STATS['response_times']):.2f}秒")
        print(f"最快响应时间: {min(STATS['response_times']):.2f}秒")
        print(f"最慢响应时间: {max(STATS['response_times']):.2f}秒")
    
    print("="*60)
    print("🏁 压测完成")

# ==============================================================================
# 【程序入口】
# ==============================================================================
if __name__ == "__main__":
    # 执行压测
    run_load_test()
    
    # 如需单次测试，可取消下面的注释
    # tester = AutoRechargeTester()
    # tester.run_single_recharge(0)