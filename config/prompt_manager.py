"""
AI内容生成提示词管理器
支持动态加载、编辑和管理提示词模板
"""
import json
import os
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

logger = logging.getLogger(__name__)

class PromptManager:
    def __init__(self, config_path: str = "config/prompt_templates.json"):
        """初始化提示词管理器"""
        self.config_path = config_path
        self.templates = {}
        self.style_settings = {}
        self.meta = {}
        self.load_templates()
    
    def load_templates(self) -> bool:
        """加载提示词模板配置"""
        try:
            if not os.path.exists(self.config_path):
                logger.warning(f"提示词模板文件不存在: {self.config_path}")
                self._create_default_templates()
                return True
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            self.templates = config.get('prompt_templates', {})
            self.style_settings = config.get('style_settings', {})
            self.meta = config.get('meta', {})
            
            logger.info(f"成功加载 {len(self.templates)} 个提示词模板")
            return True
            
        except Exception as e:
            logger.error(f"加载提示词模板失败: {e}")
            self._create_default_templates()
            return False
    
    def save_templates(self) -> bool:
        """保存提示词模板到文件"""
        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            
            config = {
                "prompt_templates": self.templates,
                "style_settings": self.style_settings,
                "meta": {
                    **self.meta,
                    "last_modified": datetime.now().isoformat()
                }
            }
            
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            
            logger.info("提示词模板保存成功")
            return True
            
        except Exception as e:
            logger.error(f"保存提示词模板失败: {e}")
            return False
    
    def get_template(self, template_id: str) -> Optional[Dict]:
        """获取指定的提示词模板"""
        return self.templates.get(template_id)
    
    def get_template_by_category(self, category: str) -> Optional[Dict]:
        """根据分类获取合适的模板"""
        # 遍历所有模板，找到匹配的分类
        for template_id, template in self.templates.items():
            if category in template.get('category_mapping', []):
                return template
        
        # 如果没有找到特定分类的模板，返回通用模板
        return self.templates.get('general')
    
    def get_all_templates(self) -> Dict:
        """获取所有模板"""
        return self.templates
    
    def get_template_list(self) -> List[Dict]:
        """获取模板列表（包含基本信息）"""
        templates_list = []
        for template_id, template in self.templates.items():
            templates_list.append({
                'id': template_id,
                'name': template.get('name', template_id),
                'description': template.get('description', ''),
                'category_mapping': template.get('category_mapping', []),
                'style': template.get('style', 'neutral'),
                'variables': template.get('variables', [])
            })
        return templates_list
    
    def add_template(self, template_id: str, template_data: Dict) -> bool:
        """添加新的提示词模板"""
        try:
            # 验证必要字段
            required_fields = ['name', 'template', 'variables']
            for field in required_fields:
                if field not in template_data:
                    logger.error(f"模板缺少必要字段: {field}")
                    return False
            
            self.templates[template_id] = template_data
            self.save_templates()
            logger.info(f"成功添加模板: {template_id}")
            return True
            
        except Exception as e:
            logger.error(f"添加模板失败: {e}")
            return False
    
    def update_template(self, template_id: str, template_data: Dict) -> bool:
        """更新提示词模板"""
        try:
            if template_id not in self.templates:
                logger.error(f"模板不存在: {template_id}")
                return False
            
            self.templates[template_id].update(template_data)
            self.save_templates()
            logger.info(f"成功更新模板: {template_id}")
            return True
            
        except Exception as e:
            logger.error(f"更新模板失败: {e}")
            return False
    
    def delete_template(self, template_id: str) -> bool:
        """删除提示词模板"""
        try:
            if template_id not in self.templates:
                logger.error(f"模板不存在: {template_id}")
                return False
            
            # 不允许删除基础模板
            basic_templates = ['news', 'entertainment', 'tech', 'sports', 'general']
            if template_id in basic_templates:
                logger.error(f"不能删除基础模板: {template_id}")
                return False
            
            del self.templates[template_id]
            self.save_templates()
            logger.info(f"成功删除模板: {template_id}")
            return True
            
        except Exception as e:
            logger.error(f"删除模板失败: {e}")
            return False
    
    def generate_prompt(self, template_id: str, variables: Dict) -> str:
        """使用模板生成提示词"""
        template = self.get_template(template_id)
        if not template:
            logger.error(f"模板不存在: {template_id}")
            return ""
        
        try:
            prompt_template = template['template']
            
            # 填充变量
            formatted_prompt = prompt_template.format(**variables)
            
            logger.debug(f"使用模板 {template_id} 生成提示词成功")
            return formatted_prompt
            
        except KeyError as e:
            logger.error(f"模板变量缺失: {e}")
            return ""
        except Exception as e:
            logger.error(f"生成提示词失败: {e}")
            return ""
    
    def validate_template(self, template_data: Dict) -> tuple[bool, str]:
        """验证模板数据"""
        try:
            # 检查必要字段
            required_fields = ['name', 'template', 'variables']
            for field in required_fields:
                if field not in template_data:
                    return False, f"缺少必要字段: {field}"
            
            # 检查模板格式
            template_str = template_data['template']
            variables = template_data['variables']
            
            # 尝试用示例数据格式化模板
            test_vars = {var: f"test_{var}" for var in variables}
            test_vars.update({
                'min_length': 30,
                'max_length': 120,
                'title': '测试标题',
                'category': '测试分类',
                'heat_value': '1000万',
                'description': '测试描述',
                'keywords': '测试,关键词'
            })
            
            template_str.format(**test_vars)
            
            return True, "模板验证通过"
            
        except KeyError as e:
            return False, f"模板中使用了未定义的变量: {e}"
        except Exception as e:
            return False, f"模板验证失败: {e}"
    
    def get_style_settings(self) -> Dict:
        """获取风格设置"""
        return self.style_settings
    
    def export_templates(self, export_path: str) -> bool:
        """导出模板配置"""
        try:
            config = {
                "prompt_templates": self.templates,
                "style_settings": self.style_settings,
                "meta": {
                    **self.meta,
                    "exported_at": datetime.now().isoformat(),
                    "exported_from": self.config_path
                }
            }
            
            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            
            logger.info(f"模板配置导出成功: {export_path}")
            return True
            
        except Exception as e:
            logger.error(f"导出模板配置失败: {e}")
            return False
    
    def import_templates(self, import_path: str, overwrite: bool = False) -> bool:
        """导入模板配置"""
        try:
            with open(import_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            imported_templates = config.get('prompt_templates', {})
            
            # 验证导入的模板
            for template_id, template_data in imported_templates.items():
                is_valid, error_msg = self.validate_template(template_data)
                if not is_valid:
                    logger.error(f"导入的模板 {template_id} 验证失败: {error_msg}")
                    return False
            
            # 导入模板
            if overwrite:
                self.templates.update(imported_templates)
            else:
                for template_id, template_data in imported_templates.items():
                    if template_id not in self.templates:
                        self.templates[template_id] = template_data
            
            # 导入风格设置
            if 'style_settings' in config:
                self.style_settings.update(config['style_settings'])
            
            self.save_templates()
            logger.info(f"成功导入 {len(imported_templates)} 个模板")
            return True
            
        except Exception as e:
            logger.error(f"导入模板配置失败: {e}")
            return False
    
    def _create_default_templates(self):
        """创建默认模板"""
        self.templates = {
            "general": {
                "name": "通用播报",
                "description": "适合所有类型内容的通用模板",
                "template": "请为以下热搜话题生成一段适合数字人播报的口述内容：\n标题：{title}\n分类：{category}\n热度：{heat_value}\n\n要求：\n1. 语言自然流畅\n2. 内容长度{min_length}-{max_length}字\n3. 语气客观亲和\n\n请直接返回播报内容。",
                "variables": ["title", "category", "heat_value", "min_length", "max_length"],
                "category_mapping": [],
                "style": "neutral"
            }
        }
        
        self.style_settings = {
            "neutral": {
                "tone": "中性",
                "pace": "适中",
                "emotion": "客观"
            }
        }
        
        self.meta = {
            "version": "1.0",
            "created_at": datetime.now().isoformat(),
            "description": "默认提示词模板"
        }
        
        self.save_templates()

# 全局实例
prompt_manager = PromptManager()