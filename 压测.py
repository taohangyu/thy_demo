import requests
import threading
import time
from concurrent.futures import ThreadPoolExecutor

# 压测配置
API_URLS = [
    "https://robogo-fat.d-robotics.cc/api/artificerApi/desktop",
    "https://robogo-fat.d-robotics.cc/api/dcloudUserApi/user/userAndOrg"
]  # 多个接口URL列表
THREAD_COUNT = 10  # 每个接口的并发线程数
REQUESTS_PER_THREAD = 100  # 每个线程发送的请求数

# 统计指标（按接口分组）
stats = {}
lock = threading.Lock()

def send_request(api_url):
    session = requests.Session()  # 复用连接，提升性能
    for _ in range(REQUESTS_PER_THREAD):
        try:
            start_time = time.time()
            response = session.get(api_url)
            end_time = time.time()
            
            with lock:  # 线程安全统计
                if api_url not in stats:
                    stats[api_url] = {
                        'success': 0,
                        'fail': 0,
                        'total_time': 0
                    }
                
                if response.status_code == 200:
                    stats[api_url]['success'] += 1
                else:
                    stats[api_url]['fail'] += 1
                stats[api_url]['total_time'] += (end_time - start_time) * 1000  # 毫秒
        except Exception as e:
            with lock:
                if api_url not in stats:
                    stats[api_url] = {
                        'success': 0,
                        'fail': 0,
                        'total_time': 0
                    }
                stats[api_url]['fail'] += 1

if __name__ == "__main__":
    start_time = time.time()
    
    # 准备所有任务：为每个接口创建指定数量的线程
    all_tasks = []
    for api_url in API_URLS:
        all_tasks.extend([api_url] * THREAD_COUNT)
    
    with ThreadPoolExecutor(max_workers=len(all_tasks)) as executor:
        executor.map(send_request, all_tasks)
    
    total_time = time.time() - start_time
    total_requests = 0
    total_success = 0
    total_fail = 0
    total_response_time = 0
    
    print(f"===== 压测总结果 =====")
    
    # 按接口输出结果
    for api_url, api_stats in stats.items():
        api_total_requests = api_stats['success'] + api_stats['fail']
        api_success_rate = api_stats['success'] / api_total_requests * 100 if api_total_requests > 0 else 0
        api_avg_time = api_stats['total_time'] / api_stats['success'] if api_stats['success'] > 0 else 0
        api_qps = api_total_requests / total_time if total_time > 0 else 0
        
        print(f"\n接口：{api_url}")
        print(f"  请求数：{api_total_requests}")
        print(f"  成功数：{api_stats['success']} | 失败数：{api_stats['fail']} | 成功率：{api_success_rate:.2f}%")
        print(f"  QPS：{api_qps:.2f}")
        print(f"  平均响应时间：{api_avg_time:.2f}ms")
        
        # 累计总结果
        total_requests += api_total_requests
        total_success += api_stats['success']
        total_fail += api_stats['fail']
        total_response_time += api_stats['total_time']
    
    # 输出总结果
    total_success_rate = total_success / total_requests * 100 if total_requests > 0 else 0
    total_avg_time = total_response_time / total_success if total_success > 0 else 0
    total_qps = total_requests / total_time if total_time > 0 else 0
    
    print(f"\n===== 综合结果 =====")
    print(f"总请求数：{total_requests}")
    print(f"总成功数：{total_success} | 总失败数：{total_fail} | 总成功率：{total_success_rate:.2f}%")
    print(f"总耗时：{total_time:.2f}秒 | 总QPS：{total_qps:.2f}")
    print(f"平均响应时间：{total_avg_time:.2f}ms")
import requests
import threading
import time
from concurrent.futures import ThreadPoolExecutor

# 压测配置
API_URL = "https://robogo-fat.d-robotics.cc/api/artificerApi/desktop"
THREAD_COUNT = 10  # 并发线程数
REQUESTS_PER_THREAD = 10  # 每个线程发送的请求数

# 统计指标
success_count = 0
fail_count = 0
total_response_time = 0
lock = threading.Lock()

def send_request():
    global success_count, fail_count, total_response_time
    session = requests.Session()  # 复用连接，提升性能
    for _ in range(REQUESTS_PER_THREAD):
        try:
            start_time = time.time()
            # 发送请求（替换为你的请求方式）
            response = session.get(API_URL)
            end_time = time.time()
            
            with lock:  # 线程安全统计
                if response.status_code == 200:
                    success_count += 1
                else:
                    fail_count += 1
                total_response_time += (end_time - start_time) * 1000  # 毫秒
        except Exception as e:
            with lock:
                fail_count += 1

if __name__ == "__main__":
    start_time = time.time()
    
    # 启动线程池
    with ThreadPoolExecutor(max_workers=THREAD_COUNT) as executor:
        executor.map(send_request, range(THREAD_COUNT))
    
    # 计算结果
    total_time = time.time() - start_time
    total_requests = THREAD_COUNT * REQUESTS_PER_THREAD
    avg_response_time = total_response_time / success_count if success_count > 0 else 0
    
    print(f"===== 压测结果 =====")
    print(f"总请求数：{total_requests}")
    print(f"成功数：{success_count} | 失败数：{fail_count} | 成功率：{success_count/total_requests*100:.2f}%")
    print(f"总耗时：{total_time:.2f}秒 | QPS：{total_requests/total_time:.2f}")
    print(f"平均响应时间：{avg_response_time:.2f}ms")