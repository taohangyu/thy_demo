from flask import Flask, request
import datetime
import json
import re

# 创建最简化的Flask应用
app = Flask(__name__)

# 专用的验证处理函数
@app.route('/webhook', methods=['GET', 'POST'])
def verify_only():
    try:
        timestamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        
        # 记录所有请求详情
        print(f"[{timestamp}] 收到请求: {request.method} {request.url}")
        print(f"[{timestamp}] 请求头:")
        for key, value in request.headers.items():
            print(f"[{timestamp}]   {key}: {value}")
        print(f"[{timestamp}] URL参数: {dict(request.args)}")
        
        # 1. 处理GET请求的challenge
        if request.method == 'GET' and 'challenge' in request.args:
            challenge = request.args['challenge']
            print(f"[{timestamp}] GET方式收到challenge: {challenge}")
            # 使用字符串格式化确保严格的JSON格式
            response = '{{"challenge":"{}"}}'.format(challenge.replace('"', '\\"'))
            print(f"[{timestamp}] GET响应: {response}")
            return response, 200, {'Content-Type':'application/json'}
        
        # 2. 处理POST请求
        if request.method == 'POST':
            print(f"[{timestamp}] POST数据长度: {len(request.data)}字节")
            print(f"[{timestamp}] POST原始数据: {request.data[:1000]}")
            
            # 尝试多种方式提取challenge
            # 方式1: 标准JSON解析
            try:
                if request.is_json:
                    data = request.json
                    if 'challenge' in data:
                        challenge = str(data['challenge'])
                        print(f"[{timestamp}] JSON方式提取challenge: {challenge}")
                        response = '{{"challenge":"{}"}}'.format(challenge.replace('"', '\\"'))
                        print(f"[{timestamp}] JSON响应: {response}")
                        return response, 200, {'Content-Type':'application/json'}
            except Exception as e:
                print(f"[{timestamp}] JSON解析异常: {str(e)}")
            
            # 方式2: 从原始数据中提取
            try:
                raw_data = request.data.decode('utf-8', errors='ignore')
                # 使用正则表达式匹配各种可能的challenge格式
                match = re.search(r'["\']challenge["\']\s*:\s*["\']([^"\']*)["\']', raw_data)
                if match:
                    challenge = match.group(1)
                    print(f"[{timestamp}] 正则提取challenge: {challenge}")
                    response = '{{"challenge":"{}"}}'.format(challenge.replace('"', '\\"'))
                    print(f"[{timestamp}] 正则响应: {response}")
                    return response, 200, {'Content-Type':'application/json'}
            except Exception as e:
                print(f"[{timestamp}] 正则提取异常: {str(e)}")
            
            # 如果没有找到challenge，返回基本响应
            print(f"[{timestamp}] 未找到challenge参数")
            return '{"status":"received"}', 200, {'Content-Type':'application/json'}
        
        # 默认响应
        return '{"status":"ok"}', 200, {'Content-Type':'application/json'}
    
    except Exception as e:
        error_time = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        print(f"[{error_time}] 处理异常: {str(e)}")
        # 即使出错，也要返回合法的JSON
        return '{"error":"server_error"}', 500, {'Content-Type':'application/json'}

if __name__ == '__main__':
    print("===== 飞书Webhook验证测试服务 =====")
    print("此服务仅用于处理飞书平台的webhook验证请求")
    print("Webhook URL: http://10.112.12.251:4043/webhook")
    print("使用说明:")
    print("1. 在飞书开发者平台配置此URL进行验证")
    print("2. 查看控制台日志了解请求详情")
    print("按 Ctrl+C 停止服务")
    print("====================================")
    
    # 使用不同端口避免冲突
    app.run(host='0.0.0.0', port=4043, debug=True)