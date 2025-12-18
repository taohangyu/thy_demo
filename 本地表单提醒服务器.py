import json
import time
import schedule
from datetime import datetime, timedelta
import sqlite3
import threading
from flask import Flask, request, jsonify, render_template_string

# 数据库文件
DB_FILE = "reminder_data.db"

# 初始化数据库
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS reminders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT,
        user_name TEXT,
        reminder_name TEXT,
        target_date TEXT,
        file_link TEXT,
        create_time TEXT,
        is_completed INTEGER DEFAULT 0
    )
    ''')
    conn.commit()
    conn.close()

# 保存提醒数据
def save_reminder(user_id, user_name, reminder_name, target_date, file_link):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    create_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        "INSERT INTO reminders (user_id, user_name, reminder_name, target_date, file_link, create_time) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, user_name, reminder_name, target_date, file_link, create_time)
    )
    conn.commit()
    conn.close()

# 查找需要提醒的事项
def find_due_reminders():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 获取明天的日期
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    
    # 查询明天到期且未完成的提醒
    cursor.execute(
        "SELECT * FROM reminders WHERE target_date = ? AND is_completed = 0",
        (tomorrow,)
    )
    reminders = cursor.fetchall()
    conn.close()
    return reminders

# 获取所有提醒
def get_all_reminders():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM reminders ORDER BY id DESC")
    reminders = cursor.fetchall()
    conn.close()
    return [dict(reminder) for reminder in reminders]

# 处理表单提交
def handle_form_submit(form_data):
    try:
        # 提取表单数据
        reminder_name = form_data.get("reminder_name")
        target_date = form_data.get("target_date")
        file_link = form_data.get("file_link")
        user_id = form_data.get("user_id", "local_user")
        user_name = form_data.get("user_name", "本地用户")
        
        # 验证必填字段
        if not all([reminder_name, target_date, file_link]):
            return {"success": False, "message": "请填写所有必填字段"}
        
        # 验证日期格式
        try:
            datetime.strptime(target_date, "%Y-%m-%d")
        except ValueError:
            return {"success": False, "message": "日期格式不正确，请使用YYYY-MM-DD格式"}
        
        # 保存提醒数据
        save_reminder(user_id, user_name, reminder_name, target_date, file_link)
        
        return {"success": True, "message": f"提醒创建成功！将在{target_date}前一天提醒您"}
    except Exception as e:
        return {"success": False, "message": f"处理失败：{str(e)}"}

# 更新提醒状态
def update_reminder_status(reminder_id, is_completed=1):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("UPDATE reminders SET is_completed = ? WHERE id = ?", (is_completed, reminder_id))
    conn.commit()
    conn.close()

# 设置每日检查提醒的任务
def check_reminders_daily():
    print(f"[{datetime.now()}] 检查是否有需要提醒的事项")
    reminders = find_due_reminders()
    
    for reminder in reminders:
        reminder_data = dict(reminder)
        print(f"[{datetime.now()}] 提醒：{reminder_data['reminder_name']} 给 {reminder_data['user_name']}")
        # 在本地环境中，我们只在控制台打印提醒
        # 实际应用中可以添加邮件或其他本地通知方式

# 启动定时检查任务
def start_scheduler():
    # 每天上午9点检查提醒
    schedule.every().day.at("09:00").do(check_reminders_daily)
    
    # 每小时检查一次，方便测试
    schedule.every(1).hour.do(check_reminders_daily)
    
    print("定时提醒服务已启动")
    while True:
        schedule.run_pending()
        time.sleep(60)

# 创建Flask应用
app = Flask(__name__)

# HTML模板
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>本地表单提醒系统</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            background-color: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            margin-bottom: 20px;
        }
        h1, h2 {
            color: #1890ff;
        }
        .form-group {
            margin-bottom: 15px;
        }
        label {
            display: block;
            margin-bottom: 5px;
            font-weight: bold;
        }
        input, textarea {
            width: 100%;
            padding: 8px;
            border: 1px solid #ddd;
            border-radius: 4px;
            box-sizing: border-box;
        }
        button {
            background-color: #1890ff;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 16px;
        }
        button:hover {
            background-color: #40a9ff;
        }
        .message {
            padding: 10px;
            border-radius: 4px;
            margin-bottom: 15px;
        }
        .success {
            background-color: #f6ffed;
            border: 1px solid #b7eb8f;
            color: #389e0d;
        }
        .error {
            background-color: #fff2f0;
            border: 1px solid #ffccc7;
            color: #cf1322;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }
        th, td {
            border: 1px solid #ddd;
            padding: 8px;
            text-align: left;
        }
        th {
            background-color: #f0f0f0;
        }
        .completed {
            text-decoration: line-through;
            color: #888;
        }
        .action-btn {
            padding: 5px 10px;
            font-size: 14px;
            margin-right: 5px;
        }
        .primary-btn {
            background-color: #1890ff;
        }
        .default-btn {
            background-color: #f5f5f5;
            color: #333;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>本地表单提醒系统</h1>
        {% if message %}
        <div class="message {{ 'success' if success else 'error' }}">{{ message }}</div>
        {% endif %}
        
        <h2>创建新提醒</h2>
        <form action="/submit" method="post">
            <div class="form-group">
                <label for="user_name">用户名称</label>
                <input type="text" id="user_name" name="user_name" value="本地用户" required>
            </div>
            <div class="form-group">
                <label for="reminder_name">提醒名称 *</label>
                <input type="text" id="reminder_name" name="reminder_name" placeholder="请输入提醒事项的名称" required>
            </div>
            <div class="form-group">
                <label for="target_date">使用日期 *</label>
                <input type="date" id="target_date" name="target_date" required>
            </div>
            <div class="form-group">
                <label for="file_link">文件链接 *</label>
                <input type="text" id="file_link" name="file_link" placeholder="请输入文件的访问链接" required>
            </div>
            <button type="submit">提交</button>
        </form>
    </div>
    
    <div class="container">
        <h2>所有提醒事项</h2>
        <table>
            <tr>
                <th>ID</th>
                <th>用户</th>
                <th>提醒名称</th>
                <th>截止日期</th>
                <th>文件链接</th>
                <th>创建时间</th>
                <th>状态</th>
                <th>操作</th>
            </tr>
            {% for reminder in reminders %}
            <tr>
                <td>{{ reminder.id }}</td>
                <td>{{ reminder.user_name }}</td>
                <td class="{{ 'completed' if reminder.is_completed else '' }}">{{ reminder.reminder_name }}</td>
                <td>{{ reminder.target_date }}</td>
                <td><a href="{{ reminder.file_link }}" target="_blank">查看链接</a></td>
                <td>{{ reminder.create_time }}</td>
                <td>{{ '已完成' if reminder.is_completed else '未完成' }}</td>
                <td>
                    {% if not reminder.is_completed %}
                    <form action="/complete" method="post" style="display: inline;">
                        <input type="hidden" name="id" value="{{ reminder.id }}">
                        <button type="submit" class="action-btn primary-btn">标记完成</button>
                    </form>
                    {% endif %}
                </td>
            </tr>
            {% endfor %}
        </table>
    </div>
    
    <div class="container">
        <h2>系统日志</h2>
        <pre id="logs">加载中...</pre>
    </div>
    
    <script>
        // 自动刷新日志
        function refreshLogs() {
            fetch('/logs')
                .then(response => response.text())
                .then(data => {
                    document.getElementById('logs').textContent = data;
                    setTimeout(refreshLogs, 5000); // 每5秒刷新一次
                });
        }
        
        // 页面加载完成后开始刷新日志
        window.onload = function() {
            refreshLogs();
        };
    </script>
</body>
</html>
'''

# 主页路由
@app.route('/')
def index():
    reminders = get_all_reminders()
    return render_template_string(HTML_TEMPLATE, reminders=reminders)

# 处理表单提交
@app.route('/submit', methods=['POST'])
def submit_form():
    form_data = request.form.to_dict()
    result = handle_form_submit(form_data)
    reminders = get_all_reminders()
    return render_template_string(HTML_TEMPLATE, reminders=reminders, message=result['message'], success=result['success'])

# 标记提醒为完成
@app.route('/complete', methods=['POST'])
def complete_reminder():
    reminder_id = request.form.get('id')
    try:
        update_reminder_status(reminder_id, 1)
        message = "提醒已标记为完成"
        success = True
    except Exception as e:
        message = f"处理失败：{str(e)}"
        success = False
    
    reminders = get_all_reminders()
    return render_template_string(HTML_TEMPLATE, reminders=reminders, message=message, success=success)

# 获取日志
@app.route('/logs')
def get_logs():
    try:
        with open('reminder.log', 'r', encoding='utf-8') as f:
            return f.read()
    except:
        return "暂无日志信息"

# 主函数
def main():
    # 初始化数据库
    init_db()
    print("数据库初始化完成")
    print(f"数据库文件：{DB_FILE}")
    
    # 启动定时检查的线程
    scheduler_thread = threading.Thread(target=start_scheduler, daemon=True)
    scheduler_thread.start()
    
    print("本地表单提醒系统已启动")
    print("========================================")
    print("使用说明：")
    print("1. 请访问 http://localhost:4040 创建提醒")
    print("2. 填写提醒名称、使用日期和文件链接")
    print("3. 系统将在截止日期前一天在控制台显示提醒")
    print("4. 您也可以在网页界面手动标记提醒为完成")
    print("========================================")
    print("服务运行在: http://localhost:4040")
    print("按 Ctrl+C 停止服务")
    
    try:
        # 启动Flask Web服务器
        app.run(host='0.0.0.0', port=4040, debug=True)
    except KeyboardInterrupt:
        print("服务已停止")

if __name__ == "__main__":
    main()