# 热搜爬虫系统

一个多平台热搜数据抓取与展示系统，支持微博、小红书、知乎等平台的热搜数据抓取，并提供自动分类和可视化展示。

## 功能特性

- 🕷️ **多平台抓取**: 支持微博、小红书、知乎等平台
- 🤖 **智能分类**: 基于关键词的自动分类系统
- 📊 **数据可视化**: 直观的Web界面展示热搜趋势
- ⏰ **定时抓取**: 自动定时抓取最新热搜数据
- 🗄️ **数据存储**: SQLite数据库持久化存储
- 🔍 **搜索过滤**: 支持按平台、分类等维度筛选
- 📈 **趋势分析**: 热门关键词趋势分析

## 技术栈

- **后端**: FastAPI + SQLAlchemy + SQLite
- **爬虫**: httpx + BeautifulSoup + Selenium
- **分类**: jieba + scikit-learn
- **前端**: Bootstrap 5 + Vanilla JavaScript
- **调度**: schedule + asyncio

## 快速开始

### 1. 克隆项目

```bash
git clone <repository-url>
cd hotsearch
```

### 2. 安装依赖

```bash
# 自动安装依赖
python run.py install

# 或手动安装
pip install -r requirements.txt
```

### 3. 初始化系统

```bash
# 完整初始化（安装依赖+设置数据库）
python run.py setup
```

### 4. 启动服务

```bash
# 启动Web服务（包含定时抓取）
python run.py server

# 仅启动调度器（无Web界面）
python run.py scheduler

# 执行单次抓取
python run.py scrape
```

### 5. 访问系统

打开浏览器访问: http://localhost:8000

## 项目结构

```
hotsearch/
├── app.py              # FastAPI应用主文件
├── run.py              # 启动脚本
├── database.py         # 数据库模型和配置
├── scrapers.py         # 爬虫实现
├── classifier.py       # 分类算法
├── scheduler.py        # 定时任务调度
├── requirements.txt    # Python依赖
├── .env               # 环境变量配置
├── templates/         # HTML模板
│   └── index.html
├── static/            # 静态资源
└── README.md          # 项目说明
```

## 配置说明

### 环境变量 (.env)

```env
DATABASE_URL=sqlite:///./hotsearch.db
API_PORT=8000
DEBUG=True
SCHEDULER_INTERVAL=300
```

### 抓取平台配置

目前支持的平台:
- **微博**: 通过API接口抓取热搜榜
- **小红书**: 使用Selenium抓取热门话题  
- **知乎**: 通过API抓取热榜数据

### 分类系统

支持以下分类:
- 娱乐、科技、体育、社会、财经
- 健康、教育、游戏、美食、时尚
- 旅游、其他

## API接口

### 获取热搜数据
```
GET /api/hot_searches?platform=weibo&category=科技&limit=50
```

### 获取统计信息
```
GET /api/stats?hours=24
```

### 获取热门关键词
```
GET /api/trending?limit=20
```

### 手动触发抓取
```
POST /api/scrape
```

## 定时任务

- **每5分钟**: 抓取最新热搜数据
- **每小时**: 备份抓取任务
- **每天凌晨2点**: 清理7天前的旧数据

## 注意事项

1. **反爬虫**: 某些平台有反爬虫机制，可能需要调整请求频率
2. **Chrome驱动**: Selenium需要Chrome浏览器和对应的ChromeDriver
3. **网络环境**: 确保网络可以访问目标平台
4. **资源使用**: 定时抓取会消耗一定的CPU和网络资源

## 开发指南

### 添加新平台

1. 在 `scrapers.py` 中继承 `BaseScraper` 创建新的爬虫类
2. 实现 `get_hot_searches()` 方法
3. 在 `scrape_all_platforms()` 中添加新爬虫

### 自定义分类

修改 `classifier.py` 中的 `categories` 字典，添加新的分类和关键词。

### 界面定制

修改 `templates/index.html` 和 `static/` 目录下的文件来自定义界面。

## 故障排除

### 常见问题

1. **ChromeDriver问题**: 确保已安装Chrome浏览器
2. **数据库锁定**: 重启应用或删除数据库文件
3. **网络超时**: 调整 `scrapers.py` 中的超时设置
4. **依赖包冲突**: 使用虚拟环境安装依赖

### 日志查看

系统日志会输出到控制台，包含详细的抓取和错误信息。

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request来改进这个项目！