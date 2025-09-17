"""
小红书热门爬虫
抓取小红书热门话题和笔记
由于小红书反爬机制较强，主要使用示例数据
"""

import json
import logging
from typing import List, Dict, Any, Optional
from .base import EnhancedBaseScraper, HotSearchItem, ScraperConfig

logger = logging.getLogger(__name__)

class XiaohongshuScraper(EnhancedBaseScraper):
    """小红书热门爬虫"""
    
    def __init__(self, config: ScraperConfig):
        super().__init__(config)
        
        # 小红书API URLs (通常需要登录和特殊处理)
        self.api_urls = [
            "https://www.xiaohongshu.com/api/sns/web/v1/homefeed",
            "https://www.xiaohongshu.com/api/sns/web/v1/hot_list",
            "https://www.xiaohongshu.com/explore"  # 备用页面
        ]
        
    def _get_platform_referer(self) -> str:
        """返回平台特定的Referer"""
        return 'https://www.xiaohongshu.com/'
    
    async def _fetch_data(self) -> List[Dict[str, Any]]:
        """
        抓取小红书热门原始数据
        
        由于小红书有严格的反爬机制，这里主要返回示例数据
        
        Returns:
            List[Dict]: 原始热门数据列表
        """
        # 小红书需要特殊的认证和请求头，实际项目中可能需要：
        # 1. 模拟登录获取cookie
        # 2. 使用selenium等工具
        # 3. 处理各种反爬机制
        
        try:
            logger.debug("尝试小红书API（使用示例数据）")
            
            # 特殊请求头（实际使用时需要更完整的模拟）
            headers = {
                'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 14_7_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.1.2 Mobile/15E148 Safari/604.1',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'Cache-Control': 'no-cache',
                'X-Requested-With': 'XMLHttpRequest'
            }
            
            # 由于反爬限制，这里直接返回示例数据
            # 实际生产环境可能需要更复杂的处理
            logger.info("小红书反爬机制较强，使用示例数据")
            return self._get_sample_data()
                    
        except Exception as e:
            logger.debug(f"小红书API请求失败: {e}")
        
        # 返回示例数据
        logger.warning("小红书API失败，返回示例数据")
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
            # 处理小红书API响应格式
            if 'data' in data:
                if 'items' in data['data']:
                    items = data['data']['items'][:20]  # 最多20条
                elif isinstance(data['data'], list):
                    items = data['data'][:20]
            
            return items
            
        except Exception as e:
            logger.warning(f"小红书数据提取失败: {e}")
            return []
    
    def _convert_to_hot_search_item(self, item_data: Dict[str, Any], rank: int) -> Optional[HotSearchItem]:
        """
        将小红书原始数据转换为HotSearchItem
        
        Args:
            item_data: 小红书原始数据项
            rank: 排名
            
        Returns:
            Optional[HotSearchItem]: 转换后的热搜条目
        """
        try:
            # 提取标题
            title = (
                item_data.get('title', '') or
                item_data.get('desc', '') or
                item_data.get('note_card', {}).get('title', '') or
                item_data.get('display_title', '')
            )
            
            if not title or len(title.strip()) < 2:
                return None
            
            # 提取热度值
            interact_info = item_data.get('interact_info', {})
            heat_value = str(
                interact_info.get('liked_count', '') or
                interact_info.get('collected_count', '') or
                item_data.get('view_count', '') or
                ''
            )
            
            # 生成URL
            note_id = item_data.get('id', '') or item_data.get('note_id', '')
            if note_id:
                url = f"https://www.xiaohongshu.com/explore/{note_id}"
            else:
                url = f"https://www.xiaohongshu.com/search_result/?keyword={title}"
            
            # 提取描述
            desc = (
                item_data.get('desc', '') or
                item_data.get('note_card', {}).get('desc', '') or 
                title
            )
            
            # 提取用户信息
            user = item_data.get('user', {})
            nickname = user.get('nickname', '')
            if nickname:
                desc = f"@{nickname}: {desc}"
            
            # 创建热搜条目
            hot_item = HotSearchItem(
                platform='xiaohongshu',
                title=title.strip(),
                rank=rank,
                heat_value=heat_value,
                url=url,
                category='fashion',  # 默认分类，后续会被分类器重新分类
                description=desc[:200],  # 限制描述长度
                keywords=title
            )
            
            return hot_item
            
        except Exception as e:
            logger.debug(f"小红书数据转换失败: {e}")
            return None
    
    def _is_valid_item(self, item: HotSearchItem) -> bool:
        """
        小红书特定的数据验证规则
        
        Args:
            item: 热搜条目
            
        Returns:
            bool: 是否有效
        """
        # 基础验证
        if not super()._is_valid_item(item):
            return False
        
        # 小红书特定验证
        # 过滤掉一些无意义的内容
        invalid_patterns = ['小红书', 'xiaohongshu', '测试']
        title_lower = item.title.lower()
        
        for pattern in invalid_patterns:
            if pattern in title_lower and len(item.title) < 10:
                return False
        
        return True
    
    def _get_sample_data(self) -> List[Dict[str, Any]]:
        """返回小红书热门示例数据"""
        return [
            {
                'title': '春季护肤必备单品推荐',
                'desc': '分享几款春季必用的护肤品，让肌肤水润透亮',
                'id': '640a1b2c3d4e5f6789012345',
                'interact_info': {'liked_count': '12345', 'collected_count': '6789'},
                'user': {'nickname': '美妆达人小雅'}
            },
            {
                'title': '简约风穿搭分享',
                'desc': '教你如何打造简约而不简单的日常穿搭',
                'id': '640b2c3d4e5f67890123456a',
                'interact_info': {'liked_count': '9876', 'collected_count': '5432'},
                'user': {'nickname': '时尚博主Lisa'}
            },
            {
                'title': '居家收纳神器分享',
                'desc': '这些收纳好物让你的家变得整洁有序',
                'id': '640c3d4e5f67890123456b7',
                'interact_info': {'liked_count': '8765', 'collected_count': '4321'},
                'user': {'nickname': '居家达人小米'}
            },
            {
                'title': '减脂餐制作教程',
                'desc': '低卡美味的减脂餐，让你边吃边瘦',
                'id': '640d4e5f67890123456c78e',
                'interact_info': {'liked_count': '7654', 'collected_count': '3210'},
                'user': {'nickname': '健身教练Anna'}
            },
            {
                'title': '手工DIY发夹教程',
                'desc': '用简单材料制作漂亮的发夹，省钱又好看',
                'id': '640e5f67890123456d789f0',
                'interact_info': {'liked_count': '6543', 'collected_count': '2109'},
                'user': {'nickname': '手工爱好者小红'}
            }
        ]

# 注册小红书爬虫到工厂
from .factory import register_scraper

register_scraper('xiaohongshu', XiaohongshuScraper)