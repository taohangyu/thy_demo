# 飞书表单提醒机器人 - 部署指南

## 开发环境 vs 生产环境

当前系统正在使用Flask的内置开发服务器运行，这会显示以下警告：
```
WARNING: This is a development server. Do not use it in a production deployment. Use a production WSGI server instead.
```

这个警告是因为Flask的内置开发服务器存在以下限制：
- 性能较差，不适合高并发访问
- 缺乏安全防护机制
- 没有自动重启和负载均衡功能
- 不支持多线程处理

## 生产环境部署步骤

### 1. 安装生产环境依赖

```bash
cd /Users/d-robotics/pc/demo
.venv/bin/pip install -r requirements.txt
```

### 2. 使用Gunicorn启动服务

```bash
# 进入虚拟环境
cd /Users/d-robotics/pc/demo

# 使用4个工作进程启动服务
.venv/bin/gunicorn -w 4 -b 0.0.0.0:4042 production_deploy:app

# 或者使用后台模式启动
.venv/bin/gunicorn -w 4 -b 0.0.0.0:4042 production_deploy:app --daemon
```

### 3. 配置参数说明

- `-w 4`: 启动4个工作进程，可以根据服务器CPU核心数调整
- `-b 0.0.0.0:4042`: 绑定所有网络接口的4042端口
- `--daemon`: 后台运行模式

### 4. 监控和管理

```bash
# 查看进程
ps aux | grep gunicorn

# 停止服务
pkill gunicorn
```

## 高级配置选项

### 1. 使用Supervisor管理进程

可以使用Supervisor确保服务在崩溃后自动重启：

```bash
# 安装Supervisor
sudo pip install supervisor

# 生成配置文件
sudo echo_supervisord_conf > /etc/supervisord.conf

# 编辑配置文件，添加以下内容
sudo nano /etc/supervisord.conf
```

在配置文件末尾添加：

```
[program:feishu_reminder_bot]
command=/Users/d-robotics/pc/demo/.venv/bin/gunicorn -w 4 -b 0.0.0.0:4042 production_deploy:app
directory=/Users/d-robotics/pc/demo
user=your_username
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/Users/d-robotics/pc/demo/reminder_bot.log
```

### 2. 使用Nginx作为反向代理

对于更复杂的生产环境，可以使用Nginx作为前端反向代理，提供SSL终止、负载均衡等功能。

## 注意事项

1. 生产环境中务必将`DEBUG`模式设置为`False`
2. 定期备份数据库文件`reminder_data.db`
3. 考虑设置日志轮转，避免日志文件过大
4. 定期更新依赖包到最新版本以获取安全修复

## 性能优化建议

1. 根据服务器资源调整工作进程数量
2. 考虑使用连接池优化数据库连接
3. 对于高频访问的数据，可以添加缓存层
4. 定期清理过期的提醒数据

---

按照上述步骤部署后，系统将能够稳定地运行在生产环境中，不再显示开发服务器的警告信息。