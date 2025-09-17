"""
配置管理器
处理AI模型配置的加载、验证和管理
"""
import json
import os
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class AIModelConfig:
    name: str
    enabled: bool
    priority: int
    base_url: str
    headers: Dict[str, str]
    model: str
    max_tokens: int
    temperature: float
    description: str
    api_key: Optional[str] = None  # 用于Gemini等特殊API格式
    fallback_models: Optional[List[str]] = None  # 备用模型列表

class ConfigManager:
    def __init__(self, config_path: str = None):
        """初始化配置管理器"""
        if config_path is None:
            # 默认配置文件路径
            current_dir = os.path.dirname(os.path.abspath(__file__))
            config_path = os.path.join(current_dir, 'ai_config.json')
        
        self.config_path = config_path
        self.config_data = {}
        self.ai_models = {}
        self.load_config()
    
    def load_config(self):
        """加载配置文件"""
        try:
            if not os.path.exists(self.config_path):
                logger.warning(f"配置文件不存在: {self.config_path}")
                self._create_default_config()
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config_data = json.load(f)
            
            # 解析AI模型配置
            self._parse_ai_models()
            logger.info(f"配置加载成功，共加载 {len(self.ai_models)} 个AI模型")
            
        except Exception as e:
            logger.error(f"配置加载失败: {e}")
            self._create_default_config()
    
    def _create_default_config(self):
        """创建默认配置"""
        default_config = {
            "ai_models": {
                "deepseek": {
                    "enabled": True,
                    "priority": 1,
                    "base_url": "https://api.deepseek.com/v1/chat/completions",
                    "headers": {
                        "Authorization": "Bearer YOUR_DEEPSEEK_API_KEY",
                        "Content-Type": "application/json"
                    },
                    "model": "deepseek-chat",
                    "max_tokens": 200,
                    "temperature": 0.7,
                    "description": "DeepSeek Chat - 性价比极高的国产大模型"
                }
            },
            "content_settings": {
                "min_length": 30,
                "max_length": 120,
                "enable_fallback": True
            }
        }
        
        try:
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, ensure_ascii=False, indent=2)
            self.config_data = default_config
            self._parse_ai_models()
            logger.info("创建默认配置文件成功")
        except Exception as e:
            logger.error(f"创建默认配置失败: {e}")
    
    def _parse_ai_models(self):
        """解析AI模型配置"""
        self.ai_models = {}
        ai_models_config = self.config_data.get('ai_models', {})
        
        for name, config in ai_models_config.items():
            try:
                model_config = AIModelConfig(
                    name=name,
                    enabled=config.get('enabled', False),
                    priority=config.get('priority', 999),
                    base_url=config.get('base_url', ''),
                    headers=config.get('headers', {}),
                    model=config.get('model', ''),
                    max_tokens=config.get('max_tokens', 200),
                    temperature=config.get('temperature', 0.7),
                    description=config.get('description', ''),
                    api_key=config.get('api_key', None),
                    fallback_models=config.get('fallback_models', None)
                )
                self.ai_models[name] = model_config
            except Exception as e:
                logger.error(f"解析模型配置失败 {name}: {e}")
    
    def get_enabled_models(self) -> List[AIModelConfig]:
        """获取启用的AI模型，按优先级排序"""
        enabled_models = [
            model for model in self.ai_models.values() 
            if model.enabled and self._is_model_configured(model)
        ]
        
        # 按优先级排序（数字越小优先级越高）
        enabled_models.sort(key=lambda x: x.priority)
        
        logger.info(f"可用的AI模型: {[m.name for m in enabled_models]}")
        return enabled_models
    
    def _is_model_configured(self, model: AIModelConfig) -> bool:
        """检查模型是否已正确配置API密钥"""
        # 检查headers中的API密钥
        for key, value in model.headers.items():
            if isinstance(value, str) and 'YOUR_' in value and '_API_KEY' in value:
                logger.debug(f"模型 {model.name} 的API密钥未配置")
                return False
        
        # 检查独立的api_key字段（如Gemini）
        if model.api_key and isinstance(model.api_key, str):
            if 'YOUR_' in model.api_key and '_API_KEY' in model.api_key:
                logger.debug(f"模型 {model.name} 的API密钥未配置")
                return False
        
        return True
    
    def get_model_config(self, model_name: str) -> Optional[AIModelConfig]:
        """获取指定模型的配置"""
        return self.ai_models.get(model_name)
    
    def get_content_settings(self) -> Dict[str, Any]:
        """获取内容生成设置"""
        return self.config_data.get('content_settings', {
            'min_length': 30,
            'max_length': 120,
            'retry_attempts': 3,
            'timeout_seconds': 30,
            'concurrent_limit': 3,
            'enable_fallback': True
        })
    
    def get_template_settings(self) -> Dict[str, Any]:
        """获取模板设置"""
        return self.config_data.get('template_settings', {
            'enable_personalization': True,
            'platform_adaptation': True,
            'category_optimization': True,
            'keyword_enhancement': True
        })
    
    def update_api_key(self, model_name: str, api_key: str) -> bool:
        """更新指定模型的API密钥"""
        try:
            if model_name not in self.config_data['ai_models']:
                logger.error(f"模型 {model_name} 不存在")
                return False
            
            # 更新配置
            model_config = self.config_data['ai_models'][model_name]
            for key, value in model_config['headers'].items():
                if 'Authorization' in key or 'x-api-key' in key:
                    if 'Bearer' in value:
                        model_config['headers'][key] = f"Bearer {api_key}"
                    else:
                        model_config['headers'][key] = api_key
                    break
            
            # 保存配置
            self.save_config()
            
            # 重新加载配置
            self._parse_ai_models()
            
            logger.info(f"模型 {model_name} 的API密钥更新成功")
            return True
            
        except Exception as e:
            logger.error(f"更新API密钥失败: {e}")
            return False
    
    def enable_model(self, model_name: str, enabled: bool = True) -> bool:
        """启用/禁用指定模型"""
        try:
            if model_name not in self.config_data['ai_models']:
                logger.error(f"模型 {model_name} 不存在")
                return False
            
            self.config_data['ai_models'][model_name]['enabled'] = enabled
            self.save_config()
            self._parse_ai_models()
            
            status = "启用" if enabled else "禁用"
            logger.info(f"模型 {model_name} {status}成功")
            return True
            
        except Exception as e:
            logger.error(f"更新模型状态失败: {e}")
            return False
    
    def save_config(self):
        """保存配置到文件"""
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config_data, f, ensure_ascii=False, indent=2)
            logger.debug("配置保存成功")
        except Exception as e:
            logger.error(f"保存配置失败: {e}")
    
    def get_model_status(self) -> Dict[str, Dict[str, Any]]:
        """获取所有模型的状态信息"""
        status = {}
        for name, model in self.ai_models.items():
            is_configured = self._is_model_configured(model)
            status[name] = {
                'enabled': model.enabled,
                'configured': is_configured,
                'priority': model.priority,
                'description': model.description,
                'available': model.enabled and is_configured
            }
        return status
    
    def validate_config(self) -> Dict[str, List[str]]:
        """验证配置的有效性"""
        errors = []
        warnings = []
        
        # 检查是否有可用的模型
        enabled_models = self.get_enabled_models()
        if not enabled_models:
            warnings.append("没有可用的AI模型，将只使用备用模板")
        
        # 检查配置文件格式
        required_sections = ['ai_models', 'content_settings']
        for section in required_sections:
            if section not in self.config_data:
                errors.append(f"缺少必要配置段: {section}")
        
        # 检查模型配置完整性
        for name, model in self.ai_models.items():
            if model.enabled:
                if not model.base_url:
                    errors.append(f"模型 {name} 缺少base_url")
                if not model.model:
                    errors.append(f"模型 {name} 缺少model名称")
                if not self._is_model_configured(model):
                    warnings.append(f"模型 {name} 的API密钥未配置")
        
        return {
            'errors': errors,
            'warnings': warnings
        }

# 全局配置管理器实例
config_manager = ConfigManager()