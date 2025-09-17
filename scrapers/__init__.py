"""
Scrapers包 - 统一的爬虫模块

提供:
- EnhancedBaseScraper: 增强版爬虫基类
- ScraperFactory: 爬虫工厂
- HotSearchItem: 热搜数据模型
- ScraperConfig: 爬虫配置模型
"""

from .base import (
    EnhancedBaseScraper,
    HotSearchItem,
    ScraperConfig,
    ScraperStatus,
    RateLimiter,
    get_scraper_config,
    PLATFORM_CONFIGS
)

from .factory import (
    ScraperFactory,
    scraper_factory,
    register_scraper,
    create_scraper,
    get_available_platforms,
    scrape_platform,
    scrape_all_platforms
)

# 导入所有爬虫实现以触发注册
from .weibo import WeiboScraper
from .baidu import BaiduScraper
from .zhihu import ZhihuScraper
from .bilibili import BiliBiliScraper
from .toutiao import ToutiaoScraper
from .xiaohongshu import XiaohongshuScraper
from .netease import NeteaseScraper
from .sina import SinaScraper

__all__ = [
    # 基础类
    'EnhancedBaseScraper',
    'HotSearchItem', 
    'ScraperConfig',
    'ScraperStatus',
    'RateLimiter',
    
    # 工厂相关
    'ScraperFactory',
    'scraper_factory',
    
    # 便捷函数
    'register_scraper',
    'create_scraper',
    'get_available_platforms',
    'scrape_platform',
    'scrape_all_platforms',
    'get_scraper_config',
    
    # 配置
    'PLATFORM_CONFIGS'
]