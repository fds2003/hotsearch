"""
缓存系统模块

提供：
- LocalCacheManager: 本地双重缓存管理器
- CacheKey: 缓存键生成工具
- cache_result: 缓存装饰器
"""

from .local_cache import LocalCacheManager, CacheKey, get_cache_manager, init_cache_manager
from .decorators import cache_result, invalidate_cache

__all__ = [
    'LocalCacheManager',
    'CacheKey', 
    'cache_result',
    'invalidate_cache',
    'get_cache_manager',
    'init_cache_manager'
]