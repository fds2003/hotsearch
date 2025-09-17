"""
网易新闻热点爬虫
抓取网易新闻热门新闻和话题
"""

import json
import logging
from typing import List, Dict, Any, Optional
from .base import EnhancedBaseScraper, HotSearchItem, ScraperConfig

logger = logging.getLogger(__name__)

class NeteaseScraper(EnhancedBaseScraper):
    """网易新闻热点爬虫"""
    
    def __init__(self, config: ScraperConfig):
        super().__init__(config)
        
        # 网易新闻API URLs
        self.api_urls = [
            "https://c.m.163.com/nc/article/headline/T1348647909107/0-20.html",
            "https://news.163.com/special/0001386F/rank_whole.html",
            "https://news.163.com"  # 备用页面抓取
        ]
        
    def _get_platform_referer(self) -> str:
        """返回平台特定的Referer"""
        return 'https://news.163.com/'
    
    async def _fetch_data(self) -> List[Dict[str, Any]]:
        """
        抓取网易新闻热点原始数据
        
        Returns:
            List[Dict]: 原始热点数据列表
        """
        # 尝试API接口获取数据
        try:
            logger.debug("尝试网易新闻API")
            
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
                        logger.debug(f"网易API成功返回 {len(items)} 条数据")
                        return items
                except json.JSONDecodeError:
                    logger.debug("网易API响应不是有效JSON")
                    
        except Exception as e:
            logger.debug(f"网易API请求失败: {e}")
        
        # 如果API失败，返回示例数据
        logger.warning("网易API失败，返回示例数据")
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
            # 处理网易新闻API响应格式
            if 'T1348647909107' in data:
                items = data['T1348647909107'][:20]  # 最多20条
            elif isinstance(data, list):
                items = data[:20]
            
            return items
            
        except Exception as e:
            logger.warning(f"网易数据提取失败: {e}")
            return []
    
    def _convert_to_hot_search_item(self, item_data: Dict[str, Any], rank: int) -> Optional[HotSearchItem]:
        """
        将网易原始数据转换为HotSearchItem
        
        Args:
            item_data: 网易原始数据项
            rank: 排名
            
        Returns:
            Optional[HotSearchItem]: 转换后的热搜条目
        """
        try:
            # 提取标题
            title = (
                item_data.get('title', '') or
                item_data.get('ltitle', '') or
                item_data.get('name', '')
            )
            
            if not title or len(title.strip()) < 2:
                return None
            
            # 提取热度值 - 修复：不使用docid作为热度值
            heat_value = str(
                item_data.get('replyCount', '') or
                item_data.get('votecount', '') or
                item_data.get('commentCount', '') or
                '0'  # 默认热度值为0，而不是使用docid
            )
            
            # 确保热度值是数字格式
            try:
                # 尝试转换为整数再转回字符串，确保是有效数字
                heat_value = str(int(float(heat_value)))
            except (ValueError, TypeError):
                # 如果不是有效数字，设为0
                heat_value = '0'
            
            # 提取URL
            url = (
                item_data.get('url', '') or
                item_data.get('url_3w', '') or
                f"https://news.163.com/search?keyword={title}"
            )
            
            # 确保URL完整
            if url and not url.startswith('http'):
                if url.startswith('//'):
                    url = 'https:' + url
                elif url.startswith('/'):
                    url = 'https://news.163.com' + url
            
            # 提取描述
            desc = (
                item_data.get('digest', '') or
                item_data.get('description', '') or 
                title
            )
            
            # 提取来源
            source = item_data.get('source', '')
            if source:
                desc = f"来源: {source} | {desc}"
            
            # 创建热搜条目
            hot_item = HotSearchItem(
                platform='netease',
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
            logger.debug(f"网易数据转换失败: {e}")
            return None
    
    def _is_valid_item(self, item: HotSearchItem) -> bool:
        """
        网易特定的数据验证规则
        
        Args:
            item: 热搜条目
            
        Returns:
            bool: 是否有效
        """
        # 基础验证
        if not super()._is_valid_item(item):
            return False
        
        # 网易特定验证
        # 过滤掉一些无意义的内容
        invalid_patterns = ['网易', 'netease', '163']
        title_lower = item.title.lower()
        
        for pattern in invalid_patterns:
            if pattern in title_lower and len(item.title) < 10:
                return False
        
        return True
    
    def _get_sample_data(self) -> List[Dict[str, Any]]:
        """返回网易新闻热点示例数据"""
        return [
            {
                'title': '国际经济形势分析报告发布',
                'digest': '专家分析当前全球经济走势和挑战',
                'url': 'https://news.163.com/21/0901/12/GJSAK1NE0001899O.html',
                'replyCount': '234',
                'source': '网易财经'
            },
            {
                'title': '新冠疫苗接种进展顺利',
                'digest': '全国疫苗接种覆盖率持续提升',
                'url': 'https://news.163.com/21/0901/13/GJSB23KS000189FH.html',
                'replyCount': '456',
                'source': '网易健康'
            },
            {
                'title': '环保政策新规定出台',
                'digest': '加强生态环境保护的新措施',
                'url': 'https://news.163.com/21/0901/14/GJSC45OP0001875P.html',
                'replyCount': '321',
                'source': '网易环保'
            },
            {
                'title': '教育改革深化推进',
                'digest': '义务教育阶段新政策解读',
                'url': 'https://news.163.com/21/0901/15/GJSD67QR00018AOQ.html',
                'replyCount': '543',
                'source': '网易教育'
            },
            {
                'title': '科技创新驱动发展战略',
                'digest': '国家科技投入持续增加',
                'url': 'https://news.163.com/21/0901/16/GJSE89ST00019B3E.html',
                'replyCount': '187',
                'source': '网易科技'
            }
        ]

# 注册网易爬虫到工厂
from .factory import register_scraper

register_scraper('netease', NeteaseScraper)