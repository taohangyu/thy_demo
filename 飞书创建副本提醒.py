import requests
import schedule
import time
from flask import Flask, request, jsonify
from datetime import datetime
from dateutil import parser
import hmac
import hashlib
import json

# -------------------------- 配置参数（替换为你的信息） --------------------------
APP_ID = "cli_a99b1b8fc660100e"  # 飞书应用App ID
APP_SECRET = "gA4olzT4LjCNQrwEyqn55cXi6FUg7hz8"  # 飞书应用App Secret
ENCRYPT_KEY = "2T6d5gcv9MnPHdCnBztdgednqnmF78tp"  # 飞书事件订阅的「加密密钥」
WEBHOOK_URL = "https://open.feishu.cn/open-apis/bot/v2/hook/xxxxxx"  # 群机器人Webhook
CALLBACK_PORT = 5000  # 本地HTTP服务端口（需与ngrok映射一致）
# -----------------------------------------------------------------------------------

app = Flask(__name__)

def verify_callback(signature, timestamp, nonce, body):
    """验证飞书回调的合法性（防止恶意请求）"""
    # 拼接参数：timestamp + nonce + 加密密钥 + 回调体
    sign_str = f"{timestamp}{nonce}{ENCRYPT_KEY}{body}"
    # 计算HMAC-SHA256签名
    signature_calculated = hmac.new(
        ENCRYPT_KEY.encode("utf-8"),
        sign_str.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    # 对比签名（大小写不敏感）
    return signature_calculated.lower() == signature.lower()

def parse_reminder_command(text, sender_name):
    """解析用户指令：提取提醒时间和内容（指令格式：@机器人 时间 内容）"""
    # 移除@机器人的标签（飞书消息中@机器人会显示为<at user_id="机器人ID">机器人名称</at>）
    import re
    # 正则匹配并移除@机器人标签
    text_clean = re.sub(r'<at user_id="[^"]+">.*?</at>', "", text).strip()
    if not text_clean:
        return None, None, "指令格式错误！请输入：@机器人 提醒时间 提醒内容（示例：@机器人 明天10点 提交周报）"
    
    # 尝试解析时间（支持自然语言：如「今天18:00」「明天9点30分」「周五15:00」）
    try:
        # 分割时间和内容（第一个能解析为时间的部分作为提醒时间，后面作为内容）
        words = text_clean.split()
        time_str = ""
        content = ""
        for i, word in enumerate(words):
            try:
                # 拼接单词尝试解析时间（如「明天」+「10点」→「明天10点」）
                time_str += word + " "
                # 解析时间（自动识别自然语言）
                reminder_time = parser.parse(time_str.strip(), fuzzy=True)
                # 时间必须在当前时间之后
                if reminder_time > datetime.now():
                    content = " ".join(words[i+1:])
                    if not content:
                        return None, None, "请补充提醒内容（示例：@机器人 明天10点 提交周报）"
                    return reminder_time, content, None
            except:
                continue
        # 未解析到有效时间
        return None, None, "未识别到有效提醒时间！支持格式：今天18:00、明天9点、周五15:30"
    except Exception as e:
        return None, None, f"指令解析失败：{str(e)}"

def send_reminder_to_user(content, sender_name, group_id):
    """到点发送提醒消息（@指定用户）"""
    # 飞书@个人的标签格式：<at user_id="用户open_id">用户名</at>（需通过用户名称获取open_id，简化版用用户名提示）
    # 简化版：直接@用户名（群内可识别）
    message = {
        "msg_type": "interactive",
        "card": {
            "header": {"title": {"content": "⏰ 提醒通知", "tag": "lark_md"}},
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "content": f"<at>{sender_name}</at> 你设置的提醒已到期：\n\n📝 提醒内容：{content}",
                        "tag": "lark_md"
                    }
                }
            ]
        }
    }
    try:
        requests.post(WEBHOOK_URL, json=message, headers={"Content-Type": "application/json"}, timeout=10)
        print(f"提醒发送成功：{sender_name} - {content}")
    except Exception as e:
        print(f"提醒发送失败：{str(e)}")

def add_timed_task(reminder_time, content, sender_name):
    """动态添加定时任务"""
    # 计算当前时间与提醒时间的时间差（秒）
    time_diff = (reminder_time - datetime.now()).total_seconds()
    if time_diff <= 0:
        return False, "提醒时间必须在当前时间之后"
    
    # 用schedule添加定时任务（at_time格式："HH:MM:SS"）
    at_time = reminder_time.strftime("%H:%M:%S")
    # 若提醒时间是今天，直接按时间添加；若不是今天，按日期+时间添加（schedule支持指定日期）
    if reminder_time.date() == datetime.now().date():
        schedule.at(at_time).do(send_reminder_to_user, content, sender_name)
    else:
        date_str = reminder_time.strftime("%Y-%m-%d")
        schedule.at(f"{date_str} {at_time}").do(send_reminder_to_user, content, sender_name)
    
    return True, f"提醒设置成功！将在 {reminder_time.strftime('%Y-%m-%d %H:%M')} 通知你"

@app.route("/callback", methods=["POST"])
def callback():
    """飞书回调接收接口"""
    # 1. 获取回调参数
    signature = request.headers.get("X-Lark-Signature")
    timestamp = request.headers.get("X-Lark-Timestamp")
    nonce = request.headers.get("X-Lark-Nonce")
    body = request.data.decode("utf-8")
    data = json.loads(body)
    
    # 2. 验证回调合法性（飞书回调验证）
    if not verify_callback(signature, timestamp, nonce, body):
        return jsonify({"code": 403, "msg": "签名验证失败"}), 403
    
    # 3. 处理飞书的「挑战验证」（首次配置回调时触发）
    if "challenge" in data:
        return jsonify({"challenge": data["challenge"]}), 200
    
    # 4. 处理群消息事件
    event = data.get("event", {})
    if event.get("type") == "message" and event.get("message_type") == "text":
        # 获取消息内容、发送者名称、群ID
        message_text = event.get("content", "")
        sender_name = event.get("sender", {}).get("sender_name", "未知用户")
        group_id = event.get("group_id", "")
        
        # 检查消息是否@了机器人（飞书消息中@机器人会包含机器人的user_id）
        robot_user_id = "cli_xxxxxx"  # 替换为你的机器人user_id（在飞书开发者后台「凭证与基础信息」中查看）
        if robot_user_id not in message_text:
            return jsonify({"code": 200, "msg": "未@机器人，忽略"}), 200
        
        # 5. 解析指令并设置提醒
        reminder_time, content, err_msg = parse_reminder_command(message_text, sender_name)
        if err_msg:
            # 回复错误提示
            reply_msg = {"msg_type": "text", "content": {"text": f"<at>{sender_name}</at> {err_msg}"}}
            requests.post(WEBHOOK_URL, json=reply_msg, headers={"Content-Type": "application/json"})
            return jsonify({"code": 200, "msg": err_msg}), 200
        
        # 6. 添加定时任务并回复结果
        success, result_msg = add_timed_task(reminder_time, content, sender_name)
        reply_msg = {"msg_type": "text", "content": {"text": f"<at>{sender_name}</at> {result_msg}"}}
        requests.post(WEBHOOK_URL, json=reply_msg, headers={"Content-Type": "application/json"})
    
    return jsonify({"code": 200, "msg": "处理成功"}), 200

def run_scheduler():
    """启动定时任务调度器（独立线程，避免阻塞HTTP服务）"""
    while True:
        schedule.run_pending()
        time.sleep(1)

if __name__ == "__main__":
    # 启动定时任务线程
    import threading
    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()
    
    # 启动Flask HTTP服务（接收飞书回调）
    print(f"机器人已启动，回调服务端口：{CALLBACK_PORT}")
    print(f"回调地址（需配置到飞书后台）：https://xxx.ngrok.io/callback")  # 替换为你的ngrok公网地址
    app.run(host="0.0.0.0", port=CALLBACK_PORT, debug=False)