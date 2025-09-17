"""
缓存系统单元测试
"""

import pytest
import time
import threading
from unittest.mock import patch, MagicMock

from cache.local_cache import LocalCacheManager, CacheKey, CacheStats
from cache.decorators import cache_result


class TestCacheKey:
    """测试缓存键生成"""
    
    def test_generate_basic(self):
        """测试基本键生成"""
        key = CacheKey.generate("test", param1="value1", param2="value2")
        
        assert key.startswith("test:")
        assert len(key) > len("test:")  # 应该有哈希部分
    
    def test_generate_consistent(self):
        """测试生成的一致性"""
        key1 = CacheKey.generate("test", param1="value1", param2="value2")
        key2 = CacheKey.generate("test", param2="value2", param1="value1")  # 参数顺序不同
        
        assert key1 == key2  # 应该生成相同的键
    
    def test_hot_searches_key(self):
        """测试热搜键生成"""
        key = CacheKey.hot_searches(platform="weibo", limit=50)
        
        assert key.startswith("hot_searches:")
    
    def test_trending_keywords_key(self):
        """测试关键词键生成"""
        key = CacheKey.trending_keywords(hours=24, limit=20)
        
        assert key.startswith("trending_keywords:")
    
    def test_ai_content_key(self):
        """测试AI内容键生成"""
        key = CacheKey.ai_content(title="测试标题", category="娱乐")
        
        assert key.startswith("ai_content:")


class TestCacheStats:
    """测试缓存统计"""
    
    def test_stats_initialization(self):
        """测试统计初始化"""
        stats = CacheStats()
        
        assert stats.ttl_hits == 0
        assert stats.lru_hits == 0
        assert stats.misses == 0
        assert stats.hit_rate == 0.0
    
    def test_hit_rate_calculation(self):
        """测试命中率计算"""
        stats = CacheStats()
        stats.ttl_hits = 5
        stats.lru_hits = 3
        stats.misses = 2
        
        stats.update_hit_rate()
        
        assert stats.hit_rate == 0.8  # 8/10


class TestLocalCacheManager:
    """测试本地缓存管理器"""
    
    def test_initialization(self):
        """测试初始化"""
        cache = LocalCacheManager(ttl_size=100, lru_size=50, default_ttl=300)
        
        assert len(cache.ttl_cache) == 0
        assert len(cache.lru_cache) == 0
        assert cache.default_ttl == 300
    
    def test_basic_set_get(self, test_cache):
        """测试基本的存取操作"""
        test_data = {"key": "value", "number": 123}
        
        # 设置缓存
        success = test_cache.set("test_key", test_data)
        assert success is True
        
        # 获取缓存
        cached_data = test_cache.get("test_key")
        assert cached_data == test_data
    
    def test_cache_miss(self, test_cache):
        """测试缓存未命中"""
        result = test_cache.get("non_existent_key")
        
        assert result is None
        assert test_cache.stats.misses == 1
    
    def test_ttl_cache_hit(self, test_cache):
        """测试TTL缓存命中"""
        test_cache.set("ttl_test", "ttl_value")
        result = test_cache.get("ttl_test")
        
        assert result == "ttl_value"
        assert test_cache.stats.ttl_hits == 1
    
    def test_lru_cache_hit(self, test_cache):
        """测试LRU缓存命中"""
        # 存入热点数据到LRU缓存
        test_cache.set("lru_test", "lru_value", is_hot=True)
        
        # 清除TTL缓存中的数据（模拟过期）
        test_cache.ttl_cache.clear()
        
        # 获取数据应该从LRU缓存命中
        result = test_cache.get("lru_test")
        
        assert result == "lru_value"
        assert test_cache.stats.lru_hits >= 1
    
    def test_cache_invalidation(self, test_cache):
        """测试缓存失效"""
        test_cache.set("invalidate_test", "test_value", is_hot=True)
        
        # 验证数据存在
        assert test_cache.get("invalidate_test") == "test_value"
        
        # 失效缓存
        success = test_cache.invalidate("invalidate_test")
        assert success is True
        
        # 验证数据已清除
        assert test_cache.get("invalidate_test") is None
    
    def test_pattern_invalidation(self, test_cache):
        """测试模式失效"""
        test_cache.set("user:123:profile", "profile1")
        test_cache.set("user:456:profile", "profile2")
        test_cache.set("post:789:content", "content1")
        
        # 按模式失效用户相关缓存
        count = test_cache.invalidate_pattern("user:")
        assert count == 2
        
        # 验证用户缓存被清除
        assert test_cache.get("user:123:profile") is None
        assert test_cache.get("user:456:profile") is None
        
        # 验证其他缓存仍存在
        assert test_cache.get("post:789:content") == "content1"
    
    def test_cache_clear(self, test_cache):
        """测试清空缓存"""
        test_cache.set("key1", "value1")
        test_cache.set("key2", "value2", is_hot=True)
        
        # 验证数据存在
        assert test_cache.size()['total_size'] == 2
        
        # 清空缓存
        test_cache.clear()
        
        # 验证缓存已清空
        assert test_cache.size()['total_size'] == 0
        assert test_cache.get("key1") is None
        assert test_cache.get("key2") is None
    
    def test_cache_stats(self, test_cache):
        """测试缓存统计"""
        # 设置一些数据
        test_cache.set("key1", "value1")
        test_cache.set("key2", "value2", is_hot=True)
        
        # 访问数据
        test_cache.get("key1")  # TTL命中
        test_cache.get("key2")  # TTL命中
        test_cache.get("key3")  # 未命中
        
        stats = test_cache.get_stats()
        
        assert stats['ttl_cache_size'] >= 0
        assert stats['lru_cache_size'] >= 0
        assert stats['total_hits'] >= 2
        assert stats['misses'] >= 1
        assert stats['hit_rate'] > 0
    
    def test_thread_safety(self, test_cache):
        """测试线程安全"""
        results = []
        
        def worker(thread_id):
            for i in range(10):
                key = f"thread_{thread_id}_key_{i}"
                value = f"thread_{thread_id}_value_{i}"
                
                # 设置值
                test_cache.set(key, value)
                
                # 获取值
                retrieved = test_cache.get(key)
                results.append(retrieved == value)
        
        threads = []
        for i in range(5):
            thread = threading.Thread(target=worker, args=(i,))
            threads.append(thread)
            thread.start()
        
        for thread in threads:
            thread.join()
        
        # 所有操作都应该成功
        assert all(results)
    
    def test_memory_estimation(self, test_cache):
        """测试内存使用估算"""
        test_cache.set("memory_test", "x" * 1000)  # 1KB数据
        
        stats = test_cache.get_stats()
        memory_info = stats['memory_usage_estimate']
        
        assert memory_info['total_bytes'] > 0
        assert memory_info['total_mb'] >= 0
    
    def test_cache_warmup(self, test_cache):
        """测试缓存预热"""
        warmup_data = {
            "warmup_key1": "warmup_value1",
            "warmup_key2": "warmup_value2",
            "warmup_key3": "warmup_value3"
        }
        
        test_cache.warmup(warmup_data)
        
        # 验证预热数据已加载
        for key, value in warmup_data.items():
            assert test_cache.get(key) == value
            assert test_cache.contains(key) is True


class TestCacheDecorator:
    """测试缓存装饰器"""
    
    def test_basic_caching(self):
        """测试基本缓存功能"""
        call_count = 0
        
        @cache_result(key_prefix="test_func", ttl=60)
        def expensive_function(param1, param2=None):
            nonlocal call_count
            call_count += 1
            return f"result_{param1}_{param2}"
        
        # 第一次调用
        result1 = expensive_function("hello", param2="world")
        assert result1 == "result_hello_world"
        assert call_count == 1
        
        # 第二次调用应该使用缓存
        result2 = expensive_function("hello", param2="world")
        assert result2 == "result_hello_world"
        assert call_count == 1  # 未增加
    
    def test_cache_with_different_params(self):
        """测试不同参数的缓存"""
        call_count = 0
        
        @cache_result(key_prefix="param_test", ttl=60)
        def param_function(x, y):
            nonlocal call_count
            call_count += 1
            return x + y
        
        # 不同参数应该产生不同的缓存
        result1 = param_function(1, 2)
        result2 = param_function(3, 4)
        result3 = param_function(1, 2)  # 重复参数，使用缓存
        
        assert result1 == 3
        assert result2 == 7
        assert result3 == 3
        assert call_count == 2  # 只调用了两次
    
    @pytest.mark.asyncio
    async def test_async_caching(self):
        """测试异步函数缓存"""
        call_count = 0
        
        @cache_result(key_prefix="async_test", ttl=60)
        async def async_function(value):
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.01)  # 模拟异步操作
            return f"async_result_{value}"
        
        # 第一次调用
        result1 = await async_function("test")
        assert result1 == "async_result_test"
        assert call_count == 1
        
        # 第二次调用使用缓存
        result2 = await async_function("test")
        assert result2 == "async_result_test"
        assert call_count == 1
    
    def test_cache_performance_improvement(self):
        """测试缓存性能提升"""
        @cache_result(key_prefix="performance_test", ttl=60)
        def slow_function():
            time.sleep(0.1)  # 模拟慢操作
            return "slow_result"
        
        # 第一次调用（慢）
        start_time = time.time()
        result1 = slow_function()
        first_call_time = time.time() - start_time
        
        # 第二次调用（使用缓存，快）
        start_time = time.time()
        result2 = slow_function()
        second_call_time = time.time() - start_time
        
        assert result1 == result2 == "slow_result"
        assert first_call_time > second_call_time * 10  # 应该有显著性能提升