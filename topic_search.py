"""
手动话题搜索模块
支持根据用户输入的话题关键词，在各个门户网站搜索相关内容
"""
import asyncio
import logging
from typing import List, Dict, Optional
import httpx
from bs4 import BeautifulSoup
import json
import re
from urllib.parse import quote, urljoin
from anti_crawler import anti_crawler_tools
from datetime import datetime
import random

logger = logging.getLogger(__name__)

class TopicSearcher:
    def __init__(self):
        """初始化话题搜索器"""
        self.session = httpx.AsyncClient()
        self.anti_crawler = anti_crawler_tools
        
        # 各平台搜索配置
        self.search_configs = {
            'weibo': {
                'search_url': 'https://s.weibo.com/weibo/{keyword}',
                'api_url': 'https://weibo.com/ajax/search/info?q={keyword}',
                'selector': '.card-wrap .card .card-feed .content .txt',
                'title_selector': '.card-wrap .card .card-feed .content .txt',
                'description': '微博搜索结果'
            },
            'zhihu': {
                'search_url': 'https://www.zhihu.com/search?type=content&q={keyword}',
                'api_url': 'https://www.zhihu.com/api/v4/search_v3?t=general&q={keyword}',
                'selector': '.Card .RichContent .RichContent-inner',
                'title_selector': '.ContentItem-title a',
                'description': '知乎搜索结果'
            },
            'xiaohongshu': {
                'search_url': 'https://www.xiaohongshu.com/search_result?keyword={keyword}',
                'api_url': 'https://www.xiaohongshu.com/api/sns/web/v1/search/notes?keyword={keyword}',
                'selector': '.note-item',
                'title_selector': '.title',
                'description': '小红书搜索结果'
            },
            'toutiao': {
                'search_url': 'https://so.toutiao.com/search?keyword={keyword}',
                'selector': '.result-list .result-item',
                'title_selector': '.result-title a',
                'description': '今日头条搜索结果'
            },
            'baidu': {
                'search_url': 'https://www.baidu.com/s?wd={keyword}',
                'selector': '.result',
                'title_selector': '.result h3 a',
                'description': '百度搜索结果'
            },
            'bilibili': {
                'search_url': 'https://search.bilibili.com/all?keyword={keyword}',
                'api_url': 'https://api.bilibili.com/x/web-interface/search/all/v2?keyword={keyword}',
                'selector': '.video-list .video-item',
                'title_selector': '.video-item-title a',
                'description': 'B站搜索结果'
            }
        }
    
    async def search_topic_on_platform(self, platform: str, keyword: str, limit: int = 10) -> List[Dict]:
        """在指定平台搜索话题"""
        try:
            config = self.search_configs.get(platform)
            if not config:
                logger.error(f"不支持的平台: {platform}")
                return []
            
            # 构建搜索URL
            encoded_keyword = quote(keyword)
            search_url = config['search_url'].format(keyword=encoded_keyword)
            
            logger.info(f"在{platform}搜索话题: {keyword}")
            
            # 优先尝试API
            if 'api_url' in config:
                results = await self._search_via_api(platform, config, keyword, limit)
                if results:
                    return results
            
            # API失败则使用网页搜索
            results = await self._search_via_web(platform, config, search_url, keyword, limit)
            return results
            
        except Exception as e:
            logger.error(f"在{platform}搜索{keyword}失败: {e}")
            return []
    
    async def _search_via_api(self, platform: str, config: Dict, keyword: str, limit: int) -> List[Dict]:
        """通过API搜索"""
        try:
            api_url = config['api_url'].format(keyword=quote(keyword))
            
            response = await self.anti_crawler.safe_request(
                self.session, 
                'GET', 
                api_url,
                platform=platform
            )
            
            if response.status_code != 200:
                logger.warning(f"{platform} API搜索失败: {response.status_code}")
                return []
            
            data = response.json()
            return self._parse_api_response(platform, data, keyword, limit)
            
        except Exception as e:
            logger.warning(f"{platform} API搜索异常: {e}")
            return []
    
    async def _search_via_web(self, platform: str, config: Dict, url: str, keyword: str, limit: int) -> List[Dict]:
        """通过网页搜索"""
        try:
            response = await self.anti_crawler.safe_request(
                self.session,
                'GET',
                url,
                platform=platform
            )
            
            if response.status_code != 200:
                logger.warning(f"{platform}网页搜索失败: {response.status_code}")
                return []
            
            soup = BeautifulSoup(response.text, 'html.parser')
            return self._parse_web_response(platform, soup, config, keyword, limit)
            
        except Exception as e:
            logger.warning(f"{platform}网页搜索异常: {e}")
            return []
    
    def _parse_api_response(self, platform: str, data: Dict, keyword: str, limit: int) -> List[Dict]:
        """解析API响应"""
        results = []
        
        try:
            if platform == 'weibo':
                items = data.get('data', {}).get('cards', [])
                for item in items[:limit]:
                    if 'mblog' in item:
                        mblog = item['mblog']
                        results.append({
                            'platform': platform,
                            'title': self._clean_text(mblog.get('text', '')),
                            'description': self._clean_text(mblog.get('text', '')),
                            'url': f"https://weibo.com/{mblog.get('id', '')}",
                            'heat_value': mblog.get('attitudes_count', 0),
                            'rank': len(results) + 1,
                            'category': '搜索',
                            'keywords': keyword,
                            'created_at': datetime.utcnow()
                        })
            
            elif platform == 'zhihu':
                items = data.get('data', [])
                for item in items[:limit]:
                    results.append({
                        'platform': platform,
                        'title': item.get('highlight', {}).get('title', ''),
                        'description': item.get('excerpt', ''),
                        'url': item.get('url', ''),
                        'heat_value': item.get('voteup_count', 0),
                        'rank': len(results) + 1,
                        'category': '搜索',
                        'keywords': keyword,
                        'created_at': datetime.utcnow()
                    })
            
            elif platform == 'bilibili':
                items = data.get('data', {}).get('result', {}).get('video', [])
                for item in items[:limit]:
                    results.append({
                        'platform': platform,
                        'title': item.get('title', ''),
                        'description': item.get('description', ''),
                        'url': item.get('arcurl', ''),
                        'heat_value': item.get('play', 0),
                        'rank': len(results) + 1,
                        'category': '搜索',
                        'keywords': keyword,
                        'created_at': datetime.utcnow()
                    })
                    
        except Exception as e:
            logger.error(f"解析{platform} API响应失败: {e}")
        
        return results
    
    def _parse_web_response(self, platform: str, soup: BeautifulSoup, config: Dict, keyword: str, limit: int) -> List[Dict]:
        """解析网页响应"""
        results = []
        
        try:
            # 根据选择器提取内容
            items = soup.select(config['selector'])
            
            for i, item in enumerate(items[:limit]):
                title_elem = item.select_one(config['title_selector'])
                title = title_elem.get_text(strip=True) if title_elem else ''
                
                # 提取URL
                url = ''
                if title_elem and title_elem.get('href'):
                    url = title_elem.get('href')
                    if url.startswith('/'):
                        base_url = self._get_base_url(platform)
                        url = urljoin(base_url, url)
                
                # 提取描述
                description = item.get_text(strip=True)[:200]
                
                if title and len(title) > 5:  # 过滤太短的标题
                    results.append({
                        'platform': platform,
                        'title': self._clean_text(title),
                        'description': self._clean_text(description),
                        'url': url,
                        'heat_value': random.randint(1000, 100000),  # 随机热度
                        'rank': i + 1,
                        'category': '搜索',
                        'keywords': keyword,
                        'created_at': datetime.utcnow()
                    })
                    
        except Exception as e:
            logger.error(f"解析{platform}网页响应失败: {e}")
        
        return results
    
    def _get_base_url(self, platform: str) -> str:
        """获取平台基础URL"""
        base_urls = {
            'weibo': 'https://weibo.com',
            'zhihu': 'https://www.zhihu.com',
            'xiaohongshu': 'https://www.xiaohongshu.com',
            'toutiao': 'https://www.toutiao.com',
            'baidu': 'https://www.baidu.com',
            'bilibili': 'https://www.bilibili.com'
        }
        return base_urls.get(platform, 'https://www.baidu.com')
    
    def _clean_text(self, text: str) -> str:
        """清理文本内容"""
        if not text:
            return ''
        
        # 移除HTML标签
        text = re.sub(r'<[^>]+>', '', text)
        
        # 移除多余空白字符
        text = re.sub(r'\s+', ' ', text).strip()
        
        # 截断过长内容
        if len(text) > 200:
            text = text[:200] + '...'
        
        return text
    
    async def search_all_platforms(self, keyword: str, platforms: List[str] = None, limit_per_platform: int = 5) -> Dict[str, List[Dict]]:
        """在所有平台搜索话题"""
        if platforms is None:
            platforms = list(self.search_configs.keys())
        
        logger.info(f"开始全平台搜索话题: {keyword}")
        
        # 并发搜索所有平台
        tasks = []
        for platform in platforms:
            task = self.search_topic_on_platform(platform, keyword, limit_per_platform)
            tasks.append(task)
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 整理结果
        all_results = {}
        for i, platform in enumerate(platforms):
            if isinstance(results[i], Exception):
                logger.error(f"平台{platform}搜索异常: {results[i]}")
                all_results[platform] = []
            else:
                all_results[platform] = results[i]
                logger.info(f"平台{platform}搜索到 {len(results[i])} 条结果")
        
        return all_results
    
    async def get_trending_related_topics(self, keyword: str) -> List[str]:
        """获取相关热门话题"""
        try:
            # 通过百度搜索获取相关搜索词
            encoded_keyword = quote(keyword)
            url = f"https://www.baidu.com/sugrec?prod=pc&wd={encoded_keyword}"
            
            response = await self.anti_crawler.safe_request(
                self.session,
                'GET', 
                url,
                platform='baidu'
            )
            
            if response.status_code == 200:
                data = response.json()
                suggestions = []
                
                if 'g' in data:
                    for item in data['g'][:10]:
                        if 'q' in item:
                            suggestions.append(item['q'])
                
                logger.info(f"获取到 {len(suggestions)} 个相关话题")
                return suggestions
            
        except Exception as e:
            logger.error(f"获取相关话题失败: {e}")
        
        return []
    
    async def close(self):
        """关闭连接"""
        await self.session.aclose()

# 全局实例
topic_searcher = TopicSearcher()