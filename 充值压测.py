#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动充值压测脚本 - 集成验证码API自动获取
功能：用户检查→发送验证码→API获取验证码→提交充值→查询结果→并发压测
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
BASE_URL = "https://robogo-dev.d-robotics.cc/api"
AUTH_TOKEN = "eyJhbGciOiJSUzI1NiIsImtpZCI6Inl4LXl5ZHMta2V5IiwidHlwIjoiSldUIn0.eyJ1c2VyX2lkIjoiM2QxMzQ4NzItM2M0OC00ZmMxLTliODctNjc3YmRlZjBhM2I0IiwidXNlcm5hbWUiOiJ0YW9oYW5neXUxIiwiaXNzIjoidXNlci1jZW50ZXIiLCJzdWIiOiJ0YW9oYW5neXUxIiwiZXhwIjoxNzY0MzIxNDcxLCJuYmYiOjE3NjM3MTY2NzEsImlhdCI6MTc2MzcxNjY3MX0.UWY_pnRkBKEo9aiH-JhU5uuzytlh3ljHD4cMsGXduDq9yijebCY8cjT9B8mazsUK3V5PY3izVvXLb6ypCIDN9KB4hx5ghCTeNC-mcvI2vr-V4dRKQo6XaGP0GgkJF_HJhQrJFVwkmHI-zJtJ85Cl7eP7vAyWy4rSPiFdrbJrU5ohjLVx2ZBEpq5MKkOaOqyZL58TN6XH924YfLVdBgwkwifAUEFIpoATCWOFXQ0fcrlA8Bq8fiQx2o4QWENKuohO4yhSCa-5859YyGazguKcZqssYdJ15oKr4K1fw5iHtes3-l-37BKZ0RKCK0hek_yhO1XKFfYuSvgDAXq2SdZM0w"
USERNAME = "taohangyu1"
RECHARGE_AMOUNT = 1
DESCRIPTION = f"{USERNAME}充值{RECHARGE_AMOUNT}个地瓜"

# 验证码API配置
VERIFICATION_CODE_API = {
    "url": "https://your-verification-code-api.com/get-code",  # 替换为实际API地址
    "method": "POST",  # GET/POST
    "headers": {
        "Authorization": "Bearer your-api-token",  # 替换为实际认证信息
        "Content-Type": "application/json"
    },
    "params": {
        "phone": "13687224936",  # 接收验证码的手机号
        "username": USERNAME,
        "timeout": 30
    },
    "max_retry": 5,
    "retry_interval": 2
}

# 压测配置
CONCURRENCY = 5  # 并发线程数
TOTAL_REQUESTS = 10  # 总请求数
WAIT_BEFORE_GET_CODE = 2  # 发送验证码后等待时间（秒）

# ==============================================================================
# 【全局变量】- 无需修改
# ==============================================================================
# 请求头模板
REQUEST_HEADERS = {
    "Authorization": f"Bearer {AUTH_TOKEN}",
    "Pragma": "no-cache",
    "SourceApp": "artificer",
    "Content-Type": "application/json"
}

# 线程安全的统计数据
STATS = {
    "success": 0,
    "failed": 0,
    "response_times": [],
    "lock": threading.Lock()
}

# ==============================================================================
# 【功能函数】
# ==============================================================================
def api_request(method: str, url: str, headers: dict = None, params: dict = None, json: dict = None) -> Tuple[bool, dict]:
    """通用API请求函数"""
    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, params=params, timeout=15)
        else:
            response = requests.post(url, headers=headers, json=json, timeout=15)
        
        return response.status_code == 200, response.json() if response.text else {}
    except Exception as e:
        print(f"API请求异常: {e}")
        return False, {"error": str(e)}

def check_user_exists(username: str) -> bool:
    """检查用户是否存在"""
    url = f"{BASE_URL}/dcloudUserApi/user/checkArtificer"
    success, _ = api_request("POST", url, REQUEST_HEADERS, json={"usernames": [username]})
    return success

def send_recharge_code(username: str, amount: int) -> Tuple[bool, str]:
    """发送充值验证码"""
    url = f"{BASE_URL}/artificerApi/agent/recharge/send-code"
    idempotent_key = str(uuid.uuid4())
    data = {
        "idempotent_key": idempotent_key,
        "orders": [{"username": username, "amount": amount}],
        "description": DESCRIPTION
    }
    success, _ = api_request("POST", url, REQUEST_HEADERS, json=data)
    return success, idempotent_key

def get_verification_code() -> str:
    """从API获取验证码"""
    config = VERIFICATION_CODE_API
    retry_count = 0
    
    while retry_count < config["max_retry"]:
        try:
            if config["method"].upper() == "GET":
                success, result = api_request("GET", config["url"], config["headers"], params=config["params"])
            else:
                success, result = api_request("POST", config["url"], config["headers"], json=config["params"])
            
            if success:
                # 多种验证码提取方式
                code = None
                # 方式1: 直接返回code字段
                if "code" in result:
                    code = str(result["code"])
                elif "verification_code" in result:
                    code = str(result["verification_code"])
                elif "data" in result:
                    code = str(result["data"].get("code", result["data"].get("verification_code", "")))
                # 方式2: 从短信内容中提取6位数字
                elif "content" in result or "message" in result:
                    content = result.get("content", "") or result.get("message", "")
                    match = re.search(r'(\d{4,6})', content)
                    if match:
                        code = match.group(1)
                
                if code and len(code) >= 4:
                    print(f"✅ 获取到验证码: {code}")
                    return code
            
            print(f"❌ 获取验证码失败: {result}")
            
        except Exception as e:
            print(f"❌ 获取验证码异常: {e}")
        
        retry_count += 1
        print(f"🔄 重试获取验证码 ({retry_count}/{config['max_retry']})...")
        time.sleep(config["retry_interval"] + random.uniform(0, 1))
    
    raise Exception(f"❌ 验证码获取失败（超过{config['max_retry']}次重试）")

def submit_recharge(idempotent_key: str, username: str, amount: int, code: str) -> Tuple[bool, str]:
    """提交充值请求"""
    url = f"{BASE_URL}/artificerApi/agent/recharge/batch"
    data = {
        "idempotent_key": idempotent_key,
        "orders": [{"username": username, "amount": amount}],
        "description": DESCRIPTION,
        "verification_code": code
    }
    success, result = api_request("POST", url, REQUEST_HEADERS, json=data)
    batch_id = result.get("batch_id") or result.get("id", "") if success else ""
    return success, batch_id

def check_recharge_status(batch_id: str) -> bool:
    """检查充值状态"""
    if not batch_id:
        return False
    url = f"{BASE_URL}/artificerApi/agent/recharge/batch/{batch_id}"
    success, result = api_request("GET", url, REQUEST_HEADERS)
    if success:
        # 根据实际返回的状态判断
        return result.get("status") == "success" or result.get("code") == 0 or result.get("success") is True
    return False

def get_account_balance() -> Dict:
    """获取账户余额"""
    url = f"{BASE_URL}/artificerApi/account"
    _, result = api_request("GET", url, REQUEST_HEADERS)
    return result

# ==============================================================================
# 【压测核心】
# ==============================================================================
def recharge_workflow(task_id: int) -> None:
    """单次充值工作流"""
    start_time = time.time()
    try:
        print(f"\n📌 任务{task_id}开始执行充值流程")
        
        # 1. 检查用户
        if not check_user_exists(USERNAME):
            raise Exception("用户检查失败")
        print(f"✅ 任务{task_id}用户检查通过")
        
        # 2. 发送验证码
        send_success, idempotent_key = send_recharge_code(USERNAME, RECHARGE_AMOUNT)
        if not send_success:
            raise Exception("发送验证码失败")
        print(f"✅ 任务{task_id}验证码发送成功 (ID: {idempotent_key[:8]}...)")
        
        # 3. 等待验证码发送
        time.sleep(WAIT_BEFORE_GET_CODE + random.uniform(0, 1))
        
        # 4. 获取验证码
        code = get_verification_code()
        
        # 5. 提交充值
        recharge_success, batch_id = submit_recharge(idempotent_key, USERNAME, RECHARGE_AMOUNT, code)
        if not recharge_success:
            raise Exception("提交充值失败")
        print(f"✅ 任务{task_id}充值请求提交成功 (批次ID: {batch_id})")
        
        # 6. 检查充值结果
        if not check_recharge_status(batch_id):
            raise Exception("充值状态验证失败")
        print(f"✅ 任务{task_id}充值成功完成")
        
        # 更新统计（线程安全）
        with STATS["lock"]:
            STATS["success"] += 1
            STATS["response_times"].append(time.time() - start_time)
            
    except Exception as e:
        print(f"❌ 任务{task_id}执行失败: {e}")
        with STATS["lock"]:
            STATS["failed"] += 1

def run_load_test():
    """执行压测"""
    print("🚀 开始充值压测")
    print(f"📊 配置: 并发数={CONCURRENCY}, 总请求数={TOTAL_REQUESTS}")
    print("="*60)
    
    # 记录开始时间
    test_start = time.time()
    
    # 执行并发任务
    with ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
        futures = [executor.submit(recharge_workflow, i+1) for i in range(TOTAL_REQUESTS)]
        
        # 等待所有任务完成
        for future in as_completed(futures):
            future.result()
    
    # 计算总耗时
    test_duration = time.time() - test_start
    
    # 输出统计报告
    print("\n" + "="*60)
    print("📊 压测结果统计")
    print("="*60)
    print(f"总请求数: {TOTAL_REQUESTS}")
    print(f"成功数: {STATS['success']}")
    print(f"失败数: {STATS['failed']}")
    print(f"成功率: {STATS['success']/max(TOTAL_REQUESTS, 1)*100:.2f}%")
    print(f"总耗时: {test_duration:.2f}秒")
    print(f"QPS: {TOTAL_REQUESTS/test_duration:.2f} req/s")
    
    if STATS["response_times"]:
        print(f"\n响应时间统计:")
        print(f"平均响应时间: {mean(STATS['response_times']):.2f}秒")
        print(f"响应时间标准差: {stdev(STATS['response_times']):.2f}秒")
        print(f"最快响应时间: {min(STATS['response_times']):.2f}秒")
        print(f"最慢响应时间: {max(STATS['response_times']):.2f}秒")
    
    # 输出最终账户信息
    print("\n💰 最终账户信息:")
    account_info = get_account_balance()
    print(account_info)
    print("="*60)

# ==============================================================================
# 【主程序】
# ==============================================================================
if __name__ == "__main__":
    # 执行压测
    run_load_test()
    
    # 可选：执行单次测试
    # recharge_workflow(0)