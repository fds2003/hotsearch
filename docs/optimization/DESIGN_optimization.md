# 热搜爬虫系统优化设计文档

## 系统架构优化设计

### 当前架构问题分析
```mermaid
graph TB
    A[FastAPI App] --> B[Scrapers]
    A --> C[Database]
    A --> D[AI Generator]
    A --> E[Scheduler]
    
    B --> F[Weibo Scraper]
    B --> G[Xiaohongshu Scraper]
    B --> H[Zhihu Scraper]
    B --> I[Other Scrapers]
    
    subgraph "问题区域"
        F -.-> J[代码重复]
        G -.-> J
        H -.-> J
        C -.-> K[查询性能差]
        D -.-> L[无缓存机制]
    end
```

### 优化后架构设计
```mermaid
graph TB
    A[FastAPI App] --> B[Service Layer]
    B --> C[Repository Layer]
    B --> D[Cache Layer]
    B --> E[Scraper Factory]
    
    C --> F[Database]
    D --> G[Redis Cache]
    E --> H[Base Scraper]
    
    H --> I[Platform Scrapers]
    
    subgraph "监控层"
        J[Health Check]
        K[Metrics Collector]
        L[Error Tracker]
    end
    
    A --> J
    B --> K
    B --> L
```

## 核心模块优化设计

### 1. 爬虫模块重构

#### 当前问题
- 每个爬虫类有大量重复代码
- 错误处理逻辑分散
- 配置管理不统一
- 难以扩展新平台

#### 优化设计
```python
# 抽象基类设计
class BaseScraper(ABC):
    def __init__(self, config: ScraperConfig):
        self.config = config
        self.session = self._create_session()
        self.rate_limiter = RateLimiter(config.rate_limit)
    
    @abstractmethod
    async def _fetch_data(self) -> List[Dict]:
        pass
    
    async def scrape(self) -> List[HotSearchItem]:
        # 统一的抓取流程
        pass

# 工厂模式
class ScraperFactory:
    @staticmethod
    def create_scraper(platform: str) -> BaseScraper:
        scrapers = {
            'weibo': WeiboScraper,
            'xiaohongshu': XiaohongshuScraper,
            # ...
        }
        return scrapers[platform](config_manager.get_scraper_config(platform))
```

### 2. 数据访问层优化

#### 当前问题
- 直接在API层操作数据库
- 缺少查询优化
- 没有缓存机制
- 事务管理不完善

#### 优化设计
```python
# Repository模式
class HotSearchRepository:
    def __init__(self, db: Session, cache: CacheManager):
        self.db = db
        self.cache = cache
    
    async def get_hot_searches(self, filters: SearchFilters) -> List[HotSearch]:
        # 先查缓存
        cache_key = self._generate_cache_key(filters)
        cached_result = await self.cache.get(cache_key)
        if cached_result:
            return cached_result
        
        # 查询数据库
        query = self._build_optimized_query(filters)
        result = await query.all()
        
        # 缓存结果
        await self.cache.set(cache_key, result, ttl=300)
        return result
    
    def _build_optimized_query(self, filters: SearchFilters):
        # 优化的查询构建
        query = self.db.query(HotSearch)
        
        # 添加索引优化的过滤条件
        if filters.platform:
            query = query.filter(HotSearch.platform == filters.platform)
        
        if filters.time_range:
            query = query.filter(
                HotSearch.created_at >= filters.time_range.start,
                HotSearch.created_at <= filters.time_range.end
            )
        
        # 使用索引排序
        return query.order_by(desc(HotSearch.created_at), HotSearch.rank)
```

### 3. 本地缓存系统设计

#### 缓存策略
```python
from cachetools import TTLCache, LRUCache
import threading
from typing import Optional, Any
import time

class LocalCacheManager:
    def __init__(self, max_size: int = 1000, default_ttl: int = 300):
        # TTL缓存：自动过期
        self.ttl_cache = TTLCache(maxsize=max_size, ttl=default_ttl)
        # LRU缓存：热点数据长期保存
        self.lru_cache = LRUCache(maxsize=max_size // 2)
        self.lock = threading.RLock()
    
    def get(self, key: str) -> Optional[Any]:
        with self.lock:
            # 先查TTL缓存
            if key in self.ttl_cache:
                return self.ttl_cache[key]
            
            # 再查LRU缓存
            if key in self.lru_cache:
                # 命中LRU缓存，同时更新到TTL缓存
                value = self.lru_cache[key]
                self.ttl_cache[key] = value
                return value
        
        return None
    
    def set(self, key: str, value: Any, ttl: int = None, is_hot: bool = False):
        with self.lock:
            # 设置TTL缓存
            if ttl:
                # 创建自定义TTL的缓存项
                self.ttl_cache[key] = value
            else:
                self.ttl_cache[key] = value
            
            # 热点数据同时存入LRU缓存
            if is_hot:
                self.lru_cache[key] = value
    
    def invalidate(self, key: str):
        with self.lock:
            self.ttl_cache.pop(key, None)
            self.lru_cache.pop(key, None)
    
    def clear(self):
        with self.lock:
            self.ttl_cache.clear()
            self.lru_cache.clear()
    
    def get_stats(self) -> dict:
        with self.lock:
            return {
                'ttl_cache_size': len(self.ttl_cache),
                'lru_cache_size': len(self.lru_cache),
                'ttl_cache_info': getattr(self.ttl_cache, 'currsize', 0),
                'lru_cache_info': getattr(self.lru_cache, 'currsize', 0)
            }
```

### 4. 监控系统设计

#### 健康检查
```python
class HealthChecker:
    def __init__(self, dependencies: List[Dependency]):
        self.dependencies = dependencies
    
    async def check_health(self) -> HealthStatus:
        results = {}
        overall_status = "healthy"
        
        for dep in self.dependencies:
            try:
                status = await dep.check()
                results[dep.name] = status
                if status.status != "healthy":
                    overall_status = "unhealthy"
            except Exception as e:
                results[dep.name] = HealthStatus("error", str(e))
                overall_status = "unhealthy"
        
        return HealthStatus(overall_status, results)
```

#### 性能监控
```python
class MetricsCollector:
    def __init__(self):
        self.request_counter = Counter('http_requests_total')
        self.request_duration = Histogram('http_request_duration_seconds')
        self.scraper_success_rate = Gauge('scraper_success_rate')
    
    def record_request(self, method: str, endpoint: str, status_code: int, duration: float):
        self.request_counter.labels(method=method, endpoint=endpoint, status=status_code).inc()
        self.request_duration.labels(method=method, endpoint=endpoint).observe(duration)
    
    def record_scraper_result(self, platform: str, success: bool, items_count: int):
        self.scraper_success_rate.labels(platform=platform).set(1 if success else 0)
```

## 数据库优化设计

### 查询优化策略
**注意**: 保持现有数据库表结构不变，仅优化查询语句

```python
# 优化查询示例 - 不改变表结构
class OptimizedQueries:
    @staticmethod
    def get_hot_searches_optimized(db: Session, platform: str = None, limit: int = 50):
        # 使用更高效的查询方式
        query = db.query(HotSearch)
        
        if platform:
            query = query.filter(HotSearch.platform == platform)
        
        # 优化排序和限制
        return query.order_by(desc(HotSearch.created_at)).limit(limit).all()
```

### SQLite优化配置
```python
# SQLite连接优化配置
DATABASE_CONFIG = {
    'pool_pre_ping': True,
    'pool_recycle': 300,
    'connect_args': {
        'check_same_thread': False,
        'timeout': 20,
        # SQLite优化参数
        'isolation_level': None,  # 自动提交模式
    }
}
```

### 查询优化
```python
class OptimizedQueries:
    @staticmethod
    def get_trending_keywords(db: Session, hours: int = 24, limit: int = 20):
        # 使用窗口函数优化关键词统计
        subquery = db.query(
            func.unnest(func.string_to_array(HotSearch.keywords, ',')).label('keyword'),
            HotSearch.created_at
        ).filter(
            HotSearch.created_at >= datetime.utcnow() - timedelta(hours=hours),
            HotSearch.keywords.isnot(None)
        ).subquery()
        
        return db.query(
            subquery.c.keyword,
            func.count().label('count')
        ).group_by(
            subquery.c.keyword
        ).having(
            func.length(func.trim(subquery.c.keyword)) > 1
        ).order_by(
            desc('count')
        ).limit(limit).all()
```

## 安全性优化设计

### API安全
```python
class SecurityMiddleware:
    def __init__(self, app: FastAPI):
        self.app = app
        self.rate_limiter = RateLimiter()
        self.api_key_validator = APIKeyValidator()
    
    async def __call__(self, request: Request, call_next):
        # API密钥验证
        if not await self.api_key_validator.validate(request):
            raise HTTPException(401, "Invalid API key")
        
        # 速率限制
        if not await self.rate_limiter.allow(request.client.host):
            raise HTTPException(429, "Rate limit exceeded")
        
        # 请求日志
        start_time = time.time()
        response = await call_next(request)
        duration = time.time() - start_time
        
        logger.info(f"{request.method} {request.url} - {response.status_code} - {duration:.3f}s")
        return response
```

### 数据加密
```python
class DataEncryption:
    def __init__(self, key: bytes):
        self.cipher = Fernet(key)
    
    def encrypt_sensitive_data(self, data: str) -> str:
        return self.cipher.encrypt(data.encode()).decode()
    
    def decrypt_sensitive_data(self, encrypted_data: str) -> str:
        return self.cipher.decrypt(encrypted_data.encode()).decode()
```

## 测试框架设计

### 测试架构
```python
# 测试基类
class BaseTestCase:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.db = create_test_database()
        self.cache = create_test_cache()
        self.app = create_test_app(db=self.db, cache=self.cache)
    
    def teardown(self):
        cleanup_test_resources()

# 集成测试
class TestScraperIntegration(BaseTestCase):
    @pytest.mark.asyncio
    async def test_scraper_pipeline(self):
        # 测试完整的抓取流程
        scraper = ScraperFactory.create_scraper('weibo')
        results = await scraper.scrape()
        
        assert len(results) > 0
        assert all(result.title for result in results)
        assert all(result.platform == 'weibo' for result in results)

# 性能测试
class TestPerformance:
    @pytest.mark.performance
    def test_api_response_time(self):
        with self.app.test_client() as client:
            start_time = time.time()
            response = client.get('/api/hot_searches?limit=50')
            duration = time.time() - start_time
            
            assert response.status_code == 200
            assert duration < 0.2  # 200ms以内
```

## 部署优化设计

### Docker化
```dockerfile
# 多阶段构建
FROM python:3.11-slim as builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY . .

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 配置管理
```python
class ConfigManager:
    def __init__(self):
        self.env = os.getenv('ENVIRONMENT', 'development')
        self.config = self._load_config()
    
    def _load_config(self):
        # 环境特定配置
        config_file = f"config/{self.env}.json"
        with open(config_file) as f:
            config = json.load(f)
        
        # 环境变量覆盖
        config.update({
            'database_url': os.getenv('DATABASE_URL', config['database_url']),
            'redis_url': os.getenv('REDIS_URL', config['redis_url']),
            'secret_key': os.getenv('SECRET_KEY', config['secret_key'])
        })
        
        return config