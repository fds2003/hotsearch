# 🚀 热搜爬虫系统部署指南

## 📋 部署方案概览

### 1. Docker 部署（推荐）⭐
- **优点**: 简单快速，环境一致，易于维护
- **适用**: 开发测试、小型生产环境
- **资源需求**: 1GB RAM, 10GB 存储

### 2. 传统服务器部署
- **优点**: 性能最佳，完全控制
- **适用**: 大型生产环境
- **资源需求**: 2GB RAM, 20GB 存储

### 3. 云服务部署
- **优点**: 弹性扩展，高可用
- **适用**: 企业级应用
- **支持**: 阿里云、腾讯云、AWS等

---

## 🐳 方案一：Docker 部署

### 快速开始
```bash
# 1. 克隆项目
git clone <your-repo-url>
cd hotsearch

# 2. 一键部署
chmod +x deploy.sh
./deploy.sh
```

### 手动部署
```bash
# 1. 构建镜像
docker-compose build

# 2. 启动服务
docker-compose up -d

# 3. 查看状态
docker-compose ps
docker-compose logs -f
```

### 访问地址
- **主服务**: http://localhost:8000
- **Nginx代理**: http://localhost

---

## 🖥️ 方案二：传统服务器部署

### Ubuntu/Debian 系统
```bash
# 1. 运行安装脚本
chmod +x install.sh
./install.sh
```

### 手动安装步骤
```bash
# 1. 安装依赖
sudo apt update
sudo apt install -y python3 python3-pip python3-venv sqlite3 nginx

# 2. 创建虚拟环境
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. 初始化数据库
python run.py setup

# 4. 配置系统服务
sudo cp systemd/hotsearch.service /etc/systemd/system/
sudo systemctl enable hotsearch
sudo systemctl start hotsearch

# 5. 配置 Nginx
sudo cp nginx.conf /etc/nginx/sites-available/hotsearch
sudo ln -sf /etc/nginx/sites-available/hotsearch /etc/nginx/sites-enabled/
sudo systemctl restart nginx
```

---

## ☁️ 方案三：云服务器部署

### 阿里云 ECS
1. **创建实例**
   - 系统: Ubuntu 20.04 LTS
   - 配置: 2核4GB内存
   - 存储: 40GB SSD

2. **安全组配置**
   ```
   入方向规则:
   - HTTP: 80/80, 0.0.0.0/0
   - HTTPS: 443/443, 0.0.0.0/0
   - 自定义: 8000/8000, 0.0.0.0/0
   ```

3. **部署命令**
   ```bash
   # 连接服务器
   ssh root@your-server-ip
   
   # 上传项目文件
   scp -r . root@your-server-ip:/opt/hotsearch
   
   # 运行部署脚本
   cd /opt/hotsearch
   ./install.sh
   ```

### 腾讯云 CVM
类似阿里云配置，注意安全组规则设置。

### AWS EC2
1. **启动实例**: Ubuntu Server 20.04 LTS
2. **安全组**: 开放 80, 443, 8000 端口
3. **部署**: 使用上述安装脚本

---

## 🔧 生产环境配置

### 环境变量配置
```bash
# 复制配置文件
cp production.env .env

# 编辑配置
nano .env
```

### 重要配置项
```env
# 应用配置
APP_ENV=production
DEBUG=false
HOST=0.0.0.0
PORT=8000

# 安全配置
SECRET_KEY=your_very_secure_secret_key_here
ALLOWED_HOSTS=your-domain.com,www.your-domain.com

# AI 配置（可选）
OPENAI_API_KEY=your_openai_api_key
DEEPSEEK_API_KEY=your_deepseek_api_key
```

### SSL 证书配置
```bash
# 安装 Certbot
sudo apt install certbot python3-certbot-nginx

# 获取证书
sudo certbot --nginx -d your-domain.com

# 自动续期
sudo crontab -e
# 添加: 0 12 * * * /usr/bin/certbot renew --quiet
```

---

## 📊 监控和维护

### 日志查看
```bash
# Docker 部署
docker-compose logs -f

# 系统服务部署
sudo journalctl -u hotsearch -f
tail -f logs/hotsearch.log
```

### 性能监控
```bash
# 系统资源
htop
df -h

# 服务状态
sudo systemctl status hotsearch nginx
```

### 数据备份
```bash
# 备份数据库
sqlite3 data/hotsearch.db ".backup backup_$(date +%Y%m%d).db"

# 定时备份
crontab -e
# 添加: 0 2 * * * cd /opt/hotsearch && sqlite3 data/hotsearch.db ".backup backup_$(date +\%Y\%m\%d).db"
```

---

## 🚨 故障排除

### 常见问题

1. **端口被占用**
   ```bash
   sudo lsof -i :8000
   sudo kill -9 <PID>
   ```

2. **权限问题**
   ```bash
   sudo chown -R www-data:www-data /opt/hotsearch
   chmod -R 755 /opt/hotsearch
   ```

3. **数据库锁定**
   ```bash
   sudo systemctl stop hotsearch
   rm -f data/hotsearch.db-wal data/hotsearch.db-shm
   sudo systemctl start hotsearch
   ```

4. **Nginx 配置错误**
   ```bash
   sudo nginx -t
   sudo systemctl reload nginx
   ```

### 性能优化

1. **数据库优化**
   ```sql
   -- 清理旧数据
   DELETE FROM hot_searches WHERE created_at < datetime('now', '-30 days');
   
   -- 重建索引
   REINDEX;
   VACUUM;
   ```

2. **缓存配置**
   - 启用 Redis 缓存
   - 配置 CDN 加速
   - 开启 Gzip 压缩

---

## 📞 技术支持

### 联系方式
- 📧 邮箱: support@example.com
- 💬 微信: your-wechat
- 🐛 问题反馈: GitHub Issues

### 更新升级
```bash
# Docker 部署
docker-compose pull
docker-compose up -d

# 系统服务部署
git pull origin main
sudo systemctl restart hotsearch
```

---

## 📄 许可证
MIT License - 详见 LICENSE 文件