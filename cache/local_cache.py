"""
本地缓存管理器
实现TTL + LRU双重缓存策略，提供线程安全的缓存操作
"""

import threading
import time
import hashlib
import json
import logging
from typing import Optional, Any, Dict, List
from cachetools import TTLCache, LRUCache
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class CacheType(Enum):
    """缓存类型枚举"""
    TTL = "ttl"  # 时间过期缓存
    LRU = "lru"  # 最近最少使用缓存
    BOTH = "both"  # 双重缓存

@dataclass
class CacheStats:
    """缓存统计信息"""
    ttl_size: int = 0
    lru_size: int = 0
    ttl_hits: int = 0
    lru_hits: int = 0
    misses: int = 0
    sets: int = 0
    invalidations: int = 0
    hit_rate: float = 0.0
    
    def update_hit_rate(self):
        """更新命中率"""
        total_requests = self.ttl_hits + self.lru_hits + self.misses
        if total_requests > 0:
            self.hit_rate = (self.ttl_hits + self.lru_hits) / total_requests
        else:
            self.hit_rate = 0.0

class CacheKey:
    """缓存键生成工具"""
    
    @staticmethod
    def generate(prefix: str, **kwargs) -> str:
        """
        生成缓存键
        
        Args:
            prefix: 键前缀
            **kwargs: 键参数
            
        Returns:
            str: 生成的缓存键
        """
        # 对参数进行排序确保一致性
        sorted_params = sorted(kwargs.items())
        param_str = json.dumps(sorted_params, sort_keys=True, ensure_ascii=False)
        
        # 生成哈希避免过长的键
        param_hash = hashlib.md5(param_str.encode('utf-8')).hexdigest()[:8]
        
        return f"{prefix}:{param_hash}"
    
    @staticmethod
    def hot_searches(platform: str = None, limit: int = 50, hours: int = None) -> str:
        """生成热搜查询缓存键"""
        return CacheKey.generate("hot_searches", platform=platform, limit=limit, hours=hours)
    
    @staticmethod
    def trending_keywords(hours: int = 24, limit: int = 20) -> str:
        """生成关键词统计缓存键"""
        return CacheKey.generate("trending_keywords", hours=hours, limit=limit)
    
    @staticmethod
    def platform_stats(hours: int = 24) -> str:
        """生成平台统计缓存键"""
        return CacheKey.generate("platform_stats", hours=hours)
    
    @staticmethod
    def ai_content(title: str, category: str = None) -> str:
        """生成AI内容缓存键"""
        return CacheKey.generate("ai_content", title=title, category=category)

class LocalCacheManager:
    """
    本地双重缓存管理器
    
    提供TTL和LRU两级缓存:
    - TTL缓存: 自动过期，适合查询结果
    - LRU缓存: 热点数据长期保存，最近最少使用淘汰
    """
    
    def __init__(self, ttl_size: int = 1000, lru_size: int = 500, default_ttl: int = 300):
        """
        初始化缓存管理器
        
        Args:
            ttl_size: TTL缓存大小
            lru_size: LRU缓存大小
            default_ttl: 默认TTL时间（秒）
        """
        self.ttl_cache = TTLCache(maxsize=ttl_size, ttl=default_ttl)
        self.lru_cache = LRUCache(maxsize=lru_size)
        self.lock = threading.RLock()  # 重入锁
        self.default_ttl = default_ttl
        
        # 统计信息
        self.stats = CacheStats()
        
        logger.info(f"本地缓存管理器初始化完成 - TTL: {ttl_size}, LRU: {lru_size}, 默认TTL: {default_ttl}s")
    
    def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值
        
        Args:
            key: 缓存键
            
        Returns:
            Optional[Any]: 缓存值，不存在返回None
        """
        with self.lock:
            # 先查TTL缓存
            if key in self.ttl_cache:
                value = self.ttl_cache[key]
                self.stats.ttl_hits += 1
                self.stats.update_hit_rate()
                logger.debug(f"TTL缓存命中: {key}")
                return value
            
            # 再查LRU缓存
            if key in self.lru_cache:
                value = self.lru_cache[key]
                self.stats.lru_hits += 1
                self.stats.update_hit_rate()
                
                # LRU命中时，同时更新到TTL缓存
                try:
                    self.ttl_cache[key] = value
                    logger.debug(f"LRU缓存命中并同步到TTL: {key}")
                except ValueError:
                    # TTL缓存可能已满，忽略错误
                    logger.debug(f"LRU缓存命中，TTL缓存已满: {key}")
                
                return value
            
            # 缓存未命中
            self.stats.misses += 1
            self.stats.update_hit_rate()
            logger.debug(f"缓存未命中: {key}")
            return None
    
    def set(self, key: str, value: Any, ttl: int = None, is_hot: bool = False) -> bool:
        """
        设置缓存值
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl: TTL时间，None使用默认值
            is_hot: 是否为热点数据（存入LRU缓存）
            
        Returns:
            bool: 设置成功返回True
        """
        with self.lock:
            try:
                # 设置TTL缓存
                if ttl is None:
                    ttl = self.default_ttl
                
                # 创建临时TTL缓存对象用于自定义TTL
                if ttl != self.default_ttl:
                    # 注意：cachetools的TTLCache不支持为单个项目设置不同的TTL
                    # 这里简化处理，使用默认TTL
                    ttl = self.default_ttl
                
                self.ttl_cache[key] = value
                
                # 热点数据同时存入LRU缓存
                if is_hot:
                    self.lru_cache[key] = value
                    logger.debug(f"热点数据存入双重缓存: {key}")
                else:
                    logger.debug(f"数据存入TTL缓存: {key}")
                
                self.stats.sets += 1
                self.stats.ttl_size = len(self.ttl_cache)
                self.stats.lru_size = len(self.lru_cache)
                
                return True
                
            except Exception as e:
                logger.warning(f"缓存设置失败 {key}: {e}")
                return False
    
    def invalidate(self, key: str) -> bool:
        """
        失效指定缓存键
        
        Args:
            key: 缓存键
            
        Returns:
            bool: 操作成功返回True
        """
        with self.lock:
            removed = False
            
            # 从TTL缓存移除
            if key in self.ttl_cache:
                del self.ttl_cache[key]
                removed = True
            
            # 从LRU缓存移除
            if key in self.lru_cache:
                del self.lru_cache[key]
                removed = True
            
            if removed:
                self.stats.invalidations += 1
                self.stats.ttl_size = len(self.ttl_cache)
                self.stats.lru_size = len(self.lru_cache)
                logger.debug(f"缓存失效: {key}")
            
            return removed
    
    def invalidate_pattern(self, pattern: str) -> int:
        """
        按模式失效缓存
        
        Args:
            pattern: 匹配模式
            
        Returns:
            int: 失效的缓存项数量
        """
        with self.lock:
            removed_count = 0
            
            # 收集要移除的键
            ttl_keys_to_remove = [k for k in list(self.ttl_cache.keys()) if pattern in k]
            lru_keys_to_remove = [k for k in list(self.lru_cache.keys()) if pattern in k]
            
            # 移除TTL缓存中的键
            for key in ttl_keys_to_remove:
                del self.ttl_cache[key]
                removed_count += 1
            
            # 移除LRU缓存中的键
            for key in lru_keys_to_remove:
                if key not in ttl_keys_to_remove:  # 避免重复计数
                    removed_count += 1
                del self.lru_cache[key]
            
            if removed_count > 0:
                self.stats.invalidations += removed_count
                self.stats.ttl_size = len(self.ttl_cache)
                self.stats.lru_size = len(self.lru_cache)
                logger.info(f"按模式失效缓存: {pattern} -> {removed_count} 项")
            
            return removed_count
    
    def clear(self) -> None:
        """清空所有缓存"""
        with self.lock:
            self.ttl_cache.clear()
            self.lru_cache.clear()
            self.stats = CacheStats()
            logger.info("缓存已清空")
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取缓存统计信息
        
        Returns:
            Dict[str, Any]: 统计信息字典
        """
        with self.lock:
            self.stats.ttl_size = len(self.ttl_cache)
            self.stats.lru_size = len(self.lru_cache)
            self.stats.update_hit_rate()
            
            return {
                'ttl_cache_size': self.stats.ttl_size,
                'lru_cache_size': self.stats.lru_size,
                'ttl_hits': self.stats.ttl_hits,
                'lru_hits': self.stats.lru_hits,
                'misses': self.stats.misses,
                'sets': self.stats.sets,
                'invalidations': self.stats.invalidations,
                'hit_rate': round(self.stats.hit_rate * 100, 2),
                'total_hits': self.stats.ttl_hits + self.stats.lru_hits,
                'total_requests': self.stats.ttl_hits + self.stats.lru_hits + self.stats.misses,
                'memory_usage_estimate': self._estimate_memory_usage()
            }
    
    def _estimate_memory_usage(self) -> Dict[str, int]:
        """估算内存使用量"""
        import sys
        
        ttl_size = sum(sys.getsizeof(k) + sys.getsizeof(v) for k, v in self.ttl_cache.items())
        lru_size = sum(sys.getsizeof(k) + sys.getsizeof(v) for k, v in self.lru_cache.items())
        
        return {
            'ttl_bytes': ttl_size,
            'lru_bytes': lru_size,
            'total_bytes': ttl_size + lru_size,
            'total_mb': round((ttl_size + lru_size) / 1024 / 1024, 2)
        }
    
    def warmup(self, warmup_data: Dict[str, Any]) -> None:
        """
        预热缓存
        
        Args:
            warmup_data: 预热数据字典 {key: value}
        """
        with self.lock:
            for key, value in warmup_data.items():
                # 预热数据通常是热点数据
                self.set(key, value, is_hot=True)
            
            logger.info(f"缓存预热完成，预热 {len(warmup_data)} 项数据")
    
    def contains(self, key: str) -> bool:
        """检查缓存中是否存在指定键"""
        with self.lock:
            return key in self.ttl_cache or key in self.lru_cache
    
    def size(self) -> Dict[str, int]:
        """获取缓存大小信息"""
        with self.lock:
            return {
                'ttl_size': len(self.ttl_cache),
                'lru_size': len(self.lru_cache),
                'total_size': len(self.ttl_cache) + len(self.lru_cache)
            }

# 全局缓存管理器实例
cache_manager = LocalCacheManager()

def get_cache_manager() -> LocalCacheManager:
    """获取全局缓存管理器实例"""
    return cache_manager

def init_cache_manager(ttl_size: int = 1000, lru_size: int = 500, default_ttl: int = 300) -> LocalCacheManager:
    """
    初始化全局缓存管理器
    
    Args:
        ttl_size: TTL缓存大小
        lru_size: LRU缓存大小
        default_ttl: 默认TTL时间
        
    Returns:
        LocalCacheManager: 缓存管理器实例
    """
    global cache_manager
    cache_manager = LocalCacheManager(ttl_size, lru_size, default_ttl)
    return cache_manager