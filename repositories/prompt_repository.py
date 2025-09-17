"""
提示词模板Repository
提供提示词模板的专业化访问接口
"""

from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc, func
from .base import BaseRepository
from database import PromptTemplate
from cache import cache_result, CacheKey
import logging

logger = logging.getLogger(__name__)

class PromptRepository(BaseRepository[PromptTemplate]):
    """提示词模板Repository"""
    
    def get_model_class(self) -> type:
        return PromptTemplate
    
    @cache_result(key_prefix="active_templates", ttl=600, is_hot=True)
    def get_active_templates(self) -> List[PromptTemplate]:
        """获取所有活跃的模板"""
        try:
            results = self.db.query(PromptTemplate).filter(
                PromptTemplate.is_active == True
            ).order_by(desc(PromptTemplate.usage_count), PromptTemplate.name).all()
            
            logger.debug(f"查询活跃模板: {len(results)} 个")
            return results
        except Exception as e:
            logger.error(f"查询活跃模板失败: {e}")
            return []
    
    def get_by_template_id(self, template_id: str) -> Optional[PromptTemplate]:
        """根据模板ID获取模板"""
        cache_key = CacheKey.generate("template_by_id", template_id=template_id)
        
        cached_result = self.cache.get(cache_key)
        if cached_result:
            return cached_result
        
        try:
            result = self.db.query(PromptTemplate).filter(
                PromptTemplate.template_id == template_id
            ).first()
            
            if result:
                self.cache.set(cache_key, result, ttl=600, is_hot=True)
            
            return result
        except Exception as e:
            logger.error(f"根据模板ID查询失败: {e}")
            return None
    
    def increment_usage_count(self, template_id: str) -> bool:
        """增加模板使用次数"""
        try:
            template = self.get_by_template_id(template_id)
            if template:
                template.usage_count = (template.usage_count or 0) + 1
                self.db.commit()
                
                # 失效相关缓存
                self._invalidate_related_cache('update', template)
                return True
            return False
        except Exception as e:
            self.db.rollback()
            logger.error(f"更新使用次数失败: {e}")
            return False

# 注册Repository
from .base import repository_manager
repository_manager.register('prompt', PromptRepository)