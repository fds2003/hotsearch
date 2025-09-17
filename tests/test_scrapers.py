"""
爬虫模块单元测试
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock

from scrapers.base import EnhancedBaseScraper, ScraperConfig, HotSearchItem, ScraperStatus
from scrapers.factory import ScraperFactory, create_scraper
from scrapers.weibo import WeiboScraper


class TestScraperConfig:
    """测试爬虫配置"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = ScraperConfig(platform='test')
        
        assert config.platform == 'test'
        assert config.timeout == 30.0
        assert config.max_retries == 3
        assert len(config.user_agents) > 0
        assert 'User-Agent' not in config.headers  # 默认headers不包含User-Agent
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = ScraperConfig(
            platform='custom',
            timeout=60.0,
            max_retries=5,
            rate_limit_delay=0.5
        )
        
        assert config.platform == 'custom'
        assert config.timeout == 60.0
        assert config.max_retries == 5
        assert config.rate_limit_delay == 0.5


class TestHotSearchItem:
    """测试热搜项目数据类"""
    
    def test_basic_creation(self):
        """测试基本创建"""
        item = HotSearchItem(
            platform='test',
            title='测试标题',
            rank=1
        )
        
        assert item.platform == 'test'
        assert item.title == '测试标题'
        assert item.rank == 1
        assert item.created_at is not None
    
    def test_text_cleaning(self):
        """测试文本清理功能"""
        item = HotSearchItem(
            platform='test',
            title='  测试标题\n\t带空格  ',
            rank=1,
            description='  描述\n内容  '
        )
        
        assert item.title == '测试标题 带空格'
        assert item.description == '描述 内容'
    
    def test_keyword_extraction(self):
        """测试关键词提取"""
        item = HotSearchItem(
            platform='test',
            title='北京 天气 预报 明天 晴天',
            rank=1
        )
        
        keywords = item.keywords.split(',')
        assert len(keywords) <= 5
        assert '北京' in keywords
    
    def test_to_dict(self):
        """测试转换为字典"""
        item = HotSearchItem(
            platform='test',
            title='测试标题',
            rank=1,
            heat_value='100万'
        )
        
        data = item.to_dict()
        assert isinstance(data, dict)
        assert data['platform'] == 'test'
        assert data['title'] == '测试标题'
        assert data['rank'] == 1
        assert data['heat_value'] == '100万'


class MockScraper(EnhancedBaseScraper):
    """测试用的模拟爬虫"""
    
    async def _fetch_data(self):
        """模拟获取数据"""
        return [
            {'title': '模拟热搜1', 'heat_value': '100万'},
            {'title': '模拟热搜2', 'heat_value': '80万'}
        ]


class TestEnhancedBaseScraper:
    """测试增强爬虫基类"""
    
    @pytest.mark.asyncio
    async def test_scraper_initialization(self, sample_scraper_config):
        """测试爬虫初始化"""
        scraper = MockScraper(sample_scraper_config)
        
        assert scraper.config.platform == 'test'
        assert scraper.status == ScraperStatus.IDLE
        assert scraper.session is None
        assert scraper.stats['total_requests'] == 0
    
    @pytest.mark.asyncio
    async def test_context_manager(self, sample_scraper_config):
        """测试上下文管理器"""
        scraper = MockScraper(sample_scraper_config)
        
        async with scraper:
            assert scraper.session is not None
        
        assert scraper.session is None
    
    @pytest.mark.asyncio
    async def test_scrape_success(self, sample_scraper_config):
        """测试成功抓取"""
        scraper = MockScraper(sample_scraper_config)
        
        async with scraper:
            results = await scraper.scrape()
            
            assert len(results) == 2
            assert all(isinstance(item, HotSearchItem) for item in results)
            assert results[0].title == '模拟热搜1'
            assert results[0].rank == 1
            assert scraper.status == ScraperStatus.IDLE
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self, sample_scraper_config):
        """测试速率限制"""
        import time
        
        scraper = MockScraper(sample_scraper_config)
        
        start_time = time.time()
        await scraper.rate_limiter.wait()
        await scraper.rate_limiter.wait()
        end_time = time.time()
        
        # 应该至少等待了速率限制时间
        assert end_time - start_time >= sample_scraper_config.rate_limit_delay
    
    def test_get_stats(self, sample_scraper_config):
        """测试获取统计信息"""
        scraper = MockScraper(sample_scraper_config)
        scraper.stats['total_requests'] = 10
        scraper.stats['successful_requests'] = 8
        scraper.stats['total_time'] = 5.0
        
        stats = scraper.get_stats()
        
        assert stats['platform'] == 'test'
        assert stats['total_requests'] == 10
        assert stats['successful_requests'] == 8
        assert stats['success_rate'] == 0.8
        assert stats['average_response_time'] == 0.625


class TestScraperFactory:
    """测试爬虫工厂"""
    
    def test_factory_initialization(self):
        """测试工厂初始化"""
        factory = ScraperFactory()
        
        assert len(factory._scrapers) == 0
        assert len(factory._instances) == 0
    
    def test_register_scraper(self):
        """测试注册爬虫"""
        factory = ScraperFactory()
        factory.register_scraper('mock', MockScraper)
        
        assert 'mock' in factory._scrapers
        assert factory.is_platform_supported('mock')
    
    def test_create_scraper(self, sample_scraper_config):
        """测试创建爬虫"""
        factory = ScraperFactory()
        factory.register_scraper('test', MockScraper)
        
        scraper = factory.create_scraper('test', sample_scraper_config)
        
        assert isinstance(scraper, MockScraper)
        assert scraper.config.platform == 'test'
    
    def test_create_scraper_unknown_platform(self):
        """测试创建未知平台爬虫"""
        factory = ScraperFactory()
        
        with pytest.raises(ValueError, match="未注册的爬虫平台"):
            factory.create_scraper('unknown')
    
    def test_get_available_platforms(self):
        """测试获取可用平台"""
        factory = ScraperFactory()
        factory.register_scraper('platform1', MockScraper)
        factory.register_scraper('platform2', MockScraper)
        
        platforms = factory.get_available_platforms()
        
        assert 'platform1' in platforms
        assert 'platform2' in platforms
        assert len(platforms) == 2


class FailingScraper(EnhancedBaseScraper):
    """失败的测试爬虫"""
    
    async def _fetch_data(self):
        """模拟抓取失败"""
        raise Exception("模拟网络错误")


class TestScraperErrorHandling:
    """测试爬虫错误处理"""
    
    @pytest.mark.asyncio
    async def test_scrape_failure(self, sample_scraper_config):
        """测试抓取失败处理"""
        scraper = FailingScraper(sample_scraper_config)
        
        with pytest.raises(Exception, match="模拟网络错误"):
            async with scraper:
                await scraper.scrape()
        
        assert scraper.status == ScraperStatus.IDLE  # 最终状态应该重置
    
    @pytest.mark.asyncio 
    async def test_safe_request_retry(self, sample_scraper_config, mock_http_response):
        """测试安全请求重试机制"""
        scraper = MockScraper(sample_scraper_config)
        
        with patch.object(scraper.anti_crawler, 'safe_request') as mock_request:
            # 模拟前两次失败，第三次成功
            mock_request.side_effect = [
                Exception("第一次失败"),
                Exception("第二次失败"), 
                mock_http_response
            ]
            
            async with scraper:
                response = await scraper._safe_request('GET', 'https://test.com')
                
                assert response == mock_http_response
                assert mock_request.call_count == 3  # 重试了2次
                assert scraper.stats['retry_count'] == 2


@pytest.mark.integration
class TestWeiboScraper:
    """测试微博爬虫集成"""
    
    @pytest.mark.asyncio
    async def test_weibo_scraper_creation(self):
        """测试微博爬虫创建"""
        try:
            from scrapers.weibo import WeiboScraper
            scraper = create_scraper('weibo')
            assert isinstance(scraper, WeiboScraper)
        except ImportError:
            pytest.skip("微博爬虫模块未实现")
    
    @pytest.mark.asyncio
    async def test_weibo_data_structure(self):
        """测试微博数据结构"""
        try:
            scraper = create_scraper('weibo')
            # 这里只测试结构，不做实际网络请求
            assert scraper.config.platform == 'weibo'
            assert scraper.config.timeout > 0
        except (ImportError, ValueError):
            pytest.skip("微博爬虫未完全实现")