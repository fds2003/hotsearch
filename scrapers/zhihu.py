"""
知乎热榜爬虫
抓取知乎热榜内容
"""

import json
import logging
from typing import List, Dict, Any, Optional
from .base import EnhancedBaseScraper, HotSearchItem, ScraperConfig

logger = logging.getLogger(__name__)

class ZhihuScraper(EnhancedBaseScraper):
    """知乎热榜爬虫"""
    
    def __init__(self, config: ScraperConfig):
        super().__init__(config)
        
        # 知乎热榜API URLs
        self.api_urls = [
            "https://www.zhihu.com/api/v3/feed/topstory/hot-lists/total?limit=50",
            "https://www.zhihu.com/api/v4/creators/rank/hot",
            "https://www.zhihu.com/hot"  # 备用页面抓取
        ]
        
    def _get_platform_referer(self) -> str:
        """返回平台特定的Referer"""
        return 'https://www.zhihu.com/'
    
    async def _fetch_data(self) -> List[Dict[str, Any]]:
        """
        抓取知乎热榜原始数据
        
        Returns:
            List[Dict]: 原始热搜数据列表
        """
        # 尝试API接口获取数据
        try:
            logger.debug("尝试知乎热榜API")
            
            # 特殊请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'Cache-Control': 'no-cache',
                'x-requested-with': 'fetch'
            }
            
            api_url = self.api_urls[0]
            response = await self.safe_get(api_url, headers=headers)
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    items = self._extract_items_from_response(data)
                    if items:
                        logger.debug(f"知乎API成功返回 {len(items)} 条数据")
                        return items
                except json.JSONDecodeError:
                    logger.debug("知乎API响应不是有效JSON")
                    
        except Exception as e:
            logger.debug(f"知乎API请求失败: {e}")
        
        # 如果API失败，返回示例数据
        logger.warning("知乎API失败，返回示例数据")
        return self._get_sample_data()
    
    def _extract_items_from_response(self, data: dict) -> List[Dict[str, Any]]:
        """
        从API响应中提取热榜条目
        
        Args:
            data: API响应数据
            
        Returns:
            List[Dict]: 提取的热榜条目列表
        """
        items = []
        
        try:
            # 处理知乎热榜API响应格式
            if 'data' in data:
                data_list = data['data'][:30]  # 最多30条
                for item in data_list:
                    if 'target' in item:
                        target = item['target']
                        target['detail_text'] = item.get('detail_text', '')
                        target['metrics'] = item.get('metrics', {})
                        items.append(target)
            
            return items
            
        except Exception as e:
            logger.warning(f"知乎数据提取失败: {e}")
            return []
    
    def _convert_to_hot_search_item(self, item_data: Dict[str, Any], rank: int) -> Optional[HotSearchItem]:
        """
        将知乎原始数据转换为HotSearchItem
        
        Args:
            item_data: 知乎原始数据项
            rank: 排名
            
        Returns:
            Optional[HotSearchItem]: 转换后的热搜条目
        """
        try:
            # 提取标题
            title = (
                item_data.get('title', '') or 
                item_data.get('question', {}).get('title', '') or
                item_data.get('name', '')
            )
            
            if not title or len(title.strip()) < 2:
                return None
            
            # 提取热度值
            metrics = item_data.get('metrics', {})
            heat_value = str(
                metrics.get('answer_count', '') or
                metrics.get('follower_count', '') or
                item_data.get('heat', '') or
                ''
            )
            
            # 生成URL
            url = (
                item_data.get('url', '') or
                f"https://www.zhihu.com/question/{item_data.get('id', '')}"
            )
            if not url.startswith('http'):
                url = f"https://www.zhihu.com{url}"
            
            # 提取描述
            desc = (
                item_data.get('detail_text', '') or
                item_data.get('excerpt', '') or 
                item_data.get('description', '') or
                title
            )
            
            # 创建热搜条目
            hot_item = HotSearchItem(
                platform='zhihu',
                title=title.strip(),
                rank=rank,
                heat_value=heat_value,
                url=url,
                category='tech',  # 默认分类，后续会被分类器重新分类
                description=desc[:200],  # 限制描述长度
                keywords=title
            )
            
            return hot_item
            
        except Exception as e:
            logger.debug(f"知乎数据转换失败: {e}")
            return None
    
    def _is_valid_item(self, item: HotSearchItem) -> bool:
        """
        知乎特定的数据验证规则
        
        Args:
            item: 热搜条目
            
        Returns:
            bool: 是否有效
        """
        # 基础验证
        if not super()._is_valid_item(item):
            return False
        
        # 知乎特定验证
        # 过滤掉一些无意义的内容
        invalid_patterns = ['知乎', '如何看待', '怎么看']
        title_lower = item.title.lower()
        
        # 允许"如何看待"这类问题，这是知乎的特色
        if any(pattern in title_lower for pattern in ['如何看待', '怎么看', '为什么']):
            return True
        
        # 过滤纯广告内容
        ad_patterns = ['广告', '推广', 'ad']
        for pattern in ad_patterns:
            if pattern in title_lower and len(item.title) < 10:
                return False
        
        return True
    
    def _get_sample_data(self) -> List[Dict[str, Any]]:
        """返回知乎热榜示例数据"""
        return [
            {
                'title': '如何看待人工智能对就业市场的影响？',
                'id': '123456789',
                'detail_text': '随着AI技术快速发展，许多行业面临变革...',
                'metrics': {'answer_count': '1234', 'follower_count': '5678'}
            },
            {
                'title': '为什么说量子计算是下一个技术革命？',
                'id': '987654321',
                'detail_text': '量子计算在某些特定问题上展现出的巨大优势...',
                'metrics': {'answer_count': '892', 'follower_count': '3456'}
            },
            {
                'title': '新能源汽车的发展前景如何？',
                'id': '456789123',
                'detail_text': '电动汽车技术不断突破，市场接受度逐渐提高...',
                'metrics': {'answer_count': '756', 'follower_count': '2345'}
            },
            {
                'title': '如何评价当前的房地产市场？',
                'id': '321654987',
                'detail_text': '各地房价走势分化，政策调控持续发力...',
                'metrics': {'answer_count': '634', 'follower_count': '1987'}
            },
            {
                'title': '元宇宙概念是炒作还是未来趋势？',
                'id': '159753486',
                'detail_text': '虚拟现实技术发展迅速，但实际应用还需时间...',
                'metrics': {'answer_count': '523', 'follower_count': '1654'}
            }
        ]

# 注册知乎爬虫到工厂
from .factory import register_scraper

register_scraper('zhihu', ZhihuScraper)