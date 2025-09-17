from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, Float, Boolean, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from datetime import datetime
import os
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./hotsearch.db")

# 增强的数据库配置
def get_database_config():
    """获取优化后的数据库配置"""
    # 基础配置
    config = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
        'echo': os.getenv('DATABASE_DEBUG', 'false').lower() == 'true',
        'echo_pool': False,  # 关闭连接池调试日志
        'future': True,      # 启用SQLAlchemy 2.0风格
    }
    
    # 根据数据库类型优化配置
    if DATABASE_URL.startswith('sqlite'):
        config.update({
            'connect_args': {
                'check_same_thread': False,
                'timeout': 30,  # 增加超时时间
                'isolation_level': None,  # 自动提交模式
            },
            'poolclass': StaticPool,
            # SQLite不支持pool_timeout，移除该参数
        })
    elif DATABASE_URL.startswith('postgresql'):
        # PostgreSQL配置
        config.update({
            'pool_size': int(os.getenv('DATABASE_POOL_SIZE', '20')),
            'max_overflow': int(os.getenv('DATABASE_MAX_OVERFLOW', '30')),
            'pool_timeout': 30,
            'pool_reset_on_return': 'commit',
            'connect_args': {
                'connect_timeout': 10,
                'command_timeout': 30,
                'server_settings': {
                    'application_name': 'hotsearch_app',
                    'jit': 'off',  # 关闭JIT编译以提升短查询性能
                }
            }
        })
    elif DATABASE_URL.startswith('mysql'):
        # MySQL配置
        config.update({
            'pool_size': int(os.getenv('DATABASE_POOL_SIZE', '20')),
            'max_overflow': int(os.getenv('DATABASE_MAX_OVERFLOW', '30')),
            'pool_timeout': 30,
            'pool_reset_on_return': 'commit',
            'connect_args': {
                'connect_timeout': 10,
                'read_timeout': 30,
                'write_timeout': 30,
                'charset': 'utf8mb4',
                'use_unicode': True,
                'autocommit': False,
            }
        })
    
    return config

# 创建优化的数据库引擎
engine = create_engine(DATABASE_URL, **get_database_config())

# 配置数据库引擎事件监听器
from sqlalchemy import event

if DATABASE_URL.startswith('sqlite'):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        """设置SQLite优化参数"""
        cursor = dbapi_connection.cursor()
        try:
            # 性能优化设置
            cursor.execute("PRAGMA cache_size = -64000")    # 64MB缓存
            cursor.execute("PRAGMA journal_mode = WAL")     # 启用WAL模式
            cursor.execute("PRAGMA synchronous = NORMAL")   # 平衡安全性和性能
            cursor.execute("PRAGMA temp_store = memory")    # 临时表存储在内存
            cursor.execute("PRAGMA mmap_size = 268435456")  # 256MB内存映射
            cursor.execute("PRAGMA page_size = 4096")       # 4KB页面大小
            cursor.execute("PRAGMA auto_vacuum = INCREMENTAL")  # 增量清理
            cursor.execute("PRAGMA wal_autocheckpoint = 1000")  # WAL自动检查点
            cursor.execute("PRAGMA optimize")               # 自动优化
            logger.debug("SQLite优化参数设置完成")
        except Exception as e:
            logger.warning(f"SQLite优化参数设置失败: {e}")
        finally:
            cursor.close()

elif DATABASE_URL.startswith('postgresql'):
    @event.listens_for(engine, "connect")
    def set_postgresql_options(dbapi_connection, connection_record):
        """设置PostgreSQL连接优化参数"""
        try:
            with dbapi_connection.cursor() as cursor:
                # 设置连接级别的优化参数
                cursor.execute("SET statement_timeout = '30s'")
                cursor.execute("SET lock_timeout = '10s'") 
                cursor.execute("SET idle_in_transaction_session_timeout = '60s'")
                cursor.execute("SET work_mem = '4MB'")
                cursor.execute("SET maintenance_work_mem = '64MB'")
                logger.debug("PostgreSQL连接参数设置完成")
        except Exception as e:
            logger.warning(f"PostgreSQL连接参数设置失败: {e}")

elif DATABASE_URL.startswith('mysql'):
    @event.listens_for(engine, "connect")  
    def set_mysql_options(dbapi_connection, connection_record):
        """设置MySQL连接优化参数"""
        try:
            with dbapi_connection.cursor() as cursor:
                # 设置连接级别的优化参数
                cursor.execute("SET SESSION wait_timeout = 28800")
                cursor.execute("SET SESSION interactive_timeout = 28800")
                cursor.execute("SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_DATE,NO_ZERO_IN_DATE,ERROR_FOR_DIVISION_BY_ZERO'")
                cursor.execute("SET SESSION innodb_lock_wait_timeout = 10")
                logger.debug("MySQL连接参数设置完成")
        except Exception as e:
            logger.warning(f"MySQL连接参数设置失败: {e}")

# 连接池监控事件
@event.listens_for(engine, "checkout")
def on_checkout(dbapi_connection, connection_record, connection_proxy):
    """连接从池中取出时的事件"""
    connection_record.checkout_time = time.time()

@event.listens_for(engine, "checkin") 
def on_checkin(dbapi_connection, connection_record):
    """连接返回池中时的事件"""
    if hasattr(connection_record, 'checkout_time'):
        usage_time = time.time() - connection_record.checkout_time
        if usage_time > 10:  # 连接使用超过10秒记录警告
            logger.warning(f"数据库连接使用时间过长: {usage_time:.2f}s")

@event.listens_for(engine, "invalidate")
def on_invalidate(dbapi_connection, connection_record, exception):
    """连接失效时的事件"""
    logger.warning(f"数据库连接失效: {exception}")

# 导入time模块
import time

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# 数据库连接管理
class DatabaseManager:
    """数据库连接管理器"""
    
    @staticmethod
    def get_db():
        """获取数据库会话"""
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
    
    @staticmethod
    async def get_async_db():
        """异步获取数据库会话"""
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
    
    @staticmethod
    def execute_with_retry(db, operation, max_retries=3):
        """带重试的数据库操作执行"""
        import time
        for attempt in range(max_retries):
            try:
                return operation(db)
            except Exception as e:
                if attempt == max_retries - 1:
                    logger.error(f"数据库操作失败，已达到最大重试次数: {e}")
                    raise e
                else:
                    logger.warning(f"数据库操作失败，正在重试 ({attempt + 1}/{max_retries}): {e}")
                    time.sleep(0.5 * (2 ** attempt))  # 指数退避
    
    @staticmethod
    def get_connection_info():
        """获取数据库连接信息"""
        try:
            with engine.connect() as conn:
                if DATABASE_URL.startswith('sqlite'):
                    result = conn.execute("PRAGMA database_list").fetchall()
                    return {
                        'type': 'SQLite',
                        'path': DATABASE_URL.replace('sqlite:///', ''),
                        'databases': result
                    }
                else:
                    return {
                        'type': 'Other',
                        'url': DATABASE_URL
                    }
        except Exception as e:
            logger.error(f"获取数据库连接信息失败: {e}")
            return None

# 查询优化工具
class QueryOptimizer:
    """查询优化工具类"""
    
    @staticmethod
    def get_hot_searches_optimized(db, platform=None, limit=50, offset=0, hours=None):
        """优化的热搜查询"""
        from sqlalchemy import desc, and_
        from datetime import datetime, timedelta
        
        # 构建基础查询，只选择必要字段
        query = db.query(
            HotSearch.id,
            HotSearch.platform,
            HotSearch.title,
            HotSearch.rank,
            HotSearch.heat_value,
            HotSearch.category,
            HotSearch.created_at,
            HotSearch.url
        )
        
        # 添加过滤条件
        conditions = []
        
        if platform:
            conditions.append(HotSearch.platform == platform)
        
        if hours:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            conditions.append(HotSearch.created_at >= cutoff_time)
        
        if conditions:
            query = query.filter(and_(*conditions))
        
        # 优化排序和分页
        return query.order_by(desc(HotSearch.created_at), HotSearch.rank).offset(offset).limit(limit).all()
    
    @staticmethod
    def get_trending_keywords_optimized(db, hours=24, limit=20):
        """优化的关键词统计查询"""
        from sqlalchemy import text, desc
        from datetime import datetime, timedelta
        
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        
        # 使用原生SQL进行关键词统计（更高效）
        sql = text("""
            SELECT 
                TRIM(keyword) as keyword,
                COUNT(*) as count,
                COUNT(DISTINCT platform) as platform_count
            FROM (
                SELECT 
                    TRIM(value) as keyword,
                    platform
                FROM hot_searches,
                    json_each('["' || replace(replace(keywords, ',', '","'), ' ', '') || '"]')
                WHERE created_at >= :cutoff_time
                    AND keywords IS NOT NULL
                    AND keywords != ''
                    AND length(TRIM(value)) > 1
            ) keyword_stats
            GROUP BY TRIM(keyword)
            HAVING count > 1
            ORDER BY count DESC, platform_count DESC
            LIMIT :limit
        """)
        
        try:
            result = db.execute(sql, {'cutoff_time': cutoff_time, 'limit': limit})
            return result.fetchall()
        except Exception as e:
            logger.warning(f"关键词统计查询失败，使用简化版本: {e}")
            # 降级到简化查询
            return db.query(HotSearch.keywords).filter(
                HotSearch.created_at >= cutoff_time,
                HotSearch.keywords.isnot(None)
            ).limit(100).all()
    
    @staticmethod
    def get_platform_stats_optimized(db, hours=24):
        """优化的平台统计查询"""
        from sqlalchemy import func, desc
        from datetime import datetime, timedelta
        
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        
        return db.query(
            HotSearch.platform,
            func.count(HotSearch.id).label('count'),
            func.max(HotSearch.created_at).label('last_update'),
            func.avg(func.cast(HotSearch.heat_value, Integer)).label('avg_heat')
        ).filter(
            HotSearch.created_at >= cutoff_time
        ).group_by(
            HotSearch.platform
        ).order_by(
            desc('count')
        ).all()

# 数据库健康检查
class DatabaseHealthCheck:
    """数据库健康检查"""
    
    @staticmethod
    def check_connection():
        """检查数据库连接"""
        try:
            from sqlalchemy import text
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True, "数据库连接正常"
        except Exception as e:
            return False, f"数据库连接失败: {e}"
    
    @staticmethod
    def check_tables():
        """检查表结构"""
        try:
            from sqlalchemy import inspect
            inspector = inspect(engine)
            tables = inspector.get_table_names()
            expected_tables = ['hot_searches', 'prompt_templates', 'prompt_generation_logs']
            
            missing_tables = [t for t in expected_tables if t not in tables]
            if missing_tables:
                return False, f"缺少表: {missing_tables}"
            
            return True, f"表结构正常，共 {len(tables)} 个表"
        except Exception as e:
            return False, f"表结构检查失败: {e}"
    
    @staticmethod
    def get_database_stats():
        """获取数据库统计信息"""
        try:
            db = SessionLocal()
            stats = {}
            
            from sqlalchemy import func
            
            # 热搜数据统计
            stats['hot_searches_count'] = db.query(HotSearch).count()
            stats['platforms_count'] = db.query(HotSearch.platform).distinct().count()
            
            # 最新数据时间
            latest = db.query(func.max(HotSearch.created_at)).scalar()
            stats['latest_data_time'] = latest.isoformat() if latest else None
            
            # 数据库文件大小（SQLite）
            if DATABASE_URL.startswith('sqlite'):
                import os
                db_path = DATABASE_URL.replace('sqlite:///', '')
                if os.path.exists(db_path):
                    stats['database_size_mb'] = round(os.path.getsize(db_path) / 1024 / 1024, 2)
            
            db.close()
            return stats
        except Exception as e:
            logger.error(f"获取数据库统计信息失败: {e}")
            return {}

# 全局数据库管理器实例
db_manager = DatabaseManager()
query_optimizer = QueryOptimizer()
db_health_check = DatabaseHealthCheck()

class HotSearch(Base):
    __tablename__ = "hot_searches"
    
    id = Column(Integer, primary_key=True, index=True)
    platform = Column(String(50), index=True)  # 平台：weibo, xiaohongshu, etc.
    title = Column(String(500), index=True)    # 热搜标题
    rank = Column(Integer, index=True)         # 排名
    heat_value = Column(String(100))           # 热度值
    category = Column(String(100), index=True) # 分类
    keywords = Column(Text)                    # 关键词
    url = Column(String(500))                  # 链接
    description = Column(Text)                 # 描述
    ai_spoken_content = Column(Text)           # AI生成的口述内容
    content_generated_at = Column(DateTime)    # 内容生成时间
    content_generator = Column(String(50))     # 内容生成器类型：ai_model/fallback
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PromptTemplate(Base):
    __tablename__ = "prompt_templates"
    
    id = Column(Integer, primary_key=True, index=True)
    template_id = Column(String(100), unique=True, index=True)  # 模板唯一标识，如'news', 'entertainment'等
    name = Column(String(200), nullable=False)                  # 模板名称
    description = Column(Text)                                  # 模板描述
    template_content = Column(Text, nullable=False)             # 模板内容，包含变量占位符
    variables = Column(JSON)                                    # 模板变量列表，存储为JSON数组
    category_mapping = Column(JSON)                             # 适用的分类映射，存储为JSON数组
    style = Column(String(50), default='neutral')              # 风格：professional, casual, neutral等
    is_active = Column(Boolean, default=True)                  # 是否启用
    is_built_in = Column(Boolean, default=False)               # 是否为内置模板（内置模板不可删除）
    usage_count = Column(Integer, default=0)                   # 使用次数统计
    created_by = Column(String(100), default='system')         # 创建者
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PromptGenerationLog(Base):
    __tablename__ = "prompt_generation_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    template_id = Column(String(100), index=True)              # 使用的模板ID
    hot_search_id = Column(Integer, index=True)                # 对应的热搜ID
    input_data = Column(JSON)                                  # 输入的变量数据
    generated_prompt = Column(Text)                            # 生成的提示词
    generated_content = Column(Text)                           # 生成的AI内容
    generation_status = Column(String(50), default='success') # 生成状态：success, failed, timeout
    error_message = Column(Text)                               # 错误信息（如果有）
    processing_time = Column(Float)                            # 处理时间（秒）
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

def create_tables():
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()