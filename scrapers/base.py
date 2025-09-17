"""
爬虫基类模块 - 提供统一的爬虫接口和通用功能
重构后的架构，消除代码重复，提供统一的错误处理和配置管理
"""

import httpx
import asyncio
import time
import random
import logging
from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from enum import Enum
from anti_crawler import anti_crawler_tools

logger = logging.getLogger(__name__)

class ScraperStatus(Enum):
    """爬虫状态枚举"""
    IDLE = "idle"
    RUNNING = "running" 
    SUCCESS = "success"
    FAILED = "failed"
    RETRYING = "retrying"

@dataclass
class ScraperConfig:
    """爬虫配置数据类"""
    platform: str
    timeout: float = 30.0
    connect_timeout: float = 10.0
    max_retries: int = 3
    retry_delay: float = 1.0
    max_connections: int = 10
    max_keepalive: int = 5
    rate_limit_delay: float = 0.1
    user_agents: Optional[List[str]] = None
    headers: Optional[Dict[str, str]] = None
    
    def __post_init__(self):
        if self.user_agents is None:
            self.user_agents = self._get_default_user_agents()
        if self.headers is None:
            self.headers = self._get_default_headers()
    
    def _get_default_user_agents(self) -> List[str]:
        return [
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (iPhone; CPU iPhone OS 14_7_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.1.2 Mobile/15E148 Safari/604.1',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ]
    
    def _get_default_headers(self) -> Dict[str, str]:
        return {
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'max-age=0',
            'DNT': '1'
        }

@dataclass 
class HotSearchItem:
    """热搜条目数据类"""
    platform: str
    title: str
    rank: int
    heat_value: str = ""
    url: str = ""
    category: str = ""
    description: str = ""
    keywords: str = ""
    created_at: Optional[float] = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = time.time()
        
        # 数据清理和验证
        self.title = self._clean_text(self.title)
        self.description = self._clean_text(self.description)
        
        # 如果没有关键词，从标题提取
        if not self.keywords and self.title:
            self.keywords = self._extract_keywords(self.title)
    
    def _clean_text(self, text: str) -> str:
        """清理文本内容"""
        if not text:
            return ""
        # 移除多余空格、换行符等
        import re
        text = re.sub(r'\s+', ' ', text.strip())
        return text[:200]  # 限制长度
    
    def _extract_keywords(self, title: str) -> str:
        """从标题提取关键词（简化版）"""
        import re
        # 移除特殊符号，按空格分词
        keywords = re.sub(r'[^\w\s\u4e00-\u9fff]', ' ', title)
        words = [w.strip() for w in keywords.split() if len(w.strip()) > 1]
        return ','.join(words[:5])  # 最多5个关键词
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        from datetime import datetime
        
        return {
            'platform': self.platform,
            'title': self.title,
            'rank': self.rank,
            'heat_value': self.heat_value,
            'url': self.url,
            'category': self.category,
            'description': self.description,
            'keywords': self.keywords,
            'created_at': datetime.fromtimestamp(self.created_at) if self.created_at else None
        }

class RateLimiter:
    """请求速率限制器"""
    
    def __init__(self, delay: float = 0.1):
        self.delay = delay
        self.last_request_time = 0
    
    async def wait(self):
        """等待以满足速率限制"""
        now = time.time()
        time_since_last = now - self.last_request_time
        if time_since_last < self.delay:
            await asyncio.sleep(self.delay - time_since_last)
        self.last_request_time = time.time()

class EnhancedBaseScraper(ABC):
    """
    增强版爬虫基类
    
    提供统一的：
    - 网络请求管理
    - 错误处理和重试机制
    - 速率限制
    - 用户代理轮换
    - 数据清理和验证
    - 性能监控
    """
    
    def __init__(self, config: ScraperConfig):
        self.config = config
        self.status = ScraperStatus.IDLE
        self.session: Optional[httpx.AsyncClient] = None
        self.rate_limiter = RateLimiter(config.rate_limit_delay)
        self.anti_crawler = anti_crawler_tools
        
        # 性能统计
        self.stats = {
            'total_requests': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'retry_count': 0,
            'total_time': 0.0,
            'last_success_time': None,
            'last_error': None
        }
        
        # 用户代理轮换
        self._current_ua_index = 0
        
    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self._init_session()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.close()
    
    async def _init_session(self):
        """初始化HTTP会话"""
        if self.session is None:
            self.session = httpx.AsyncClient(
                timeout=httpx.Timeout(
                    self.config.timeout, 
                    connect=self.config.connect_timeout
                ),
                limits=httpx.Limits(
                    max_keepalive_connections=self.config.max_keepalive,
                    max_connections=self.config.max_connections
                ),
                follow_redirects=True
            )
    
    def _get_random_headers(self) -> Dict[str, str]:
        """获取随机请求头"""
        headers = self.config.headers.copy()
        
        # 轮换User-Agent
        self._current_ua_index = (self._current_ua_index + 1) % len(self.config.user_agents)
        headers['User-Agent'] = self.config.user_agents[self._current_ua_index]
        
        # 添加平台特定的Referer
        if hasattr(self, '_get_platform_referer'):
            headers['Referer'] = self._get_platform_referer()
        
        return headers
    
    async def _safe_request(self, method: str, url: str, **kwargs) -> httpx.Response:
        """安全的HTTP请求，包含重试机制"""
        await self._init_session()
        await self.rate_limiter.wait()
        
        # 合并请求头
        headers = self._get_random_headers()
        if 'headers' in kwargs:
            headers.update(kwargs['headers'])
        kwargs['headers'] = headers
        
        self.stats['total_requests'] += 1
        start_time = time.time()
        
        for attempt in range(self.config.max_retries + 1):
            try:
                if attempt > 0:
                    self.status = ScraperStatus.RETRYING
                    self.stats['retry_count'] += 1
                    await asyncio.sleep(self.config.retry_delay * (2 ** (attempt - 1)))
                
                # 使用反爬虫工具发送请求
                response = await self.anti_crawler.safe_request(
                    self.session, method, url, self.config.platform, **kwargs
                )
                
                # 记录成功统计
                request_time = time.time() - start_time
                self.stats['successful_requests'] += 1
                self.stats['total_time'] += request_time
                self.stats['last_success_time'] = time.time()
                
                return response
                
            except Exception as e:
                self.stats['last_error'] = str(e)
                logger.warning(
                    f"{self.config.platform} 请求失败 (尝试 {attempt + 1}/{self.config.max_retries + 1}): {e}"
                )
                
                if attempt == self.config.max_retries:
                    self.stats['failed_requests'] += 1
                    raise e
        
        # 这里不应该到达，但为了类型检查
        raise Exception("Maximum retries exceeded")
    
    async def safe_get(self, url: str, **kwargs) -> httpx.Response:
        """安全GET请求"""
        return await self._safe_request('GET', url, **kwargs)
    
    async def safe_post(self, url: str, **kwargs) -> httpx.Response:
        """安全POST请求"""
        return await self._safe_request('POST', url, **kwargs)
    
    async def scrape(self) -> List[HotSearchItem]:
        """
        主要的抓取方法
        
        Returns:
            List[HotSearchItem]: 热搜条目列表
        """
        start_time = time.time()
        self.status = ScraperStatus.RUNNING
        
        try:
            # 调用子类实现的具体抓取逻辑
            raw_data = await self._fetch_data()
            
            # 数据处理和清理
            hot_searches = self._process_data(raw_data)
            
            # 数据验证
            validated_items = self._validate_items(hot_searches)
            
            self.status = ScraperStatus.SUCCESS
            logger.info(
                f"{self.config.platform} 抓取成功: {len(validated_items)} 条数据 "
                f"(耗时 {time.time() - start_time:.2f}s)"
            )
            
            return validated_items
            
        except Exception as e:
            self.status = ScraperStatus.FAILED
            self.stats['last_error'] = str(e)
            logger.error(f"{self.config.platform} 抓取失败: {e}")
            raise e
        finally:
            self.status = ScraperStatus.IDLE
    
    @abstractmethod
    async def _fetch_data(self) -> List[Dict[str, Any]]:
        """
        抓取原始数据 - 子类必须实现
        
        Returns:
            List[Dict]: 原始数据列表
        """
        pass
    
    def _process_data(self, raw_data: List[Dict[str, Any]]) -> List[HotSearchItem]:
        """
        处理原始数据，转换为HotSearchItem对象
        
        Args:
            raw_data: 原始数据列表
            
        Returns:
            List[HotSearchItem]: 处理后的热搜条目列表
        """
        processed_items = []
        
        for i, item_data in enumerate(raw_data, 1):
            try:
                # 调用子类实现的数据转换方法
                hot_item = self._convert_to_hot_search_item(item_data, i)
                if hot_item:
                    processed_items.append(hot_item)
            except Exception as e:
                logger.warning(f"{self.config.platform} 数据处理错误: {e}")
                continue
        
        return processed_items
    
    def _convert_to_hot_search_item(self, item_data: Dict[str, Any], rank: int) -> Optional[HotSearchItem]:
        """
        将原始数据项转换为HotSearchItem对象 - 子类可重写以自定义转换逻辑
        
        Args:
            item_data: 原始数据项
            rank: 排名
            
        Returns:
            Optional[HotSearchItem]: 转换后的热搜条目，失败返回None
        """
        try:
            return HotSearchItem(
                platform=self.config.platform,
                title=item_data.get('title', ''),
                rank=rank,
                heat_value=str(item_data.get('heat_value', '')),
                url=item_data.get('url', ''),
                category=item_data.get('category', ''),
                description=item_data.get('description', ''),
                keywords=item_data.get('keywords', '')
            )
        except Exception as e:
            logger.warning(f"{self.config.platform} 数据转换失败: {e}")
            return None
    
    def _validate_items(self, items: List[HotSearchItem]) -> List[HotSearchItem]:
        """
        验证数据项有效性
        
        Args:
            items: 待验证的热搜条目列表
            
        Returns:
            List[HotSearchItem]: 验证通过的条目列表
        """
        valid_items = []
        
        for item in items:
            if self._is_valid_item(item):
                valid_items.append(item)
            else:
                logger.debug(f"{self.config.platform} 无效数据项: {item.title}")
        
        return valid_items
    
    def _is_valid_item(self, item: HotSearchItem) -> bool:
        """
        检查数据项是否有效
        
        Args:
            item: 热搜条目
            
        Returns:
            bool: 是否有效
        """
        # 基础验证规则
        if not item.title or len(item.title.strip()) < 2:
            return False
        
        if item.rank <= 0:
            return False
        
        # 子类可重写此方法添加平台特定的验证规则
        return True
    
    def get_stats(self) -> Dict[str, Any]:
        """获取性能统计信息"""
        stats = self.stats.copy()
        stats['status'] = self.status.value
        stats['platform'] = self.config.platform
        stats['average_response_time'] = (
            self.stats['total_time'] / self.stats['successful_requests'] 
            if self.stats['successful_requests'] > 0 else 0
        )
        stats['success_rate'] = (
            self.stats['successful_requests'] / self.stats['total_requests'] 
            if self.stats['total_requests'] > 0 else 0
        )
        return stats
    
    async def close(self):
        """关闭资源"""
        if self.session:
            await self.session.aclose()
            self.session = None

# 预定义的平台配置
PLATFORM_CONFIGS = {
    'weibo': ScraperConfig(
        platform='weibo',
        timeout=30.0,
        max_retries=3,
        rate_limit_delay=0.5
    ),
    'xiaohongshu': ScraperConfig(
        platform='xiaohongshu',
        timeout=25.0,
        max_retries=3,
        rate_limit_delay=0.3
    ),
    'zhihu': ScraperConfig(
        platform='zhihu',
        timeout=20.0,
        max_retries=2,
        rate_limit_delay=0.2
    ),
    'douyin': ScraperConfig(
        platform='douyin',
        timeout=30.0,
        max_retries=3,
        rate_limit_delay=0.8
    ),
    'toutiao': ScraperConfig(
        platform='toutiao',
        timeout=25.0,
        max_retries=2,
        rate_limit_delay=0.3
    ),
    'baidu': ScraperConfig(
        platform='baidu',
        timeout=20.0,
        max_retries=3,
        rate_limit_delay=0.2
    ),
    'netease': ScraperConfig(
        platform='netease',
        timeout=25.0,
        max_retries=2,
        rate_limit_delay=0.4
    ),
    'sina': ScraperConfig(
        platform='sina',
        timeout=20.0,
        max_retries=3,
        rate_limit_delay=0.3
    ),
    'bilibili': ScraperConfig(
        platform='bilibili',
        timeout=30.0,
        max_retries=3,
        rate_limit_delay=0.5
    )
}

def get_scraper_config(platform: str) -> ScraperConfig:
    """获取平台特定的爬虫配置"""
    return PLATFORM_CONFIGS.get(platform, ScraperConfig(platform=platform))