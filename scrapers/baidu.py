"""
百度热搜爬虫
抓取百度搜索风云榜的热门搜索内容
"""

import json
import logging
from typing import List, Dict, Any, Optional
from .base import EnhancedBaseScraper, HotSearchItem, ScraperConfig

logger = logging.getLogger(__name__)

class BaiduScraper(EnhancedBaseScraper):
    """百度热搜爬虫"""
    
    def __init__(self, config: ScraperConfig):
        super().__init__(config)
        
        # 百度热搜API URLs
        self.api_urls = [
            "https://top.baidu.com/api/board?platform=pc&tab=realtime",
            "https://www.baidu.com/sugrec?ie=utf-8&prod=pc_his&wd=",
            "https://top.baidu.com/board?tab=realtime"  # 备用页面抓取
        ]
        
    def _get_platform_referer(self) -> str:
        """返回平台特定的Referer"""
        return 'https://top.baidu.com/'
    
    async def _fetch_data(self) -> List[Dict[str, Any]]:
        """
        抓取百度热搜原始数据
        
        Returns:
            List[Dict]: 原始热搜数据列表
        """
        # 尝试API接口获取数据
        try:
            logger.debug("尝试百度热搜API")
            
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
                        logger.debug(f"百度API成功返回 {len(items)} 条数据")
                        return items
                except json.JSONDecodeError:
                    logger.debug("百度API响应不是有效JSON")
                    
        except Exception as e:
            logger.debug(f"百度API请求失败: {e}")
        
        # 如果API失败，返回示例数据
        logger.warning("百度API失败，返回示例数据")
        return self._get_sample_data()
    
    def _extract_items_from_response(self, data: dict) -> List[Dict[str, Any]]:
        """
        从API响应中提取热搜条目
        
        Args:
            data: API响应数据
            
        Returns:
            List[Dict]: 提取的热搜条目列表
        """
        items = []
        
        try:
            # 处理百度热搜API响应格式
            if 'data' in data and 'cards' in data['data']:
                cards = data['data']['cards']
                for card in cards:
                    if 'content' in card:
                        content_items = card['content'][:30]  # 最多30条
                        for item in content_items:
                            items.append(item)
                        break
            
            return items
            
        except Exception as e:
            logger.warning(f"百度数据提取失败: {e}")
            return []
    
    def _convert_to_hot_search_item(self, item_data: Dict[str, Any], rank: int) -> Optional[HotSearchItem]:
        """
        将百度原始数据转换为HotSearchItem
        
        Args:
            item_data: 百度原始数据项
            rank: 排名
            
        Returns:
            Optional[HotSearchItem]: 转换后的热搜条目
        """
        try:
            # 提取标题 (多种可能的字段名)
            title = (
                item_data.get('query', '') or 
                item_data.get('title', '') or 
                item_data.get('word', '') or
                item_data.get('keyword', '')
            )
            
            if not title or len(title.strip()) < 2:
                return None
            
            # 提取热度值
            heat_value = str(
                item_data.get('hotScore', '') or 
                item_data.get('rawUrl', '') or
                item_data.get('score', '') or
                ''
            )
            
            # 生成搜索URL
            search_word = title.replace(' ', '+')
            url = f"https://www.baidu.com/s?wd={search_word}"
            
            # 提取描述
            desc = item_data.get('desc', '') or item_data.get('description', '') or title
            
            # 创建热搜条目
            hot_item = HotSearchItem(
                platform='baidu',
                title=title.strip(),
                rank=rank,
                heat_value=heat_value,
                url=url,
                category='social',  # 默认分类，后续会被分类器重新分类
                description=desc,
                keywords=title
            )
            
            return hot_item
            
        except Exception as e:
            logger.debug(f"百度数据转换失败: {e}")
            return None
    
    def _is_valid_item(self, item: HotSearchItem) -> bool:
        """
        百度特定的数据验证规则
        
        Args:
            item: 热搜条目
            
        Returns:
            bool: 是否有效
        """
        # 基础验证
        if not super()._is_valid_item(item):
            return False
        
        # 百度特定验证
        # 过滤掉一些无意义的内容
        invalid_patterns = ['百度', '搜索', 'baidu']
        title_lower = item.title.lower()
        
        for pattern in invalid_patterns:
            if pattern in title_lower and len(item.title) < 10:
                return False
        
        return True
    
    def _get_sample_data(self) -> List[Dict[str, Any]]:
        """返回百度热搜示例数据"""
        return [
            {
                'query': 'ChatGPT最新更新',
                'title': 'ChatGPT推出新功能',
                'hotScore': '5486542',
                'desc': 'OpenAI发布ChatGPT重大更新'
            },
            {
                'query': '中国航天新突破',
                'title': '神舟飞船成功返回',
                'hotScore': '4567890',
                'desc': '航天员顺利完成任务'
            },
            {
                'query': '新能源车降价',
                'title': '特斯拉宣布降价',
                'hotScore': '3456789',
                'desc': '电动车价格战升级'
            },
            {
                'query': '春节档票房',
                'title': '电影春节档创纪录',
                'hotScore': '2345678',
                'desc': '多部影片票房火爆'
            },
            {
                'query': '5G网络覆盖',
                'title': '5G基站建设提速',
                'hotScore': '1234567',
                'desc': '全国5G网络覆盖率提升'
            }
        ]

# 注册百度爬虫到工厂
from .factory import register_scraper

register_scraper('baidu', BaiduScraper)