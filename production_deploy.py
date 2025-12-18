#!/usr/bin/env python3
"""
飞书表单提醒机器人 - 生产环境部署入口文件

此文件用于在生产环境中使用WSGI服务器部署Flask应用。
推荐使用Gunicorn作为WSGI服务器，例如：
gunicorn -w 4 -b 0.0.0.0:4042 production_deploy:app
"""

# 导入必要的模块
import os
import sys

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 导入主应用
from 飞书表单提醒机器人 import app

# 配置生产环境设置
if __name__ == "__main__":
    # 注意：在生产环境中，这不应该被直接运行
    # 而是通过Gunicorn或其他WSGI服务器调用
    print("警告: 请使用WSGI服务器(如Gunicorn)启动生产环境应用")
    print("示例: gunicorn -w 4 -b 0.0.0.0:4042 production_deploy:app")
    # 可以设置生产环境参数
    app.config['DEBUG'] = False
    app.config['ENV'] = 'production'
    # 启动服务器（仅用于测试）
    app.run(host='0.0.0.0', port=4042, debug=False)