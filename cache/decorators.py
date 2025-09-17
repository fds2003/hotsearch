"""
缓存装饰器模块
提供方便的缓存装饰器，简化缓存的使用
"""

import functools
import asyncio
import logging
from typing import Any, Callable, Optional
from .local_cache import get_cache_manager, CacheKey

logger = logging.getLogger(__name__)

def cache_result(
    key_prefix: str = None,
    ttl: int = 300,
    is_hot: bool = False,
    key_generator: Optional[Callable] = None
):
    """
    缓存函数结果的装饰器
    
    Args:
        key_prefix: 缓存键前缀，默认使用函数名
        ttl: 缓存TTL时间（秒）
        is_hot: 是否为热点数据
        key_generator: 自定义键生成函数
        
    Usage:
        @cache_result(key_prefix="hot_searches", ttl=300, is_hot=True)
        def get_hot_searches(platform, limit=50):
            return fetch_data()
        
        @cache_result(key_generator=lambda platform, limit: f"searches:{platform}:{limit}")
        async def async_get_data(platform, limit):
            return await fetch_async_data()
    """
    def decorator(func: Callable) -> Callable:
        cache = get_cache_manager()
        
        # 确定缓存键前缀
        prefix = key_prefix or func.__name__
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            # 生成缓存键
            if key_generator:
                cache_key = key_generator(*args, **kwargs)
            else:
                cache_key = CacheKey.generate(prefix, args=args, kwargs=kwargs)
            
            # 尝试从缓存获取
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                logger.debug(f"缓存命中: {func.__name__}({cache_key})")
                return cached_result
            
            # 执行原函数
            logger.debug(f"缓存未命中，执行函数: {func.__name__}")
            result = func(*args, **kwargs)
            
            # 存入缓存
            if result is not None:
                cache.set(cache_key, result, ttl=ttl, is_hot=is_hot)
                logger.debug(f"结果已缓存: {func.__name__}({cache_key})")
            
            return result
        
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            # 生成缓存键
            if key_generator:
                cache_key = key_generator(*args, **kwargs)
            else:
                cache_key = CacheKey.generate(prefix, args=args, kwargs=kwargs)
            
            # 尝试从缓存获取
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                logger.debug(f"缓存命中: {func.__name__}({cache_key})")
                return cached_result
            
            # 执行原异步函数
            logger.debug(f"缓存未命中，执行异步函数: {func.__name__}")
            result = await func(*args, **kwargs)
            
            # 存入缓存
            if result is not None:
                cache.set(cache_key, result, ttl=ttl, is_hot=is_hot)
                logger.debug(f"异步结果已缓存: {func.__name__}({cache_key})")
            
            return result
        
        # 根据函数类型返回相应的包装器
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator

def invalidate_cache(key_pattern: str = None, key_generator: Callable = None):
    """
    缓存失效装饰器 - 在函数执行后失效相关缓存
    
    Args:
        key_pattern: 要失效的缓存键模式
        key_generator: 自定义键生成函数
        
    Usage:
        @invalidate_cache(key_pattern="hot_searches")
        def update_hot_search_data():
            # 更新数据的逻辑
            pass
        
        @invalidate_cache(key_generator=lambda platform: f"searches:{platform}")
        def update_platform_data(platform):
            pass
    """
    def decorator(func: Callable) -> Callable:
        cache = get_cache_manager()
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            # 执行原函数
            result = func(*args, **kwargs)
            
            # 失效缓存
            if key_pattern:
                invalidated = cache.invalidate_pattern(key_pattern)
                logger.debug(f"函数 {func.__name__} 执行后失效缓存: {key_pattern} ({invalidated} 项)")
            elif key_generator:
                cache_key = key_generator(*args, **kwargs)
                cache.invalidate(cache_key)
                logger.debug(f"函数 {func.__name__} 执行后失效缓存: {cache_key}")
            
            return result
        
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            # 执行原异步函数
            result = await func(*args, **kwargs)
            
            # 失效缓存
            if key_pattern:
                invalidated = cache.invalidate_pattern(key_pattern)
                logger.debug(f"异步函数 {func.__name__} 执行后失效缓存: {key_pattern} ({invalidated} 项)")
            elif key_generator:
                cache_key = key_generator(*args, **kwargs)
                cache.invalidate(cache_key)
                logger.debug(f"异步函数 {func.__name__} 执行后失效缓存: {cache_key}")
            
            return result
        
        # 根据函数类型返回相应的包装器
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator

def cache_method(ttl: int = 300, is_hot: bool = False):
    """
    类方法缓存装饰器
    
    Args:
        ttl: 缓存TTL时间
        is_hot: 是否为热点数据
        
    Usage:
        class DataService:
            @cache_method(ttl=600, is_hot=True)
            def get_popular_data(self, category):
                return self.fetch_data(category)
    """
    def decorator(method: Callable) -> Callable:
        cache = get_cache_manager()
        
        @functools.wraps(method)
        def wrapper(self, *args, **kwargs):
            # 生成包含类信息的缓存键
            class_name = self.__class__.__name__
            method_name = method.__name__
            cache_key = CacheKey.generate(f"{class_name}.{method_name}", args=args, kwargs=kwargs)
            
            # 尝试从缓存获取
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                logger.debug(f"方法缓存命中: {class_name}.{method_name}")
                return cached_result
            
            # 执行原方法
            result = method(self, *args, **kwargs)
            
            # 存入缓存
            if result is not None:
                cache.set(cache_key, result, ttl=ttl, is_hot=is_hot)
                logger.debug(f"方法结果已缓存: {class_name}.{method_name}")
            
            return result
        
        return wrapper
    
    return decorator

class CacheContext:
    """
    缓存上下文管理器 - 用于临时禁用缓存或批量操作
    """
    
    def __init__(self, disable_cache: bool = False):
        self.disable_cache = disable_cache
        self.cache = get_cache_manager()
        self.original_get = None
        
    def __enter__(self):
        if self.disable_cache:
            # 临时禁用缓存读取
            self.original_get = self.cache.get
            self.cache.get = lambda key: None
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.disable_cache and self.original_get:
            # 恢复缓存读取
            self.cache.get = self.original_get

# 便捷函数
def with_cache(ttl: int = 300, is_hot: bool = False):
    """简化的缓存装饰器"""
    return cache_result(ttl=ttl, is_hot=is_hot)

def hot_cache(ttl: int = 300):
    """热点数据缓存装饰器"""
    return cache_result(ttl=ttl, is_hot=True)

def clear_cache_pattern(pattern: str):
    """清除匹配模式的缓存"""
    cache = get_cache_manager()
    return cache.invalidate_pattern(pattern)

def get_cache_stats():
    """获取缓存统计信息"""
    cache = get_cache_manager()
    return cache.get_stats()

# 常用的缓存键生成器
class CommonCacheKeys:
    """常用的缓存键生成器"""
    
    @staticmethod
    def hot_searches_key(platform: str = None, limit: int = 50, hours: int = None) -> str:
        """热搜数据缓存键"""
        return CacheKey.hot_searches(platform, limit, hours)
    
    @staticmethod  
    def ai_content_key(title: str, category: str = None) -> str:
        """AI内容缓存键"""
        return CacheKey.ai_content(title, category)
    
    @staticmethod
    def user_session_key(user_id: str, session_id: str) -> str:
        """用户会话缓存键"""
        return CacheKey.generate("user_session", user_id=user_id, session_id=session_id)