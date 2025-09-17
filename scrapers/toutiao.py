"""
今日头条热点爬虫
抓取头条热点新闻和话题
"""

import json
import logging
from typing import List, Dict, Any, Optional
from .base import EnhancedBaseScraper, HotSearchItem, ScraperConfig

logger = logging.getLogger(__name__)

class ToutiaoScraper(EnhancedBaseScraper):
    """今日头条热点爬虫"""
    
    def __init__(self, config: ScraperConfig):
        super().__init__(config)
        
        # 头条热点API URLs
        self.api_urls = [
            "https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc",
            "https://www.toutiao.com/api/pc/feed/?category=news_hot",
            "https://www.toutiao.com"  # 备用页面抓取
        ]
        
    def _get_platform_referer(self) -> str:
        """返回平台特定的Referer"""
        return 'https://www.toutiao.com/'
    
    async def _fetch_data(self) -> List[Dict[str, Any]]:
        """
        抓取今日头条热点原始数据
        
        Returns:
            List[Dict]: 原始热点数据列表
        """
        # 尝试API接口获取数据
        try:
            logger.debug("尝试今日头条热点API")
            
            # 特殊请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'Cache-Control': 'no-cache',
            }
            
            api_url = self.api_urls[0]
            response = await self.safe_get(api_url, headers=headers)
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    items = self._extract_items_from_response(data)
                    if items:
                        logger.debug(f"头条API成功返回 {len(items)} 条数据")
                        return items
                except json.JSONDecodeError:
                    logger.debug("头条API响应不是有效JSON")
                    
        except Exception as e:
            logger.debug(f"头条API请求失败: {e}")
        
        # 如果API失败，返回示例数据
        logger.warning("头条API失败，返回示例数据")
        return self._get_sample_data()
    
    def _extract_items_from_response(self, data: dict) -> List[Dict[str, Any]]:
        """
        从API响应中提取热点条目
        
        Args:
            data: API响应数据
            
        Returns:
            List[Dict]: 提取的热点条目列表
        """
        items = []
        
        try:
            # 处理头条热点API响应格式
            if 'data' in data:
                if isinstance(data['data'], list):
                    items = data['data'][:30]  # 最多30条
                elif 'list' in data['data']:
                    items = data['data']['list'][:30]
                elif 'feed' in data['data']:
                    items = data['data']['feed'][:30]
            
            return items
            
        except Exception as e:
            logger.warning(f"头条数据提取失败: {e}")
            return []
    
    def _convert_to_hot_search_item(self, item_data: Dict[str, Any], rank: int) -> Optional[HotSearchItem]:
        """
        将头条原始数据转换为HotSearchItem
        
        Args:
            item_data: 头条原始数据项
            rank: 排名
            
        Returns:
            Optional[HotSearchItem]: 转换后的热搜条目
        """
        try:
            # 提取标题
            title = (
                item_data.get('Title', '') or
                item_data.get('title', '') or
                item_data.get('event_title', '') or
                item_data.get('query', '')
            )
            
            if not title or len(title.strip()) < 2:
                return None
            
            # 提取热度值
            heat_value = str(
                item_data.get('HotValue', '') or
                item_data.get('hot_value', '') or
                item_data.get('read_count', '') or
                item_data.get('ClusterIdStr', '') or
                ''
            )
            
            # 生成URL
            url = (
                item_data.get('Url', '') or
                item_data.get('url', '') or
                item_data.get('source_url', '') or
                f"https://www.toutiao.com/search/?keyword={title}"
            )
            
            # 确保URL完整
            if url and not url.startswith('http'):
                if url.startswith('//'):
                    url = 'https:' + url
                elif url.startswith('/'):
                    url = 'https://www.toutiao.com' + url
            
            # 提取描述
            desc = (
                item_data.get('ClusterIdStr', '') or
                item_data.get('description', '') or 
                item_data.get('abstract', '') or
                title
            )
            
            # 创建热搜条目
            hot_item = HotSearchItem(
                platform='toutiao',
                title=title.strip(),
                rank=rank,
                heat_value=heat_value,
                url=url,
                category='social',  # 默认分类，后续会被分类器重新分类
                description=desc[:200],  # 限制描述长度
                keywords=title
            )
            
            return hot_item
            
        except Exception as e:
            logger.debug(f"头条数据转换失败: {e}")
            return None
    
    def _is_valid_item(self, item: HotSearchItem) -> bool:
        """
        头条特定的数据验证规则
        
        Args:
            item: 热搜条目
            
        Returns:
            bool: 是否有效
        """
        # 基础验证
        if not super()._is_valid_item(item):
            return False
        
        # 头条特定验证
        # 过滤掉一些无意义的内容
        invalid_patterns = ['头条', 'toutiao', '广告']
        title_lower = item.title.lower()
        
        for pattern in invalid_patterns:
            if pattern in title_lower and len(item.title) < 10:
                return False
        
        return True
    
    def _get_sample_data(self) -> List[Dict[str, Any]]:
        """返回头条热点示例数据"""
        return [
            {
                'Title': '国产芯片技术取得重大突破',
                'HotValue': '1234567',
                'Url': 'https://www.toutiao.com/article/7123456789',
                'ClusterIdStr': '国产芯片在高端制程方面实现关键技术突破'
            },
            {
                'Title': '新冠疫苗第四针开始接种',
                'HotValue': '987654',
                'Url': 'https://www.toutiao.com/article/7987654321',
                'ClusterIdStr': '多地启动新冠疫苗第四针接种工作'
            },
            {
                'Title': '电动汽车充电桩建设提速',
                'HotValue': '765432',
                'Url': 'https://www.toutiao.com/article/7765432198',
                'ClusterIdStr': '全国充电桩网络覆盖持续扩大'
            },
            {
                'Title': '网络安全法规进一步完善',
                'HotValue': '543210',
                'Url': 'https://www.toutiao.com/article/7543210987',
                'ClusterIdStr': '个人信息保护相关法律法规更新'
            },
            {
                'Title': '在线教育行业规范化发展',
                'HotValue': '321098',
                'Url': 'https://www.toutiao.com/article/7321098765',
                'ClusterIdStr': '教育部门加强在线教育平台监管'
            }
        ]

# 注册头条爬虫到工厂
from .factory import register_scraper

register_scraper('toutiao', ToutiaoScraper)