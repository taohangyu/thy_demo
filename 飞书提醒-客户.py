import requests
import schedule
import time
from datetime import datetime
import json
import logging

# 配置日志
logging.basicConfig(
    filename='feishu_doc_reminder.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# 加载配置
def load_config():
    try:
        with open('config.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logging.error(f"加载配置文件失败: {str(e)}")
        # 返回默认配置
        return {
            "reminder_time": "10:00",
            "weekdays": [1, 2, 3, 4, 5],  # 周一到周五
            "reminder_message_template": "📢 【每日文档更新提醒】\n📅 日期：{{date}} {{weekday}}\n⏰ 当前时间：{{current_time}}\n🔗 更新链接：{{link_url}}\n⚠️ 请及时更新文档信息，确保团队数据同步",
            "link_url": "http://example.com/doc_update",
            "feishu_webhook_url": "https://open.feishu.cn/open-apis/bot/v2/hook/d75c14ad-d782-489e-8a99-81b511ee4abd",
            "feishu_receiver": "all"
        }

config = load_config()

# 发送文档提醒消息
def send_document_reminder():
    """发送文档填写提醒消息到飞书群"""
    try:
        # 获取当前时间信息
        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        weekday_map = {0: "周日", 1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五", 6: "周六"}
        weekday_str = weekday_map.get(now.weekday(), "")
        current_time_str = now.strftime("%H:%M:%S")
        deadline_str = "今日下班前"
        
        # 渲染消息模板
        message_content = f"📢 【文档更新提醒】\n📅 日期：{date_str} {weekday_str}\n⏰ 当前时间：{current_time_str}\n🔗 更新链接：{config['link_url']}\n⚠️ 截止时间：{deadline_str}\n📝 请及时更新文档信息，确保团队数据同步"
        
        # 构建飞书消息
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
                            "content": message_content,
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
                                "url": config["link_url"],
                                "type": "primary"
                            }
                        ]
                    }
                ],
                "header": {
                    "title": {
                        "content": "📄 文档信息更新提醒",
                        "tag": "lark_md"
                    }
                },
                "mentioned_info": {
                    "user_ids": ["all"] if config["feishu_receiver"] == "all" else []
                }
            }
        }
        
        # 发送请求
        response = requests.post(
            url=config["feishu_webhook_url"],
            json=message,
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        response.raise_for_status()
        
        logging.info("文档提醒发送成功")
        print(f"[{now}] 文档提醒发送成功")
        
    except Exception as e:
        error_msg = f"发送失败：{str(e)}"
        logging.error(error_msg)
        print(f"[{datetime.now()}] {error_msg}")

# 设置定时任务
def schedule_reminder():
    """根据配置设置定时任务"""
    # 获取提醒时间
    reminder_time = config.get("reminder_time", "10:00")
    weekdays = config.get("weekdays", [1, 2, 3, 4, 5])  # 默认周一到周五
    
    # 根据配置的星期设置定时任务
    weekday_map = {
        0: schedule.every().sunday,
        1: schedule.every().monday,
        2: schedule.every().tuesday,
        3: schedule.every().wednesday,
        4: schedule.every().thursday,
        5: schedule.every().friday,
        6: schedule.every().saturday
    }
    
    # 为每个配置的星期设置定时任务
    for day in weekdays:
        if day in weekday_map:
            weekday_map[day].at(reminder_time).do(send_document_reminder)
    
    # 启动时打印配置信息
    weekday_names = {0: "周日", 1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五", 6: "周六"}
    scheduled_days = [weekday_names.get(day, str(day)) for day in weekdays]
    print(f"文档提醒机器人已启动")
    print(f"提醒时间：每天 {reminder_time}")
    print(f"提醒日期：{', '.join(scheduled_days)}")
    print(f"提醒链接：{config['link_url']}")
    print("按 Ctrl+C 停止机器人...")
    
    # 运行定时任务
    try:
        while True:
            schedule.run_pending()
            time.sleep(60)  # 每分钟检查一次
    except KeyboardInterrupt:
        print("\n收到中断信号，正在退出文档提醒机器人...")
        logging.info("机器人已停止")

# 手动测试函数
def test_reminder():
    """手动发送测试提醒"""
    print("正在发送测试提醒...")
    send_document_reminder()

if __name__ == "__main__":
    # 可以选择直接测试或启动定时任务
    test_reminder()  # 测试模式
    # schedule_reminder()  # 定时任务模式
