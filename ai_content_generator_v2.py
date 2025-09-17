"""
AI内容生成器 V2
使用配置文件管理多个AI模型，支持DeepSeek、Qwen、Gemini等最新模型
"""
import asyncio
import logging
from typing import List, Dict, Optional
import httpx
import json
from datetime import datetime
import random
from config.config_manager import config_manager, AIModelConfig
from config.prompt_manager import prompt_manager

logger = logging.getLogger(__name__)

class AIContentGeneratorV2:
    def __init__(self):
        """初始化AI内容生成器"""
        # 从配置管理器加载配置
        self.config_manager = config_manager
        self.content_settings = self.config_manager.get_content_settings()
        self.template_settings = self.config_manager.get_template_settings()
        
        # 验证配置
        validation = self.config_manager.validate_config()
        if validation['errors']:
            logger.error(f"配置错误: {validation['errors']}")
        if validation['warnings']:
            logger.warning(f"配置警告: {validation['warnings']}")
        
        # 加载提示词管理器
        self.prompt_manager = prompt_manager
        
        # 请求间隔控制
        self.last_request_time = {}
        self.min_interval = 1.0  # 最小请求间隔（秒）
        
        # 代理池（可扩展）
        self.proxies = []
    
    def get_template_by_category(self, category: str, template_id: str = None) -> str:
        """根据分类获取合适的内容模板"""
        if template_id:
            # 如果指定了模板ID，直接使用
            template = self.prompt_manager.get_template(template_id)
            if template:
                return template['template']
        
        # 根据分类查找合适的模板
        template = self.prompt_manager.get_template_by_category(category)
        if template:
            return template['template']
        
        # 如果没有找到，使用通用模板
        general_template = self.prompt_manager.get_template('general')
        if general_template:
            return general_template['template']
        
        # 最后的备用模板
        return """请为以下热搜话题生成一段适合数字人播报的口述内容：
                标题：{title}
                分类：{category}
                热度：{heat_value}
                
                要求：
                1. 语言自然流畅，适合口语表达
                2. 内容长度控制在{min_length}-{max_length}字
                3. 语气中性客观
                4. 突出话题的关键信息
                
                请直接返回播报内容，不要添加任何解释。"""
    
    async def generate_content_with_model(self, model_config: AIModelConfig, prompt: str) -> Optional[str]:
        """使用指定模型生成内容"""
        try:
            timeout = self.content_settings.get('timeout_seconds', 30)
            
            async with httpx.AsyncClient(timeout=timeout) as client:
                # 根据不同模型处理请求格式
                if model_config.name == 'gemini':
                    return await self._generate_with_gemini(client, model_config, prompt)
                elif model_config.name == 'claude':
                    return await self._generate_with_claude(client, model_config, prompt)
                else:
                    # 标准OpenAI格式（DeepSeek, Qwen, OpenAI, 智谱等）
                    return await self._generate_with_openai_format(client, model_config, prompt)
                    
        except Exception as e:
            logger.error(f"{model_config.name} 内容生成失败: {e}")
        
        return None
    
    async def _generate_with_openai_format(self, client: httpx.AsyncClient, model_config: AIModelConfig, prompt: str) -> Optional[str]:
        """使用OpenAI格式API生成内容"""
        response = await client.post(
            model_config.base_url,
            headers=model_config.headers,
            json={
                'model': model_config.model,
                'messages': [{'role': 'user', 'content': prompt}],
                'max_tokens': model_config.max_tokens,
                'temperature': model_config.temperature
            }
        )
        
        if response.status_code == 200:
            result = response.json()
            return result['choices'][0]['message']['content'].strip()
        else:
            logger.error(f"{model_config.name} API错误: {response.status_code} - {response.text}")
            return None
    
    async def _generate_with_claude(self, client: httpx.AsyncClient, model_config: AIModelConfig, prompt: str) -> Optional[str]:
        """使用Claude API生成内容"""
        response = await client.post(
            model_config.base_url,
            headers=model_config.headers,
            json={
                'model': model_config.model,
                'max_tokens': model_config.max_tokens,
                'messages': [{'role': 'user', 'content': prompt}]
            }
        )
        
        if response.status_code == 200:
            result = response.json()
            return result['content'][0]['text'].strip()
        else:
            logger.error(f"Claude API错误: {response.status_code} - {response.text}")
            return None
    
    async def _generate_with_gemini(self, client: httpx.AsyncClient, model_config: AIModelConfig, prompt: str) -> Optional[str]:
        """使用Gemini API生成内容，支持模型回退"""
        # 尝试的模型列表：主模型 + 备用模型
        models_to_try = [model_config.model]
        if model_config.fallback_models:
            models_to_try.extend(model_config.fallback_models)
        
        for model_name in models_to_try:
            try:
                # 构建Gemini专用URL
                url = model_config.base_url.format(model=model_name)
                if model_config.api_key:
                    url += f"?key={model_config.api_key}"
                
                response = await client.post(
                    url,
                    headers=model_config.headers,
                    json={
                        'contents': [{
                            'parts': [{'text': prompt}]
                        }],
                        'generationConfig': {
                            'maxOutputTokens': model_config.max_tokens,
                            'temperature': model_config.temperature
                        }
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    content = result['candidates'][0]['content']['parts'][0]['text'].strip()
                    logger.info(f"Gemini {model_name} 模型生成内容成功")
                    return content
                else:
                    logger.warning(f"Gemini {model_name} API错误: {response.status_code} - {response.text}")
                    if model_name == models_to_try[-1]:  # 最后一个模型也失败了
                        logger.error(f"所有Gemini模型都失败了")
                        return None
                    else:
                        logger.info(f"尝试Gemini备用模型: {models_to_try[models_to_try.index(model_name) + 1]}")
                        continue
                        
            except Exception as e:
                logger.warning(f"Gemini {model_name} 请求异常: {e}")
                if model_name == models_to_try[-1]:  # 最后一个模型也失败了
                    logger.error(f"所有Gemini模型都异常了")
                    return None
                else:
                    continue
        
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
    
    async def generate_spoken_content(self, hot_search: Dict, template_id: str = None) -> str:
        """为热搜生成口述内容"""
        try:
            # 获取热搜数据
            title = hot_search.get('title', '')
            category = hot_search.get('category', '其他')
            heat_value = hot_search.get('heat_value', 0)
            description = hot_search.get('description', '')
            keywords = hot_search.get('keywords', '')
            platform = hot_search.get('platform', '')
            url = hot_search.get('url', '')
            
            # 选择合适的模板
            template = self.get_template_by_category(category, template_id)
            min_length = self.content_settings.get('min_length', 30)
            max_length = self.content_settings.get('max_length', 120)
            
            # 准备模板变量
            template_vars = {
                'title': title,
                'category': category,
                'heat_value': heat_value,
                'description': description,
                'keywords': keywords,
                'platform': platform,
                'platform_name': self._get_platform_name(platform),
                'url': url,
                'min_length': min_length,
                'max_length': max_length,
                'current_time': datetime.now().strftime('%Y年%m月%d日'),
                'current_hour': datetime.now().hour
            }
            
            # 生成提示词
            try:
                prompt = template.format(**template_vars)
            except KeyError as e:
                logger.warning(f"模板变量缺失 {e}，使用备用模板")
                # 使用基础变量重新生成
                basic_vars = {
                    'title': title,
                    'category': category,
                    'heat_value': heat_value,
                    'min_length': min_length,
                    'max_length': max_length
                }
                basic_template = self.get_template_by_category('其他')
                prompt = basic_template.format(**basic_vars)
            
            # 尝试使用AI模型生成内容
            content = None
            
            # 获取可用的AI模型，按优先级尝试
            available_models = self.config_manager.get_enabled_models()
            
            for model_config in available_models:
                try:
                    content = await self.generate_content_with_model(model_config, prompt)
                    if content:
                        logger.info(f"使用 {model_config.name} 模型生成内容成功")
                        hot_search['content_generator'] = 'ai_model'
                        break
                except Exception as e:
                    logger.warning(f"模型 {model_config.name} 生成失败: {e}")
                    continue
            
            # 如果AI生成失败，使用备用内容
            if not content:
                if self.content_settings.get('enable_fallback', True):
                    logger.warning(f"AI内容生成失败，使用备用内容: {title}")
                    content = self.generate_fallback_content(hot_search)
                    hot_search['content_generator'] = 'fallback'
                else:
                    logger.error(f"AI内容生成失败且备用功能已禁用: {title}")
                    content = f"无法生成内容: {title}"
                    hot_search['content_generator'] = 'failed'
            
            # 记录生成结果
            hot_search['ai_spoken_content'] = content
            hot_search['content_generated_at'] = datetime.now().isoformat()
            
            return content
            
        except Exception as e:
            logger.error(f"生成口述内容失败: {e}")
            # 返回备用内容
            return self.generate_fallback_content(hot_search)
    
    async def batch_generate_content(self, hot_searches: List[Dict]) -> List[Dict]:
        """批量生成口述内容"""
        logger.info(f"开始批量生成 {len(hot_searches)} 个热搜的口述内容")
        
        # 从配置获取并发限制
        concurrent_limit = self.content_settings.get('concurrent_limit', 3)
        semaphore = asyncio.Semaphore(concurrent_limit)
        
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
                hot_searches[i]['content_generator'] = 'fallback'
                processed_results.append(hot_searches[i])
            else:
                processed_results.append(result)
        
        logger.info(f"批量内容生成完成，成功生成 {len(processed_results)} 个内容")
        return processed_results

# 全局实例
ai_content_generator_v2 = AIContentGeneratorV2()