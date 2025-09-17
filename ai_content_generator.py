"""
AI内容生成器
使用大语言模型为热搜话题生成适合数字人播报的口述内容
"""
import asyncio
import logging
from typing import List, Dict, Optional
import httpx
import json
from datetime import datetime
import random

logger = logging.getLogger(__name__)

class AIContentGenerator:
    def __init__(self):
        """初始化AI内容生成器"""
        # 支持多个AI模型API
        self.api_configs = {
            'openai': {
                'base_url': 'https://api.openai.com/v1/chat/completions',
                'headers': {'Authorization': 'Bearer YOUR_OPENAI_API_KEY'},
                'model': 'gpt-3.5-turbo'
            },
            'claude': {
                'base_url': 'https://api.anthropic.com/v1/messages',
                'headers': {
                    'x-api-key': 'YOUR_CLAUDE_API_KEY',
                    'anthropic-version': '2023-06-01'
                },
                'model': 'claude-3-haiku-20240307'
            },
            'tongyi': {
                'base_url': 'https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation',
                'headers': {'Authorization': 'Bearer YOUR_TONGYI_API_KEY'},
                'model': 'qwen-turbo'
            },
            'zhipu': {
                'base_url': 'https://open.bigmodel.cn/api/paas/v4/chat/completions',
                'headers': {'Authorization': 'Bearer YOUR_ZHIPU_API_KEY'},
                'model': 'glm-4'
            }
        }
        
        # 内容生成模板
        self.content_templates = {
            'news': """请为以下热搜新闻生成一段适合数字人播报的口述内容：
                    标题：{title}
                    分类：{category}
                    热度：{heat_value}
                    
                    要求：
                    1. 语言通俗易懂，适合口语表达
                    2. 内容长度控制在50-100字
                    3. 语气自然亲切，像新闻主播风格
                    4. 如果是敏感话题，请客观中性表达
                    5. 突出热搜的关键信息点
                    
                    请直接返回播报内容，不要添加任何解释。""",
                    
            'entertainment': """请为以下娱乐热搜生成一段适合数字人播报的口述内容：
                           标题：{title}
                           分类：{category}
                           热度：{heat_value}
                           
                           要求：
                           1. 语气轻松活泼，符合娱乐新闻风格
                           2. 内容长度控制在50-100字
                           3. 可以适当加入一些感叹词
                           4. 突出娱乐性和话题性
                           5. 避免过于严肃的表达
                           
                           请直接返回播报内容，不要添加任何解释。""",
                           
            'tech': """请为以下科技热搜生成一段适合数字人播报的口述内容：
                    标题：{title}
                    分类：{category}
                    热度：{heat_value}
                    
                    要求：
                    1. 语言专业但通俗，适合大众理解
                    2. 内容长度控制在50-100字
                    3. 突出科技创新的意义
                    4. 语气稳重专业
                    5. 可以适当解释专业术语
                    
                    请直接返回播报内容，不要添加任何解释。""",
                    
            'sports': """请为以下体育热搜生成一段适合数字人播报的口述内容：
                      标题：{title}
                      分类：{category}
                      热度：{heat_value}
                      
                      要求：
                      1. 语气激情饱满，符合体育解说风格
                      2. 内容长度控制在50-100字
                      3. 突出竞技性和精彩程度
                      4. 可以使用一些体育术语
                      5. 营造现场感和紧张感
                      
                      请直接返回播报内容，不要添加任何解释。""",
                      
            'general': """请为以下热搜话题生成一段适合数字人播报的口述内容：
                       标题：{title}
                       分类：{category}
                       热度：{heat_value}
                       
                       要求：
                       1. 语言自然流畅，适合口语表达
                       2. 内容长度控制在50-100字
                       3. 语气中性客观
                       4. 突出话题的关键信息
                       5. 避免主观判断和偏见
                       
                       请直接返回播报内容，不要添加任何解释。"""
        }
    
    def get_template_by_category(self, category: str) -> str:
        """根据分类获取合适的内容模板"""
        category_mapping = {
            '娱乐': 'entertainment',
            '科技': 'tech',
            '体育': 'sports',
            '社会': 'news',
            '财经': 'news',
            '健康': 'news',
            '教育': 'news',
            '游戏': 'entertainment',
            '时尚': 'entertainment',
            '美食': 'general',
            '旅游': 'general'
        }
        
        template_type = category_mapping.get(category, 'general')
        return self.content_templates[template_type]
    
    async def generate_content_with_openai(self, prompt: str) -> Optional[str]:
        """使用OpenAI API生成内容"""
        try:
            config = self.api_configs['openai']
            
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    config['base_url'],
                    headers=config['headers'],
                    json={
                        'model': config['model'],
                        'messages': [{'role': 'user', 'content': prompt}],
                        'max_tokens': 200,
                        'temperature': 0.7
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return result['choices'][0]['message']['content'].strip()
                else:
                    logger.error(f"OpenAI API错误: {response.status_code} - {response.text}")
                    
        except Exception as e:
            logger.error(f"OpenAI内容生成失败: {e}")
        
        return None
    
    async def generate_content_with_zhipu(self, prompt: str) -> Optional[str]:
        """使用智谱AI生成内容"""
        try:
            config = self.api_configs['zhipu']
            
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    config['base_url'],
                    headers=config['headers'],
                    json={
                        'model': config['model'],
                        'messages': [{'role': 'user', 'content': prompt}],
                        'max_tokens': 200,
                        'temperature': 0.7
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return result['choices'][0]['message']['content'].strip()
                else:
                    logger.error(f"智谱AI API错误: {response.status_code} - {response.text}")
                    
        except Exception as e:
            logger.error(f"智谱AI内容生成失败: {e}")
        
        return None
    
    def generate_fallback_content(self, hot_search: Dict) -> str:
        """生成备用内容（当AI API不可用时）"""
        title = hot_search.get('title', '未知话题')
        category = hot_search.get('category', '其他')
        platform = hot_search.get('platform', '')
        
        # 根据分类生成不同风格的内容
        if category == '娱乐':
            templates = [
                f"最新娱乐热搜：{title}，这个话题在{self._get_platform_name(platform)}上引起了广泛关注，大家都在热议呢！",
                f"娱乐圈又有新动态啦！{title}成为了热门话题，快来看看发生了什么有趣的事情吧！",
                f"今天{self._get_platform_name(platform)}上最火的娱乐话题是：{title}，网友们的讨论可是相当精彩哦！"
            ]
        elif category == '科技':
            templates = [
                f"科技前沿资讯：{title}，这项新技术或新发现值得我们关注，让我们一起了解科技发展的最新动态。",
                f"今日科技热点：{title}，在{self._get_platform_name(platform)}平台上获得了高度关注，科技创新永不停步。",
                f"科技界新消息：{title}，这个话题反映了当前科技发展的重要趋势。"
            ]
        elif category == '体育':
            templates = [
                f"体育热点快报：{title}，精彩的体育赛事总是能激发大家的热情，一起来关注体育动态吧！",
                f"运动健儿们又有新表现啦！{title}在{self._get_platform_name(platform)}上成为热门话题。",
                f"体育圈最新消息：{title}，运动的魅力总是让人激动不已！"
            ]
        else:
            templates = [
                f"今日热搜话题：{title}，在{self._get_platform_name(platform)}平台上获得了广泛关注，让我们一起来了解这个话题。",
                f"最新资讯：{title}，这个话题引起了网友们的热烈讨论，值得我们关注。",
                f"热门话题更新：{title}，在社交媒体上引发了大量关注和讨论。"
            ]
        
        return random.choice(templates)
    
    def _get_platform_name(self, platform: str) -> str:
        """获取平台中文名"""
        names = {
            'weibo': '微博',
            'xiaohongshu': '小红书',
            'zhihu': '知乎',
            'toutiao': '今日头条',
            'baidu': '百度',
            'netease': '网易',
            'sina': '新浪',
            'bilibili': 'B站'
        }
        return names.get(platform, platform)
    
    async def generate_spoken_content(self, hot_search: Dict) -> str:
        """为热搜生成口述内容"""
        try:
            title = hot_search.get('title', '')
            category = hot_search.get('category', '其他')
            heat_value = hot_search.get('heat_value', 0)
            
            # 选择合适的模板
            template = self.get_template_by_category(category)
            prompt = template.format(
                title=title,
                category=category,
                heat_value=heat_value
            )
            
            # 尝试使用AI模型生成内容
            content = None
            
            # 优先使用智谱AI（免费额度较多）
            content = await self.generate_content_with_zhipu(prompt)
            
            # 如果智谱AI失败，尝试OpenAI
            if not content:
                content = await self.generate_content_with_openai(prompt)
            
            # 如果AI生成失败，使用备用内容
            if not content:
                logger.warning(f"AI内容生成失败，使用备用内容: {title}")
                content = self.generate_fallback_content(hot_search)
            
            # 记录生成结果
            hot_search['ai_spoken_content'] = content
            hot_search['content_generated_at'] = datetime.now().isoformat()
            hot_search['content_generator'] = 'ai_model' if content != self.generate_fallback_content(hot_search) else 'fallback'
            
            return content
            
        except Exception as e:
            logger.error(f"生成口述内容失败: {e}")
            # 返回备用内容
            return self.generate_fallback_content(hot_search)
    
    async def batch_generate_content(self, hot_searches: List[Dict]) -> List[Dict]:
        """批量生成口述内容"""
        logger.info(f"开始批量生成 {len(hot_searches)} 个热搜的口述内容")
        
        # 限制并发数量，避免API限流
        semaphore = asyncio.Semaphore(3)
        
        async def generate_single(hot_search):
            async with semaphore:
                content = await self.generate_spoken_content(hot_search)
                # 添加一定的延迟，避免API调用过快
                await asyncio.sleep(0.5)
                return hot_search
        
        # 并发生成内容
        tasks = [generate_single(hs) for hs in hot_searches]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理结果
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"生成内容时出错: {result}")
                # 使用原数据并添加备用内容
                hot_searches[i]['ai_spoken_content'] = self.generate_fallback_content(hot_searches[i])
                processed_results.append(hot_searches[i])
            else:
                processed_results.append(result)
        
        logger.info(f"批量内容生成完成，成功生成 {len(processed_results)} 个内容")
        return processed_results

# 全局实例
ai_content_generator = AIContentGenerator()