import requests 
import schedule 
import time
from datetime import datetime

# 飞书机器人 Webhook 地址（替换为你的机器人地址）
WEBHOOK_URL = "https://open.feishu.cn/open-apis/bot/v2/hook/fb11a191-d4a1-4f71-80a1-1330afbe7742"
# WEBHOOK_URL = "https://open.feishu.cn/open-apis/bot/v2/hook/bd569c37-ca35-4341-bd51-275293747def"
def send_weekly_reminder():
    """发送周报提醒消息到飞书群"""
    # 消息内容（支持飞书富文本格式，可自定义）
    message = {
        "msg_type": "interactive",
        "card": {
            "config": {
                "wide_screen_mode": True
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        # "content": "⏰ **周报提醒**\n\n各位同学，本周周报提交截止时间为周五 18:00，请及时完成哦～\n\n📝 提交链接：[周报link](https://horizonrobotics.feishu.cn/wiki/LxSXwJ2jUi63S3kiCukcGMXwncd)",
                        "content": f"⏰ remind <at id=\"all\">所有人</at>（{datetime.now().strftime('%H:%M:%S')}）提交周报",
                        "tag": "lark_md"
                    }
                },
                {
                    "tag": "action",
                    "actions": [
                        {
                            "tag": "button",
                            "text": {
                                "content": "立即填写",
                                "tag": "lark_md"
                            },
                            "url": "https://horizonrobotics.feishu.cn/wiki/AZfjwB1t4idlbFkjBGicHNYlnUe",  # 替换为实际提交链接
                            "type": "primary"
                        }
                    ]
                }
            ],
            "header": {
                "title": {
                    "content": "周报提交提醒",
                    "tag": "lark_md"
                }
            },
            "mentioned_info": {
                "user_ids": ["all"]
            }
        }
    }

    try:
        # 发送 POST 请求到飞书机器人 API
        response = requests.post(
            url=WEBHOOK_URL,
            json=message,
            headers={"Content-Type": "application/json"}
        )
        response.raise_for_status()  # 抛出 HTTP 错误
        print(f"[{datetime.now()}] 周报提醒发送成功")
    except Exception as e:
        print(f"[{datetime.now()}] 发送失败：{str(e)}")

def schedule_reminder():
    """设置定时任务"""
    # 默认：每天 10:00 发送提醒（可修改时间，格式：时:分）
    # schedule.every().day.at("10:00").do(send_weekly_reminder)
    # 改为每周一 18:00 发送提醒
    # schedule.every().monday.at("12:00").do(send_weekly_reminder)
    
    # 如果需要快速测试：将上一行替换为下面一行以每分钟触发一次（测试后请恢复为每天触发）
    # 为了快速验证，这里临时使用每10秒触发（测试后请改回每天触发或每分钟触发）
    schedule.every(10).seconds.do(send_weekly_reminder)
    # 如果需要手动立即测试：取消下一行注释（调试时使用，正式运行请注释）
    # send_weekly_reminder()

    print("周报提醒机器人已启动，每周五 10:00 自动发送提醒...")
    try:
        while True:
            schedule.run_pending()  # 运行待执行的任务
            time.sleep(60)  # 每60秒检查一次
    except KeyboardInterrupt:
        print("\n收到中断，正在退出周报提醒机器人...")

 

if __name__ == "__main__":
    schedule_reminder()