"""
提示词管理服务
处理提示词模板的CRUD操作和业务逻辑
"""

from typing import List, Dict, Optional, Any
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from datetime import datetime
import json
import re

from database import PromptTemplate, PromptGenerationLog, get_db


class PromptService:
    
    @staticmethod
    def create_template(db: Session, template_data: Dict) -> PromptTemplate:
        """创建新的提示词模板"""
        # 验证必要字段
        required_fields = ['template_id', 'name', 'template_content']
        for field in required_fields:
            if not template_data.get(field):
                raise ValueError(f"缺少必要字段: {field}")
        
        # 检查模板ID是否已存在
        existing = db.query(PromptTemplate).filter(
            PromptTemplate.template_id == template_data['template_id']
        ).first()
        if existing:
            raise ValueError(f"模板ID '{template_data['template_id']}' 已存在")
        
        # 提取模板变量
        variables = PromptService._extract_template_variables(template_data['template_content'])
        
        # 创建新模板
        template = PromptTemplate(
            template_id=template_data['template_id'],
            name=template_data['name'],
            description=template_data.get('description', ''),
            template_content=template_data['template_content'],
            variables=variables,
            category_mapping=template_data.get('category_mapping', []),
            style=template_data.get('style', 'neutral'),
            is_active=template_data.get('is_active', True),
            is_built_in=template_data.get('is_built_in', False),
            created_by=template_data.get('created_by', 'user')
        )
        
        db.add(template)
        db.commit()
        db.refresh(template)
        return template
    
    @staticmethod
    def get_template(db: Session, template_id: str) -> Optional[PromptTemplate]:
        """获取指定的提示词模板"""
        return db.query(PromptTemplate).filter(
            and_(
                PromptTemplate.template_id == template_id,
                PromptTemplate.is_active == True
            )
        ).first()
    
    @staticmethod
    def get_all_templates(db: Session, include_inactive: bool = False) -> List[PromptTemplate]:
        """获取所有提示词模板"""
        query = db.query(PromptTemplate)
        if not include_inactive:
            query = query.filter(PromptTemplate.is_active == True)
        return query.order_by(PromptTemplate.created_at.desc()).all()
    
    @staticmethod
    def update_template(db: Session, template_id: str, update_data: Dict) -> PromptTemplate:
        """更新提示词模板"""
        template = db.query(PromptTemplate).filter(
            PromptTemplate.template_id == template_id
        ).first()
        
        if not template:
            raise ValueError(f"模板 '{template_id}' 不存在")
        
        # 检查是否为内置模板
        if template.is_built_in and template_id in ['general', 'news', 'entertainment', 'tech', 'sports']:
            # 内置模板只允许修改部分字段
            allowed_fields = ['name', 'description', 'template_content', 'style', 'category_mapping']
            update_data = {k: v for k, v in update_data.items() if k in allowed_fields}
        
        # 如果更新了模板内容，重新提取变量
        if 'template_content' in update_data:
            update_data['variables'] = PromptService._extract_template_variables(
                update_data['template_content']
            )
        
        # 更新字段
        for field, value in update_data.items():
            if hasattr(template, field):
                setattr(template, field, value)
        
        template.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(template)
        return template
    
    @staticmethod
    def delete_template(db: Session, template_id: str) -> bool:
        """删除提示词模板"""
        template = db.query(PromptTemplate).filter(
            PromptTemplate.template_id == template_id
        ).first()
        
        if not template:
            raise ValueError(f"模板 '{template_id}' 不存在")
        
        # 检查是否为内置模板
        if template.is_built_in:
            raise ValueError(f"不能删除内置模板 '{template_id}'")
        
        # 软删除 - 标记为不活跃
        template.is_active = False
        template.updated_at = datetime.utcnow()
        db.commit()
        return True
    
    @staticmethod
    def generate_prompt(db: Session, template_id: str, variables: Dict) -> str:
        """使用模板生成提示词"""
        template = PromptService.get_template(db, template_id)
        if not template:
            raise ValueError(f"模板 '{template_id}' 不存在")
        
        try:
            # 生成提示词
            prompt = template.template_content.format(**variables)
            
            # 更新使用次数
            template.usage_count += 1
            db.commit()
            
            return prompt
        except KeyError as e:
            raise ValueError(f"模板变量缺失: {e}")
        except Exception as e:
            raise ValueError(f"生成提示词失败: {e}")
    
    @staticmethod
    def test_template(db: Session, template_id: str, test_data: Dict) -> Dict:
        """测试模板生成效果"""
        template = PromptService.get_template(db, template_id)
        if not template:
            raise ValueError(f"模板 '{template_id}' 不存在")
        
        # 准备测试数据，使用默认值填充缺失的变量
        complete_data = PromptService._prepare_test_data(template.variables, test_data)
        
        try:
            # 生成提示词
            prompt = template.template_content.format(**complete_data)
            
            return {
                'status': 'success',
                'prompt': prompt,
                'template_data': complete_data,
                'variables_used': list(template.variables)
            }
        except Exception as e:
            return {
                'status': 'error',
                'error': str(e),
                'template_data': complete_data
            }
    
    @staticmethod
    def get_template_by_category(db: Session, category: str) -> Optional[PromptTemplate]:
        """根据分类获取合适的模板"""
        # 优先查找有明确分类映射的模板
        template = db.query(PromptTemplate).filter(
            and_(
                PromptTemplate.is_active == True,
                PromptTemplate.category_mapping.contains(f'"{category}"')
            )
        ).first()
        
        if template:
            return template
        
        # 如果没有找到，返回通用模板
        return PromptService.get_template(db, 'general')
    
    @staticmethod
    def get_template_statistics(db: Session) -> Dict:
        """获取模板使用统计"""
        total_templates = db.query(func.count(PromptTemplate.id)).filter(
            PromptTemplate.is_active == True
        ).scalar()
        
        built_in_count = db.query(func.count(PromptTemplate.id)).filter(
            and_(
                PromptTemplate.is_active == True,
                PromptTemplate.is_built_in == True
            )
        ).scalar()
        
        user_count = total_templates - built_in_count
        
        # 获取最常用的模板
        most_used = db.query(PromptTemplate).filter(
            PromptTemplate.is_active == True
        ).order_by(PromptTemplate.usage_count.desc()).limit(5).all()
        
        return {
            'total_templates': total_templates,
            'built_in_templates': built_in_count,
            'user_templates': user_count,
            'most_used_templates': [
                {
                    'template_id': t.template_id,
                    'name': t.name,
                    'usage_count': t.usage_count
                }
                for t in most_used
            ]
        }
    
    @staticmethod
    def log_generation(db: Session, log_data: Dict) -> PromptGenerationLog:
        """记录提示词生成日志"""
        log = PromptGenerationLog(
            template_id=log_data['template_id'],
            hot_search_id=log_data.get('hot_search_id'),
            input_data=log_data.get('input_data'),
            generated_prompt=log_data.get('generated_prompt'),
            generated_content=log_data.get('generated_content'),
            generation_status=log_data.get('generation_status', 'success'),
            error_message=log_data.get('error_message'),
            processing_time=log_data.get('processing_time', 0.0)
        )
        
        db.add(log)
        db.commit()
        db.refresh(log)
        return log
    
    @staticmethod
    def export_templates(db: Session) -> Dict:
        """导出所有模板配置"""
        templates = PromptService.get_all_templates(db, include_inactive=False)
        
        export_data = {
            'version': '1.0',
            'exported_at': datetime.utcnow().isoformat(),
            'templates': []
        }
        
        for template in templates:
            template_data = {
                'template_id': template.template_id,
                'name': template.name,
                'description': template.description,
                'template_content': template.template_content,
                'variables': template.variables,
                'category_mapping': template.category_mapping,
                'style': template.style,
                'is_built_in': template.is_built_in,
                'usage_count': template.usage_count,
                'created_at': template.created_at.isoformat() if template.created_at else None
            }
            export_data['templates'].append(template_data)
        
        return export_data
    
    @staticmethod
    def import_templates(db: Session, import_data: Dict, overwrite: bool = False) -> Dict:
        """导入模板配置"""
        if 'templates' not in import_data:
            raise ValueError("导入数据格式错误：缺少 'templates' 字段")
        
        imported_count = 0
        skipped_count = 0
        error_count = 0
        errors = []
        
        for template_data in import_data['templates']:
            try:
                # 检查是否已存在
                existing = db.query(PromptTemplate).filter(
                    PromptTemplate.template_id == template_data['template_id']
                ).first()
                
                if existing and not overwrite:
                    skipped_count += 1
                    continue
                
                if existing and overwrite:
                    # 更新现有模板
                    PromptService.update_template(db, template_data['template_id'], template_data)
                else:
                    # 创建新模板
                    PromptService.create_template(db, template_data)
                
                imported_count += 1
                
            except Exception as e:
                error_count += 1
                errors.append(f"模板 {template_data.get('template_id', '未知')}: {str(e)}")
        
        return {
            'imported': imported_count,
            'skipped': skipped_count,
            'errors': error_count,
            'error_details': errors
        }
    
    @staticmethod
    def _extract_template_variables(template_content: str) -> List[str]:
        """从模板内容中提取变量"""
        # 匹配 {变量名} 格式的变量
        pattern = r'\{(\w+)\}'
        variables = re.findall(pattern, template_content)
        return list(set(variables))  # 去重
    
    @staticmethod
    def _prepare_test_data(template_variables: List[str], test_data: Dict) -> Dict:
        """准备测试数据，为缺失的变量提供默认值"""
        complete_data = test_data.copy()
        
        # 默认值映射
        default_values = {
            'title': '测试热搜标题',
            'category': '测试分类',
            'heat_value': '100万',
            'description': '这是一个测试描述，用于演示模板效果',
            'keywords': '测试,关键词,热搜',
            'platform': 'test',
            'platform_name': '测试平台',
            'min_length': 30,
            'max_length': 120,
            'current_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'current_date': datetime.now().strftime('%Y-%m-%d'),
            'current_hour': datetime.now().hour,
            'rank': 1,
            'url': 'https://example.com/test'
        }
        
        # 为缺失的变量提供默认值
        for var in template_variables:
            if var not in complete_data:
                complete_data[var] = default_values.get(var, f'测试_{var}')
        
        return complete_data


def init_default_templates(db: Session):
    """初始化默认模板"""
    default_templates = [
        {
            'template_id': 'general',
            'name': '通用播报',
            'description': '适合所有类型内容的通用模板',
            'template_content': '''请为以下热搜话题生成一段适合数字人播报的口述内容：

标题：{title}
分类：{category}
热度：{heat_value}
描述：{description}

要求：
1. 语言自然流畅，适合口语表达
2. 内容长度控制在{min_length}-{max_length}字之间
3. 语气客观亲和，避免过于情绪化
4. 重点突出话题的关键信息和社会意义

请直接返回播报内容，无需其他说明。''',
            'category_mapping': [],
            'style': 'neutral',
            'is_built_in': True
        },
        {
            'template_id': 'news',
            'name': '新闻资讯',
            'description': '适合新闻时事类内容的专业模板',
            'template_content': '''请为以下新闻热搜生成专业的数字人播报内容：

新闻标题：{title}
新闻分类：{category}
关注热度：{heat_value}
新闻概要：{description}

播报要求：
1. 采用新闻播报的专业语调和节奏
2. 内容准确客观，突出新闻价值和影响
3. 字数控制在{min_length}-{max_length}字
4. 语言规范，符合新闻播报标准
5. 适当分析事件的背景和意义

请生成符合新闻播报标准的口述内容：''',
            'category_mapping': ['时政', '社会', '国际', '军事', '法治'],
            'style': 'professional',
            'is_built_in': True
        },
        {
            'template_id': 'entertainment',
            'name': '娱乐资讯',
            'description': '适合娱乐八卦类内容的轻松模板',
            'template_content': '''请为以下娱乐热搜生成生动有趣的数字人播报内容：

话题：{title}
分类：{category}
热度指数：{heat_value}
详情：{description}

播报风格：
1. 语调轻松活泼，贴近年轻观众
2. 内容生动有趣，但避免过度八卦
3. 长度{min_length}-{max_length}字，节奏明快
4. 可适当加入流行语和网络用语
5. 保持客观理性，传递正能量

请生成适合娱乐频道的播报内容：''',
            'category_mapping': ['娱乐', '影视', '音乐', '综艺', '明星'],
            'style': 'casual',
            'is_built_in': True
        },
        {
            'template_id': 'tech',
            'name': '科技资讯',
            'description': '适合科技数码类内容的专业模板',
            'template_content': '''请为以下科技热搜生成专业的数字人播报内容：

科技话题：{title}
领域分类：{category}
关注度：{heat_value}
技术概述：{description}

播报特点：
1. 用通俗易懂的语言解释技术概念
2. 突出科技创新的价值和影响
3. 内容长度{min_length}-{max_length}字
4. 保持专业性的同时确保观众理解
5. 可适当分析技术趋势和发展前景

请生成适合科技频道的专业播报：''',
            'category_mapping': ['科技', '数码', 'AI', '互联网', '通信'],
            'style': 'professional',
            'is_built_in': True
        },
        {
            'template_id': 'sports',
            'name': '体育资讯',
            'description': '适合体育赛事类内容的激情模板',
            'template_content': '''请为以下体育热搜生成充满激情的数字人播报内容：

体育话题：{title}
运动分类：{category}
关注热度：{heat_value}
赛事详情：{description}

播报风格：
1. 语调充满激情和活力
2. 突出体育精神和竞技魅力
3. 内容{min_length}-{max_length}字，节奏感强
4. 可使用体育专业术语和激励性语言
5. 传递积极向上的体育文化

请生成适合体育频道的激情播报：''',
            'category_mapping': ['体育', '足球', '篮球', '奥运', '健身'],
            'style': 'enthusiastic',
            'is_built_in': True
        }
    ]
    
    for template_data in default_templates:
        # 检查是否已存在
        existing = db.query(PromptTemplate).filter(
            PromptTemplate.template_id == template_data['template_id']
        ).first()
        
        if not existing:
            try:
                PromptService.create_template(db, template_data)
                print(f"✅ 创建默认模板: {template_data['name']}")
            except Exception as e:
                print(f"❌ 创建模板失败 {template_data['template_id']}: {e}")
        else:
            print(f"⚠️  模板已存在: {template_data['name']}")