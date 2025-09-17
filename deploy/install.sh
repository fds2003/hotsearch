#!/bin/bash

# 热搜爬虫系统安装脚本 (Ubuntu/Debian)

set -e

echo "🚀 开始安装热搜爬虫系统..."

# 检查是否在 deploy 目录中
if [ ! -f "install.sh" ]; then
    echo "❌ 请在 deploy 目录中运行此脚本"
    echo "💡 使用方法: cd deploy && ./install.sh"
    exit 1
fi

# 返回项目根目录
cd ..

# 检查是否为 root 用户
if [[ $EUID -eq 0 ]]; then
   echo "❌ 请不要使用 root 用户运行此脚本"
   exit 1
fi

# 更新系统包
echo "📦 更新系统包..."
sudo apt update && sudo apt upgrade -y

# 安装必要的系统依赖
echo "📦 安装系统依赖..."
sudo apt install -y python3 python3-pip python3-venv sqlite3 nginx supervisor curl git

# 创建应用目录
echo "📁 创建应用目录..."
sudo mkdir -p /opt/hotsearch
sudo chown $USER:$USER /opt/hotsearch

# 复制项目文件
echo "📋 复制项目文件..."
sudo cp -r . /opt/hotsearch/
sudo chown -R $USER:$USER /opt/hotsearch
cd /opt/hotsearch

# 创建虚拟环境
echo "🐍 创建 Python 虚拟环境..."
python3 -m venv venv
source venv/bin/activate

# 安装 Python 依赖
echo "📦 安装 Python 依赖..."
pip install --upgrade pip
pip install -r requirements.txt

# 创建必要的目录
echo "📁 创建数据目录..."
mkdir -p data logs cache
chmod 755 data logs cache

# 初始化数据库
echo "🗄️ 初始化数据库..."
python run.py setup

# 配置 systemd 服务
echo "⚙️ 配置系统服务..."
sudo cp deploy/systemd/hotsearch.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable hotsearch

# 配置 Nginx
echo "🌐 配置 Nginx..."
sudo cp deploy/nginx.conf /etc/nginx/sites-available/hotsearch
sudo ln -sf /etc/nginx/sites-available/hotsearch /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx

# 启动服务
echo "🚀 启动服务..."
sudo systemctl start hotsearch

# 检查服务状态
echo "🔍 检查服务状态..."
sleep 5
sudo systemctl status hotsearch --no-pager

# 测试服务
echo "🧪 测试服务..."
if curl -f http://localhost/api/stats > /dev/null 2>&1; then
    echo "✅ 安装成功！"
    echo "📍 访问地址: http://localhost"
    echo "📍 直接访问: http://localhost:8000"
else
    echo "❌ 服务可能未正常启动，请检查日志:"
    echo "sudo journalctl -u hotsearch -f"
fi

echo ""
echo "📋 常用命令:"
echo "  查看服务状态: sudo systemctl status hotsearch"
echo "  查看日志: sudo journalctl -u hotsearch -f"
echo "  重启服务: sudo systemctl restart hotsearch"
echo "  停止服务: sudo systemctl stop hotsearch"
echo "  查看 Nginx 状态: sudo systemctl status nginx"