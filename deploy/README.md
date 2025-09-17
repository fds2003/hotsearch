# 🚀 热搜爬虫系统部署文件

本目录包含了热搜爬虫系统的所有部署相关文件和配置。

## 📁 目录结构

```
deploy/
├── README.md                 # 本文件
├── DEPLOYMENT.md            # 详细部署指南
├── docker-compose.yml       # Docker Compose 配置
├── Dockerfile              # Docker 镜像构建文件
├── .dockerignore           # Docker 忽略文件
├── nginx.conf              # Nginx 配置文件
├── production.env          # 生产环境配置模板
├── deploy.sh               # Docker 一键部署脚本
├── install.sh              # 传统服务器安装脚本
└── systemd/
    └── hotsearch.service   # systemd 服务配置
```

## 🚀 快速部署

### Docker 部署（推荐）
```bash
cd deploy
chmod +x deploy.sh
./deploy.sh
```

### 传统服务器部署
```bash
cd deploy
chmod +x install.sh
./install.sh
```

## 📖 详细说明

请查看 [DEPLOYMENT.md](./DEPLOYMENT.md) 获取完整的部署指南和配置说明。

## 🔧 配置文件说明

- **docker-compose.yml**: Docker 服务编排配置
- **Dockerfile**: Docker 镜像构建配置
- **nginx.conf**: Nginx 反向代理配置
- **production.env**: 生产环境变量模板
- **systemd/hotsearch.service**: Linux 系统服务配置

## 📞 技术支持

如有问题，请参考 DEPLOYMENT.md 中的故障排除部分。