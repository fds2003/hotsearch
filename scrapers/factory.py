"""
爬虫工厂模块 - 统一的爬虫创建和管理
实现工厂模式，简化爬虫实例化，支持配置驱动
"""

from typing import Dict, List, Optional, Type
from .base import EnhancedBaseScraper, ScraperConfig, get_scraper_config
import logging

logger = logging.getLogger(__name__)

class ScraperFactory:
    """爬虫工厂类"""
    
    def __init__(self):
        self._scrapers: Dict[str, Type[EnhancedBaseScraper]] = {}
        self._instances: Dict[str, EnhancedBaseScraper] = {}
    
    def register_scraper(self, platform: str, scraper_class: Type[EnhancedBaseScraper]):
        """
        注册爬虫类
        
        Args:
            platform: 平台名称
            scraper_class: 爬虫类
        """
        self._scrapers[platform] = scraper_class
        logger.info(f"已注册爬虫: {platform} -> {scraper_class.__name__}")
    
    def create_scraper(self, platform: str, config: Optional[ScraperConfig] = None) -> EnhancedBaseScraper:
        """
        创建爬虫实例
        
        Args:
            platform: 平台名称
            config: 可选的自定义配置
            
        Returns:
            EnhancedBaseScraper: 爬虫实例
            
        Raises:
            ValueError: 如果平台未注册
        """
        if platform not in self._scrapers:
            raise ValueError(f"未注册的爬虫平台: {platform}")
        
        scraper_class = self._scrapers[platform]
        
        # 使用提供的配置或默认配置
        if config is None:
            config = get_scraper_config(platform)
        
        # 创建实例
        scraper_instance = scraper_class(config)
        logger.debug(f"创建了 {platform} 爬虫实例")
        
        return scraper_instance
    
    def get_or_create_scraper(self, platform: str, config: Optional[ScraperConfig] = None) -> EnhancedBaseScraper:
        """
        获取或创建爬虫实例（单例模式）
        
        Args:
            platform: 平台名称
            config: 可选的自定义配置
            
        Returns:
            EnhancedBaseScraper: 爬虫实例
        """
        if platform not in self._instances:
            self._instances[platform] = self.create_scraper(platform, config)
        
        return self._instances[platform]
    
    def get_available_platforms(self) -> List[str]:
        """获取所有可用的平台列表"""
        return list(self._scrapers.keys())
    
    def is_platform_supported(self, platform: str) -> bool:
        """检查平台是否被支持"""
        return platform in self._scrapers
    
    async def close_all(self):
        """关闭所有爬虫实例"""
        for platform, scraper in self._instances.items():
            try:
                await scraper.close()
                logger.debug(f"关闭了 {platform} 爬虫实例")
            except Exception as e:
                logger.error(f"关闭 {platform} 爬虫时出错: {e}")
        
        self._instances.clear()
    
    async def scrape_all(self, platforms: Optional[List[str]] = None) -> Dict[str, List]:
        """
        批量抓取多个平台的数据
        
        Args:
            platforms: 要抓取的平台列表，None表示抓取所有平台
            
        Returns:
            Dict[str, List]: 各平台的抓取结果
        """
        if platforms is None:
            platforms = self.get_available_platforms()
        
        results = {}
        
        for platform in platforms:
            try:
                scraper = self.get_or_create_scraper(platform)
                async with scraper:
                    items = await scraper.scrape()
                    results[platform] = [item.to_dict() for item in items]
                    logger.info(f"{platform} 抓取完成: {len(items)} 条数据")
            except Exception as e:
                logger.error(f"{platform} 抓取失败: {e}")
                results[platform] = []
        
        return results
    
    def get_scrapers_stats(self) -> Dict[str, Dict]:
        """获取所有爬虫的统计信息"""
        stats = {}
        for platform, scraper in self._instances.items():
            stats[platform] = scraper.get_stats()
        return stats

# 全局工厂实例
scraper_factory = ScraperFactory()

# 便捷函数
def register_scraper(platform: str, scraper_class: Type[EnhancedBaseScraper]):
    """注册爬虫类的便捷函数"""
    scraper_factory.register_scraper(platform, scraper_class)

def create_scraper(platform: str, config: Optional[ScraperConfig] = None) -> EnhancedBaseScraper:
    """创建爬虫实例的便捷函数"""
    return scraper_factory.create_scraper(platform, config)

def get_available_platforms() -> List[str]:
    """获取可用平台列表的便捷函数"""
    return scraper_factory.get_available_platforms()

async def scrape_platform(platform: str, config: Optional[ScraperConfig] = None) -> List:
    """抓取单个平台数据的便捷函数"""
    scraper = create_scraper(platform, config)
    async with scraper:
        items = await scraper.scrape()
        return [item.to_dict() for item in items]

async def scrape_all_platforms(platforms: Optional[List[str]] = None) -> Dict[str, List]:
    """抓取所有平台数据的便捷函数"""
    return await scraper_factory.scrape_all(platforms)