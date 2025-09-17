"""
Repository基类
提供统一的数据访问接口和缓存集成
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, TypeVar, Generic
from sqlalchemy.orm import Session
from cache import get_cache_manager, cache_result, invalidate_cache
import logging

logger = logging.getLogger(__name__)

T = TypeVar('T')

class BaseRepository(ABC, Generic[T]):
    """Repository基类，提供通用的数据访问模式"""
    
    def __init__(self, db: Session):
        self.db = db
        self.cache = get_cache_manager()
        self.model_class = None  # 子类需要设置对应的模型类
        
    @abstractmethod
    def get_model_class(self) -> type:
        """获取对应的模型类"""
        pass
    
    def create(self, **kwargs) -> T:
        """
        创建新记录
        
        Args:
            **kwargs: 字段值
            
        Returns:
            T: 创建的模型实例
        """
        try:
            model_class = self.get_model_class()
            instance = model_class(**kwargs)
            
            self.db.add(instance)
            self.db.commit()
            self.db.refresh(instance)
            
            # 创建后失效相关缓存
            self._invalidate_related_cache('create', instance)
            
            logger.debug(f"创建记录成功: {model_class.__name__}")
            return instance
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"创建记录失败: {e}")
            raise
    
    def get_by_id(self, id: int) -> Optional[T]:
        """
        根据ID获取记录（带缓存）
        
        Args:
            id: 记录ID
            
        Returns:
            Optional[T]: 模型实例或None
        """
        cache_key = f"{self.get_model_class().__name__.lower()}:id:{id}"
        
        # 先查缓存
        cached_result = self.cache.get(cache_key)
        if cached_result:
            logger.debug(f"缓存命中: {cache_key}")
            return cached_result
        
        # 查询数据库
        try:
            result = self.db.query(self.get_model_class()).filter(
                self.get_model_class().id == id
            ).first()
            
            if result:
                # 存入缓存
                self.cache.set(cache_key, result, ttl=600, is_hot=True)
                logger.debug(f"查询结果已缓存: {cache_key}")
            
            return result
            
        except Exception as e:
            logger.error(f"根据ID查询失败: {e}")
            return None
    
    def update(self, id: int, **kwargs) -> Optional[T]:
        """
        更新记录
        
        Args:
            id: 记录ID
            **kwargs: 更新的字段值
            
        Returns:
            Optional[T]: 更新后的模型实例
        """
        try:
            instance = self.get_by_id(id)
            if not instance:
                return None
            
            # 更新字段
            for key, value in kwargs.items():
                if hasattr(instance, key):
                    setattr(instance, key, value)
            
            self.db.commit()
            self.db.refresh(instance)
            
            # 更新后失效相关缓存
            self._invalidate_related_cache('update', instance)
            
            logger.debug(f"更新记录成功: {self.get_model_class().__name__} ID={id}")
            return instance
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"更新记录失败: {e}")
            raise
    
    def delete(self, id: int) -> bool:
        """
        删除记录
        
        Args:
            id: 记录ID
            
        Returns:
            bool: 删除成功返回True
        """
        try:
            instance = self.get_by_id(id)
            if not instance:
                return False
            
            self.db.delete(instance)
            self.db.commit()
            
            # 删除后失效相关缓存
            self._invalidate_related_cache('delete', instance)
            
            logger.debug(f"删除记录成功: {self.get_model_class().__name__} ID={id}")
            return True
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"删除记录失败: {e}")
            return False
    
    def count(self) -> int:
        """
        获取记录总数（带缓存）
        
        Returns:
            int: 记录总数
        """
        cache_key = f"{self.get_model_class().__name__.lower()}:count"
        
        # 先查缓存
        cached_result = self.cache.get(cache_key)
        if cached_result is not None:
            return cached_result
        
        # 查询数据库
        try:
            count = self.db.query(self.get_model_class()).count()
            
            # 存入缓存（较短的TTL，因为总数变化较频繁）
            self.cache.set(cache_key, count, ttl=120)
            
            return count
            
        except Exception as e:
            logger.error(f"统计记录总数失败: {e}")
            return 0
    
    def exists(self, **filters) -> bool:
        """
        检查记录是否存在
        
        Args:
            **filters: 过滤条件
            
        Returns:
            bool: 存在返回True
        """
        try:
            query = self.db.query(self.get_model_class())
            
            # 添加过滤条件
            for key, value in filters.items():
                if hasattr(self.get_model_class(), key):
                    query = query.filter(getattr(self.get_model_class(), key) == value)
            
            return query.first() is not None
            
        except Exception as e:
            logger.error(f"检查记录存在性失败: {e}")
            return False
    
    def _invalidate_related_cache(self, operation: str, instance: T):
        """
        失效相关缓存
        
        Args:
            operation: 操作类型 (create, update, delete)
            instance: 模型实例
        """
        model_name = self.get_model_class().__name__.lower()
        
        # 失效通用缓存
        patterns_to_invalidate = [
            f"{model_name}:count",  # 总数统计
            f"{model_name}:list",   # 列表查询
            f"{model_name}:stats",  # 统计信息
        ]
        
        # 如果有ID，失效具体记录的缓存
        if hasattr(instance, 'id'):
            patterns_to_invalidate.append(f"{model_name}:id:{instance.id}")
        
        # 批量失效缓存
        for pattern in patterns_to_invalidate:
            self.cache.invalidate_pattern(pattern)
        
        logger.debug(f"{operation}操作后失效缓存: {patterns_to_invalidate}")
    
    def _build_cache_key(self, prefix: str, **params) -> str:
        """
        构建缓存键
        
        Args:
            prefix: 键前缀
            **params: 参数
            
        Returns:
            str: 缓存键
        """
        from cache.local_cache import CacheKey
        model_name = self.get_model_class().__name__.lower()
        return CacheKey.generate(f"{model_name}:{prefix}", **params)
    
    def clear_cache(self):
        """清除该模型相关的所有缓存"""
        model_name = self.get_model_class().__name__.lower()
        invalidated = self.cache.invalidate_pattern(model_name)
        logger.info(f"清除 {model_name} 相关缓存: {invalidated} 项")
        return invalidated

class RepositoryManager:
    """Repository管理器，提供统一的Repository访问"""
    
    def __init__(self):
        self._repositories = {}
    
    def register(self, name: str, repository_class: type):
        """注册Repository类"""
        self._repositories[name] = repository_class
        logger.debug(f"注册Repository: {name}")
    
    def get_repository(self, name: str, db: Session):
        """获取Repository实例"""
        if name not in self._repositories:
            raise ValueError(f"未注册的Repository: {name}")
        
        repository_class = self._repositories[name]
        return repository_class(db)
    
    def get_available_repositories(self) -> List[str]:
        """获取可用的Repository列表"""
        return list(self._repositories.keys())

# 全局Repository管理器
repository_manager = RepositoryManager()