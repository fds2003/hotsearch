#!/bin/bash

# 热搜爬虫系统部署脚本

echo "🚀 开始部署热搜爬虫系统..."

# 检查是否在 deploy 目录中
if [ ! -f "docker-compose.yml" ]; then
    echo "❌ 请在 deploy 目录中运行此脚本"
    echo "💡 使用方法: cd deploy && ./deploy.sh"
    exit 1
fi

# 返回项目根目录
cd ..

# 检查 Docker 是否安装
if ! command -v docker &> /dev/null; then
    echo "❌ Docker 未安装，请先安装 Docker"
    exit 1
fi

# 检查 Docker Compose 是否安装
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose 未安装，请先安装 Docker Compose"
    exit 1
fi

# 创建必要的目录
echo "📁 创建数据目录..."
mkdir -p data logs cache

# 构建并启动服务
echo "🔨 构建 Docker 镜像..."
docker-compose -f deploy/docker-compose.yml build

echo "🚀 启动服务..."
docker-compose -f deploy/docker-compose.yml up -d

# 等待服务启动
echo "⏳ 等待服务启动..."
sleep 10

# 检查服务状态
echo "🔍 检查服务状态..."
docker-compose -f deploy/docker-compose.yml ps

# 测试服务
echo "🧪 测试服务..."
if curl -f http://localhost:8000/api/stats > /dev/null 2>&1; then
    echo "✅ 服务启动成功！"
    echo "📍 访问地址: http://localhost:8000"
    echo "📍 Nginx 代理: http://localhost"
else
    echo "❌ 服务启动失败，请检查日志:"
    docker-compose -f deploy/docker-compose.yml logs
fi

echo "📋 常用命令:"
echo "  查看日志: docker-compose -f deploy/docker-compose.yml logs -f"
echo "  停止服务: docker-compose -f deploy/docker-compose.yml down"
echo "  重启服务: docker-compose -f deploy/docker-compose.yml restart"
echo "  更新服务: docker-compose -f deploy/docker-compose.yml pull && docker-compose -f deploy/docker-compose.yml up -d"