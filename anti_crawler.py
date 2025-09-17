"""
反爬虫工具模块
提供用户代理轮换、代理支持、请求限速等功能
"""
import asyncio
import random
import time
from typing import Dict, List, Optional
import httpx
import logging

logger = logging.getLogger(__name__)

class AntiCrawlerTools:
    def __init__(self):
        # 详细的User-Agent池
        self.user_agents = [
            # Chrome Desktop
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            
            # Firefox Desktop
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0',
            
            # Safari Desktop
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
            
            # Edge Desktop
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
            
            # Mobile Chrome
            'Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1',
            'Mozilla/5.0 (Linux; Android 11; SM-G975F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36',
            
            # WeChat Browser
            'Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.44(0x18002c2c) NetType/WIFI Language/zh_CN',
            'Mozilla/5.0 (Linux; Android 11; SM-G975F) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/120.0.0.0 Mobile Safari/537.36 MicroMessenger/8.0.44.2502(0x28002C34) Process/tools WeChat/arm64 Weixin NetType/WIFI Language/zh_CN ABI/arm64',
        ]
        
        # 请求间隔控制
        self.last_request_time = {}
        self.min_interval = 1.0  # 最小请求间隔（秒）
        
        # 代理池（可扩展）
        self.proxies = []
    
    def get_random_user_agent(self) -> str:
        """获取随机User-Agent"""
        return random.choice(self.user_agents)
    
    def get_random_headers(self, platform: str = "general") -> Dict[str, str]:
        """根据平台获取随机请求头"""
        base_headers = {
            'User-Agent': self.get_random_user_agent(),
            'Accept-Language': random.choice([
                'zh-CN,zh;q=0.9,en;q=0.8',
                'zh-CN,zh;q=0.9',
                'zh-CN,zh;q=0.8,en;q=0.7',
                'zh-CN,zh-TW;q=0.9,en;q=0.8'
            ]),
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'DNT': random.choice(['1', '0']),
            'Cache-Control': random.choice(['no-cache', 'max-age=0']),
        }
        
        # 平台特定headers
        platform_headers = {
            'weibo': {
                'Accept': 'application/json, text/plain, */*',
                'Referer': 'https://weibo.com/',
                'Origin': 'https://weibo.com',
                'X-Requested-With': 'XMLHttpRequest',
                'Sec-Fetch-Dest': 'empty',
                'Sec-Fetch-Mode': 'cors',
                'Sec-Fetch-Site': 'same-origin',
            },
            'xiaohongshu': {
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
                'Referer': 'https://www.xiaohongshu.com/',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'same-origin',
            },
            'zhihu': {
                'Accept': 'application/json, text/plain, */*',
                'Referer': 'https://www.zhihu.com/',
                'Origin': 'https://www.zhihu.com',
                'X-Requested-With': 'fetch',
            },
            'toutiao': {
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
                'Referer': 'https://www.toutiao.com/',
            },
            'baidu': {
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
                'Referer': 'https://www.baidu.com/',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'cross-site',
            },
            'netease': {
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
                'Referer': 'https://news.163.com/',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
            },
            'sina': {
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
                'Referer': 'https://news.sina.com.cn/',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
            },
            'bilibili': {
                'Accept': 'application/json, text/plain, */*',
                'Referer': 'https://www.bilibili.com/',
                'Origin': 'https://www.bilibili.com',
                'Sec-Fetch-Dest': 'empty',
                'Sec-Fetch-Mode': 'cors',
                'Sec-Fetch-Site': 'same-site',
            }
        }
        
        if platform in platform_headers:
            base_headers.update(platform_headers[platform])
        else:
            base_headers['Accept'] = 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8'
        
        return base_headers
    
    async def wait_if_needed(self, url: str):
        """根据URL控制请求频率"""
        domain = self._extract_domain(url)
        current_time = time.time()
        
        if domain in self.last_request_time:
            elapsed = current_time - self.last_request_time[domain]
            if elapsed < self.min_interval:
                wait_time = self.min_interval - elapsed + random.uniform(0, 0.5)
                logger.debug(f"请求限速，等待 {wait_time:.2f} 秒")
                await asyncio.sleep(wait_time)
        
        self.last_request_time[domain] = time.time()
    
    def _extract_domain(self, url: str) -> str:
        """从URL提取域名"""
        from urllib.parse import urlparse
        return urlparse(url).netloc
    
    def add_proxy(self, proxy: str):
        """添加代理"""
        self.proxies.append(proxy)
    
    def get_random_proxy(self) -> Optional[str]:
        """获取随机代理"""
        if self.proxies:
            return random.choice(self.proxies)
        return None
    
    async def safe_request(self, session: httpx.AsyncClient, method: str, url: str, 
                          platform: str = "general", **kwargs) -> httpx.Response:
        """安全请求，带重试机制"""
        max_retries = 3
        base_delay = 1.0
        
        for attempt in range(max_retries):
            try:
                # 请求前等待
                await self.wait_if_needed(url)
                
                # 设置headers
                headers = self.get_random_headers(platform)
                if 'headers' in kwargs:
                    headers.update(kwargs.pop('headers'))
                
                # 设置代理（如果有）
                proxy = self.get_random_proxy()
                if proxy:
                    kwargs['proxies'] = {'http://': proxy, 'https://': proxy}
                
                # 发起请求
                response = await session.request(method, url, headers=headers, **kwargs)
                
                # 检查响应状态
                if response.status_code in [200, 201, 202]:
                    return response
                elif response.status_code == 429:  # Too Many Requests
                    logger.warning(f"请求过于频繁，状态码: {response.status_code}")
                    if attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt) + random.uniform(0, 1)
                        logger.info(f"等待 {delay:.2f} 秒后重试...")
                        await asyncio.sleep(delay)
                        continue
                elif response.status_code in [403, 418]:  # Forbidden or I'm a teapot (anti-bot)
                    logger.warning(f"可能被反爬虫拦截，状态码: {response.status_code}")
                    if attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt) + random.uniform(0, 2)
                        await asyncio.sleep(delay)
                        continue
                
                return response
                
            except httpx.TimeoutException:
                logger.warning(f"请求超时，尝试 {attempt + 1}/{max_retries}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(base_delay * (attempt + 1))
                    continue
                raise
            except httpx.NetworkError as e:
                logger.warning(f"网络错误: {e}，尝试 {attempt + 1}/{max_retries}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(base_delay * (attempt + 1))
                    continue
                raise
            except Exception as e:
                logger.error(f"请求异常: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(base_delay * (attempt + 1))
                    continue
                raise
        
        raise Exception(f"请求失败，已重试 {max_retries} 次")

# 全局实例
anti_crawler_tools = AntiCrawlerTools()