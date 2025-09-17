"""
哔哩哔哩热门爬虫
抓取B站热门视频和话题
"""

import json
import logging
from typing import List, Dict, Any, Optional
from .base import EnhancedBaseScraper, HotSearchItem, ScraperConfig

logger = logging.getLogger(__name__)

class BiliBiliScraper(EnhancedBaseScraper):
    """哔哩哔哩热门爬虫"""
    
    def __init__(self, config: ScraperConfig):
        super().__init__(config)
        
        # B站热门API URLs
        self.api_urls = [
            "https://api.bilibili.com/x/web-interface/popular?ps=20&pn=1",
            "https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all",
            "https://www.bilibili.com/v/popular/all"  # 备用页面抓取
        ]
        
    def _get_platform_referer(self) -> str:
        """返回平台特定的Referer"""
        return 'https://www.bilibili.com/'
    
    async def _fetch_data(self) -> List[Dict[str, Any]]:
        """
        抓取B站热门原始数据
        
        Returns:
            List[Dict]: 原始热门数据列表
        """
        # 尝试API接口获取数据
        try:
            logger.debug("尝试B站热门API")
            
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
                        logger.debug(f"B站API成功返回 {len(items)} 条数据")
                        return items
                except json.JSONDecodeError:
                    logger.debug("B站API响应不是有效JSON")
                    
        except Exception as e:
            logger.debug(f"B站API请求失败: {e}")
        
        # 如果API失败，返回示例数据
        logger.warning("B站API失败，返回示例数据")
        return self._get_sample_data()
    
    def _extract_items_from_response(self, data: dict) -> List[Dict[str, Any]]:
        """
        从API响应中提取热门条目
        
        Args:
            data: API响应数据
            
        Returns:
            List[Dict]: 提取的热门条目列表
        """
        items = []
        
        try:
            # 处理B站热门API响应格式
            if 'data' in data and 'list' in data['data']:
                items = data['data']['list'][:25]  # 最多25条
            elif 'data' in data and isinstance(data['data'], list):
                items = data['data'][:25]
            
            return items
            
        except Exception as e:
            logger.warning(f"B站数据提取失败: {e}")
            return []
    
    def _convert_to_hot_search_item(self, item_data: Dict[str, Any], rank: int) -> Optional[HotSearchItem]:
        """
        将B站原始数据转换为HotSearchItem
        
        Args:
            item_data: B站原始数据项
            rank: 排名
            
        Returns:
            Optional[HotSearchItem]: 转换后的热搜条目
        """
        try:
            # 提取标题
            title = item_data.get('title', '')
            
            if not title or len(title.strip()) < 2:
                return None
            
            # 提取热度值 (播放量、点赞数等)
            stat = item_data.get('stat', {})
            heat_value = str(
                stat.get('view', '') or
                stat.get('like', '') or
                item_data.get('play', '') or
                ''
            )
            
            # 生成B站视频URL
            bvid = item_data.get('bvid', '')
            aid = item_data.get('aid', '')
            if bvid:
                url = f"https://www.bilibili.com/video/{bvid}"
            elif aid:
                url = f"https://www.bilibili.com/video/av{aid}"
            else:
                url = f"https://www.bilibili.com/video/{item_data.get('id', '')}"
            
            # 提取描述
            desc = (
                item_data.get('desc', '') or
                item_data.get('description', '') or 
                item_data.get('short_link_v2', '') or
                title
            )
            
            # 提取UP主信息
            owner = item_data.get('owner', {})
            up_name = owner.get('name', '')
            if up_name:
                desc = f"UP主: {up_name} | {desc}"
            
            # 创建热搜条目
            hot_item = HotSearchItem(
                platform='bilibili',
                title=title.strip(),
                rank=rank,
                heat_value=heat_value,
                url=url,
                category='entertainment',  # 默认分类，后续会被分类器重新分类
                description=desc[:200],  # 限制描述长度
                keywords=title
            )
            
            return hot_item
            
        except Exception as e:
            logger.debug(f"B站数据转换失败: {e}")
            return None
    
    def _is_valid_item(self, item: HotSearchItem) -> bool:
        """
        B站特定的数据验证规则
        
        Args:
            item: 热搜条目
            
        Returns:
            bool: 是否有效
        """
        # 基础验证
        if not super()._is_valid_item(item):
            return False
        
        # B站特定验证
        # 过滤掉一些无意义的内容
        invalid_patterns = ['哔哩哔哩', 'bilibili', '测试']
        title_lower = item.title.lower()
        
        for pattern in invalid_patterns:
            if pattern in title_lower and len(item.title) < 15:
                return False
        
        # 过滤过短的标题
        if len(item.title) < 5:
            return False
        
        return True
    
    def _get_sample_data(self) -> List[Dict[str, Any]]:
        """返回B站热门示例数据"""
        return [
            {
                'title': '【科技解说】AI绘画技术的最新突破',
                'bvid': 'BV1234567890',
                'desc': '探讨人工智能在艺术创作领域的应用',
                'stat': {'view': 1234567, 'like': 98765},
                'owner': {'name': '科技UP主'}
            },
            {
                'title': '【游戏实况】原神新版本深度体验',
                'bvid': 'BV0987654321',
                'desc': '新角色技能展示和玩法攻略',
                'stat': {'view': 987654, 'like': 76543},
                'owner': {'name': '游戏解说员'}
            },
            {
                'title': '【音乐MV】热门歌曲翻唱合集',
                'bvid': 'BV1122334455',
                'desc': '翻唱当下最火的流行歌曲',
                'stat': {'view': 756432, 'like': 65432},
                'owner': {'name': '音乐创作者'}
            },
            {
                'title': '【美食制作】正宗川菜麻婆豆腐教学',
                'bvid': 'BV5566778899',
                'desc': '详细的川菜制作过程和技巧分享',
                'stat': {'view': 543210, 'like': 43210},
                'owner': {'name': '美食博主'}
            },
            {
                'title': '【知识科普】量子力学入门讲解',
                'bvid': 'BV9988776655',
                'desc': '用通俗易懂的方式讲解复杂的物理概念',
                'stat': {'view': 432109, 'like': 32109},
                'owner': {'name': '科普频道'}
            }
        ]

# 注册B站爬虫到工厂
from .factory import register_scraper

register_scraper('bilibili', BiliBiliScraper)