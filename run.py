#!/usr/bin/env python3
"""
热搜爬虫系统启动脚本
"""
import os
import sys
import argparse
import asyncio
import uvicorn
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

def start_web_server():
    """启动Web服务器"""
    port = int(os.getenv("API_PORT", 8000))
    debug = os.getenv("DEBUG", "True").lower() == "true"
    
    print(f"🚀 启动热搜爬虫系统...")
    print(f"📍 访问地址: http://localhost:{port}")
    print(f"🔧 调试模式: {'开启' if debug else '关闭'}")
    
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=port,
        reload=debug,
        log_level="info"
    )

def start_scheduler_only():
    """仅启动调度器（不启动Web服务）"""
    from scheduler import start_scheduler, run_immediate_scrape
    import time
    import signal
    
    def signal_handler(sig, frame):
        print('\n正在停止调度器...')
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    print("🤖 启动热搜抓取调度器...")
    start_scheduler()
    
    # 立即执行一次抓取
    print("📥 执行初始数据抓取...")
    asyncio.run(run_immediate_scrape())
    
    print("⏰ 定时任务已开始，每5分钟抓取一次")
    print("按 Ctrl+C 停止")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n调度器已停止")

def run_single_scrape():
    """执行单次抓取"""
    from scheduler import run_immediate_scrape
    
    print("📥 开始执行单次抓取...")
    asyncio.run(run_immediate_scrape())
    print("✅ 抓取完成")

def install_dependencies():
    """安装依赖包"""
    import subprocess
    
    print("📦 安装Python依赖包...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ 依赖包安装完成")
    except subprocess.CalledProcessError as e:
        print(f"❌ 依赖包安装失败: {e}")
        sys.exit(1)

def setup_database():
    """初始化数据库"""
    from database import create_tables
    
    print("🗄️  初始化数据库...")
    create_tables()
    print("✅ 数据库初始化完成")

def main():
    parser = argparse.ArgumentParser(description="热搜爬虫系统")
    parser.add_argument(
        "command",
        choices=["server", "scheduler", "scrape", "install", "setup"],
        help="运行命令"
    )
    
    args = parser.parse_args()
    
    if args.command == "server":
        setup_database()
        start_web_server()
    elif args.command == "scheduler":
        setup_database()
        start_scheduler_only()
    elif args.command == "scrape":
        setup_database()
        run_single_scrape()
    elif args.command == "install":
        install_dependencies()
    elif args.command == "setup":
        install_dependencies()
        setup_database()
        print("🎉 系统设置完成！")
        print("运行 'python run.py server' 启动Web服务")

if __name__ == "__main__":
    main()