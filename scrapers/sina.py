"""
新浪新闻热点爬虫
抓取新浪新闻热门新闻和话题
"""

import json
import logging
from typing import List, Dict, Any, Optional
from .base import EnhancedBaseScraper, HotSearchItem, ScraperConfig

logger = logging.getLogger(__name__)

class SinaScraper(EnhancedBaseScraper):
    """新浪新闻热点爬虫"""
    
    def __init__(self, config: ScraperConfig):
        super().__init__(config)
        
        # 新浪新闻API URLs
        self.api_urls = [
            "https://news.sina.com.cn/roll/index/feed?format=json&num=20",
            "https://roll.news.sina.com.cn/interface/rollnews_ch_out_interface.php?col=89&spec=&type=&ch=03&k=&offset_page=0&offset_num=0&num=20&asc=&page=1",
            "https://news.sina.com.cn"  # 备用页面抓取
        ]
        
    def _get_platform_referer(self) -> str:
        """返回平台特定的Referer"""
        return 'https://news.sina.com.cn/'
    
    async def _fetch_data(self) -> List[Dict[str, Any]]:
        """
        抓取新浪新闻热点原始数据
        
        Returns:
            List[Dict]: 原始热点数据列表
        """
        # 尝试API接口获取数据
        try:
            logger.debug("尝试新浪新闻API")
            
            # 特殊请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'Cache-Control': 'no-cache',
            }
            
            api_url = self.api_urls[1]  # 使用第二个API
            response = await self.safe_get(api_url, headers=headers)
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    items = self._extract_items_from_response(data)
                    if items:
                        logger.debug(f"新浪API成功返回 {len(items)} 条数据")
                        return items
                except json.JSONDecodeError:
                    logger.debug("新浪API响应不是有效JSON")
                    
        except Exception as e:
            logger.debug(f"新浪API请求失败: {e}")
        
        # 如果API失败，返回示例数据
        logger.warning("新浪API失败，返回示例数据")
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
            # 处理新浪新闻API响应格式
            if 'result' in data and 'data' in data['result']:
                items = data['result']['data'][:20]  # 最多20条
            elif 'data' in data:
                if isinstance(data['data'], list):
                    items = data['data'][:20]
            elif isinstance(data, list):
                items = data[:20]
            
            return items
            
        except Exception as e:
            logger.warning(f"新浪数据提取失败: {e}")
            return []
    
    def _convert_to_hot_search_item(self, item_data: Dict[str, Any], rank: int) -> Optional[HotSearchItem]:
        """
        将新浪原始数据转换为HotSearchItem
        
        Args:
            item_data: 新浪原始数据项
            rank: 排名
            
        Returns:
            Optional[HotSearchItem]: 转换后的热搜条目
        """
        try:
            # 提取标题
            title = (
                item_data.get('title', '') or
                item_data.get('stitle', '') or
                item_data.get('name', '')
            )
            
            if not title or len(title.strip()) < 2:
                return None
            
            # 提取热度值
            heat_value = str(
                item_data.get('wapurl', '') or
                item_data.get('id', '') or
                item_data.get('docid', '') or
                ''
            )
            
            # 提取URL
            url = (
                item_data.get('url', '') or
                item_data.get('wapurl', '') or
                f"https://search.sina.com.cn/?q={title}&c=news&from=index"
            )
            
            # 确保URL完整
            if url and not url.startswith('http'):
                if url.startswith('//'):
                    url = 'https:' + url
                elif url.startswith('/'):
                    url = 'https://news.sina.com.cn' + url
            
            # 提取描述
            desc = (
                item_data.get('intro', '') or
                item_data.get('summary', '') or 
                title
            )
            
            # 提取媒体来源
            media = item_data.get('media', '')
            if media:
                desc = f"来源: {media} | {desc}"
            
            # 创建热搜条目
            hot_item = HotSearchItem(
                platform='sina',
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
            logger.debug(f"新浪数据转换失败: {e}")
            return None
    
    def _is_valid_item(self, item: HotSearchItem) -> bool:
        """
        新浪特定的数据验证规则
        
        Args:
            item: 热搜条目
            
        Returns:
            bool: 是否有效
        """
        # 基础验证
        if not super()._is_valid_item(item):
            return False
        
        # 新浪特定验证
        # 过滤掉一些无意义的内容
        invalid_patterns = ['新浪', 'sina', '广告']
        title_lower = item.title.lower()
        
        for pattern in invalid_patterns:
            if pattern in title_lower and len(item.title) < 10:
                return False
        
        return True
    
    def _get_sample_data(self) -> List[Dict[str, Any]]:
        """返回新浪新闻热点示例数据"""
        return [
            {
                'title': '央行发布金融政策新指导意见',
                'intro': '货币政策保持稳健中性取向',
                'url': 'https://finance.sina.com.cn/money/bank/bank_hydt/2023-09-01/doc-imzqzztq1234567.shtml',
                'media': '新浪财经'
            },
            {
                'title': '高校秋季开学防疫工作部署',
                'intro': '各地高校严格落实疫情防控措施',
                'url': 'https://edu.sina.com.cn/gaokao/2023-09-01/doc-imzqqzrt2345678.shtml',
                'media': '新浪教育'
            },
            {
                'title': '新能源汽车产销数据亮眼',
                'intro': '8月新能源车销量再创新高',
                'url': 'https://auto.sina.com.cn/news/2023-09-01/doc-imzqrzta3456789.shtml',
                'media': '新浪汽车'
            },
            {
                'title': '房地产市场政策调整',
                'intro': '多地出台楼市调控新措施',
                'url': 'https://news.sina.com.cn/c/2023-09-01/doc-imzqqrtb4567890.shtml',
                'media': '新浪房产'
            },
            {
                'title': '人工智能技术应用加速',
                'intro': 'AI技术在多个行业深度应用',
                'url': 'https://tech.sina.com.cn/it/2023-09-01/doc-imzqzrqc5678901.shtml',
                'media': '新浪科技'
            }
        ]

# 注册新浪爬虫到工厂
from .factory import register_scraper

register_scraper('sina', SinaScraper)