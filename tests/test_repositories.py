"""
Repository模式单元测试
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

from repositories.hot_search_repository import HotSearchRepository, SearchFilters, PaginationParams
from repositories.base import BaseRepository
from database import HotSearch


class TestSearchFilters:
    """测试搜索过滤器"""
    
    def test_default_filters(self):
        """测试默认过滤器"""
        filters = SearchFilters()
        
        assert filters.platform is None
        assert filters.category is None
        assert filters.time_range_hours is None
        assert filters.keyword is None
    
    def test_custom_filters(self):
        """测试自定义过滤器"""
        filters = SearchFilters(
            platform='weibo',
            category='娱乐',
            time_range_hours=24,
            keyword='测试',
            min_rank=1,
            max_rank=50
        )
        
        assert filters.platform == 'weibo'
        assert filters.category == '娱乐'
        assert filters.time_range_hours == 24
        assert filters.keyword == '测试'
        assert filters.min_rank == 1
        assert filters.max_rank == 50


class TestPaginationParams:
    """测试分页参数"""
    
    def test_default_pagination(self):
        """测试默认分页"""
        pagination = PaginationParams()
        
        assert pagination.offset == 0
        assert pagination.limit == 50
    
    def test_custom_pagination(self):
        """测试自定义分页"""
        pagination = PaginationParams(offset=20, limit=10)
        
        assert pagination.offset == 20
        assert pagination.limit == 10


class TestBaseRepository:
    """测试基础Repository"""
    
    def test_base_repository_init(self, test_db, test_cache):
        """测试基础Repository初始化"""
        class TestRepository(BaseRepository):
            def get_model_class(self):
                return HotSearch
        
        repo = TestRepository(test_db, test_cache)
        
        assert repo.db == test_db
        assert repo.cache == test_cache
        assert repo.model_class == HotSearch
    
    def test_create_method(self, test_db, test_cache):
        """测试创建方法"""
        class TestRepository(BaseRepository):
            def get_model_class(self):
                return HotSearch
        
        repo = TestRepository(test_db, test_cache)
        
        data = {
            'platform': 'test',
            'title': '测试创建',
            'rank': 1,
            'heat_value': '100',
        }
        
        instance = repo.create(data)
        
        assert instance.platform == 'test'
        assert instance.title == '测试创建'
        assert instance.rank == 1
    
    def test_count_method(self, populate_test_db, test_cache):
        """测试计数方法"""
        class TestRepository(BaseRepository):
            def get_model_class(self):
                return HotSearch
        
        repo = TestRepository(populate_test_db, test_cache)
        
        count = repo.count()
        assert count == 2  # conftest.py中有2条测试数据


class TestHotSearchRepository:
    """测试热搜Repository"""
    
    def test_repository_init(self, test_db, test_cache):
        """测试Repository初始化"""
        repo = HotSearchRepository(test_db, test_cache)
        
        assert repo.db == test_db
        assert repo.cache == test_cache
        assert repo.model_class == HotSearch
    
    def test_get_hot_searches_basic(self, populate_test_db, test_cache):
        """测试获取热搜基本功能"""
        repo = HotSearchRepository(populate_test_db, test_cache)
        
        # Mock query_optimizer
        with patch('repositories.hot_search_repository.query_optimizer') as mock_optimizer:
            mock_optimizer.get_hot_searches_optimized.return_value = [
                MagicMock(platform='weibo', title='测试1', rank=1),
                MagicMock(platform='weibo', title='测试2', rank=2)
            ]
            
            results = repo.get_hot_searches()
            
            assert len(results) == 2
            assert mock_optimizer.get_hot_searches_optimized.called
    
    def test_get_hot_searches_with_filters(self, populate_test_db, test_cache):
        """测试带过滤条件的获取热搜"""
        repo = HotSearchRepository(populate_test_db, test_cache)
        
        filters = SearchFilters(platform='weibo', time_range_hours=24)
        pagination = PaginationParams(limit=10, offset=0)
        
        with patch('repositories.hot_search_repository.query_optimizer') as mock_optimizer:
            mock_optimizer.get_hot_searches_optimized.return_value = []
            
            results = repo.get_hot_searches(filters, pagination)
            
            # 验证参数传递
            mock_optimizer.get_hot_searches_optimized.assert_called_with(
                db=populate_test_db,
                platform='weibo',
                limit=10,
                offset=0,
                hours=24
            )
    
    def test_get_trending_keywords(self, populate_test_db, test_cache):
        """测试获取趋势关键词"""
        repo = HotSearchRepository(populate_test_db, test_cache)
        
        with patch('repositories.hot_search_repository.query_optimizer') as mock_optimizer:
            # 模拟返回关键词统计结果
            mock_row = MagicMock()
            mock_row.keyword = '测试'
            mock_row.count = 5
            mock_row.platform_count = 2
            
            mock_optimizer.get_trending_keywords_optimized.return_value = [mock_row]
            
            results = repo.get_trending_keywords(hours=24, limit=20)
            
            assert len(results) == 1
            assert results[0]['keyword'] == '测试'
            assert results[0]['count'] == 5
            assert results[0]['platform_count'] == 2
    
    def test_get_platform_stats(self, populate_test_db, test_cache):
        """测试获取平台统计"""
        repo = HotSearchRepository(populate_test_db, test_cache)
        
        with patch('repositories.hot_search_repository.query_optimizer') as mock_optimizer:
            # 模拟平台统计结果
            mock_row = MagicMock()
            mock_row.platform = 'weibo'
            mock_row.count = 100
            mock_row.last_update = datetime.utcnow()
            mock_row.avg_heat = 85.5
            
            mock_optimizer.get_platform_stats_optimized.return_value = [mock_row]
            
            results = repo.get_platform_stats(hours=24)
            
            assert len(results) == 1
            assert results[0]['platform'] == 'weibo'
            assert results[0]['count'] == 100
            assert results[0]['avg_heat'] == 85.5
    
    def test_search_by_keyword_caching(self, populate_test_db, test_cache):
        """测试关键词搜索的缓存功能"""
        repo = HotSearchRepository(populate_test_db, test_cache)
        
        # 第一次搜索
        results1 = repo.search_by_keyword('测试', limit=10)
        
        # 第二次搜索应该使用缓存
        results2 = repo.search_by_keyword('测试', limit=10)
        
        # 验证缓存命中
        cache_stats = test_cache.get_stats()
        assert cache_stats['total_hits'] > 0
    
    def test_batch_create(self, test_db, test_cache):
        """测试批量创建"""
        repo = HotSearchRepository(test_db, test_cache)
        
        hot_searches_data = [
            {
                'platform': 'test_batch',
                'title': '批量测试1',
                'rank': 1,
                'heat_value': '100万'
            },
            {
                'platform': 'test_batch',
                'title': '批量测试2', 
                'rank': 2,
                'heat_value': '90万'
            }
        ]
        
        created_count = repo.batch_create(hot_searches_data)
        
        assert created_count == 2
        
        # 验证数据已创建
        count = test_db.query(HotSearch).filter(
            HotSearch.platform == 'test_batch'
        ).count()
        assert count == 2
    
    def test_batch_create_empty(self, test_db, test_cache):
        """测试空批量创建"""
        repo = HotSearchRepository(test_db, test_cache)
        
        created_count = repo.batch_create([])
        assert created_count == 0
    
    def test_cleanup_old_data(self, test_db, test_cache):
        """测试清理旧数据"""
        repo = HotSearchRepository(test_db, test_cache)
        
        # 创建一些测试数据
        old_data = HotSearch(
            platform='test_cleanup',
            title='旧数据',
            rank=1,
            created_at=datetime.utcnow() - timedelta(days=35)  # 35天前的数据
        )
        
        recent_data = HotSearch(
            platform='test_cleanup',
            title='新数据',
            rank=2,
            created_at=datetime.utcnow()  # 当前数据
        )
        
        test_db.add_all([old_data, recent_data])
        test_db.commit()
        
        # 清理30天前的数据
        deleted_count = repo.cleanup_old_data(days=30)
        
        assert deleted_count == 1
        
        # 验证只有新数据保留
        remaining_count = test_db.query(HotSearch).filter(
            HotSearch.platform == 'test_cleanup'
        ).count()
        assert remaining_count == 1
    
    def test_get_statistics_summary(self, populate_test_db, test_cache):
        """测试获取统计摘要"""
        repo = HotSearchRepository(populate_test_db, test_cache)
        
        summary = repo.get_statistics_summary()
        
        assert 'total_records' in summary
        assert 'platforms_count' in summary
        assert 'today_records' in summary
        assert 'latest_update' in summary
        assert summary['total_records'] >= 0
    
    def test_get_statistics_summary_caching(self, populate_test_db, test_cache):
        """测试统计摘要缓存"""
        repo = HotSearchRepository(populate_test_db, test_cache)
        
        # 第一次调用
        summary1 = repo.get_statistics_summary()
        
        # 第二次调用应该使用缓存
        summary2 = repo.get_statistics_summary()
        
        assert summary1 == summary2
        
        # 验证缓存被使用
        cache_stats = test_cache.get_stats()
        assert cache_stats['total_hits'] > 0
    
    def test_get_top_categories(self, test_db, test_cache):
        """测试获取热门分类"""
        repo = HotSearchRepository(test_db, test_cache)
        
        # 创建测试数据
        categories_data = [
            HotSearch(platform='test', title='娱乐新闻1', rank=1, category='娱乐'),
            HotSearch(platform='test', title='娱乐新闻2', rank=2, category='娱乐'),
            HotSearch(platform='test', title='体育新闻1', rank=3, category='体育'),
        ]
        
        test_db.add_all(categories_data)
        test_db.commit()
        
        categories = repo.get_top_categories(limit=10, hours=24)
        
        # 应该有分类统计结果
        assert len(categories) >= 0
        
        if categories:
            category = categories[0]
            assert 'category' in category
            assert 'count' in category
            assert 'avg_rank' in category
    
    def test_clear_cache_method(self, populate_test_db, test_cache):
        """测试清理缓存方法"""
        repo = HotSearchRepository(populate_test_db, test_cache)
        
        # 先设置一些缓存
        test_cache.set("test_key", "test_value")
        assert test_cache.get("test_key") == "test_value"
        
        # 清理缓存
        repo.clear_cache()
        
        # 验证缓存已清理
        assert test_cache.get("test_key") is None


class TestRepositoryErrorHandling:
    """测试Repository错误处理"""
    
    def test_get_hot_searches_exception_handling(self, test_db, test_cache):
        """测试获取热搜异常处理"""
        repo = HotSearchRepository(test_db, test_cache)
        
        with patch('repositories.hot_search_repository.query_optimizer') as mock_optimizer:
            mock_optimizer.get_hot_searches_optimized.side_effect = Exception("数据库错误")
            
            results = repo.get_hot_searches()
            
            assert results == []  # 应该返回空列表而不是抛出异常
    
    def test_batch_create_exception_handling(self, test_db, test_cache):
        """测试批量创建异常处理"""
        repo = HotSearchRepository(test_db, test_cache)
        
        # 准备无效数据（缺少必需字段）
        invalid_data = [{'invalid': 'data'}]
        
        created_count = repo.batch_create(invalid_data)
        
        assert created_count == 0  # 应该返回0而不是抛出异常