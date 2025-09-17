"""
热搜数据Repository
提供热搜数据的专业化访问接口，集成缓存和查询优化
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import desc, func, and_, or_
from dataclasses import dataclass

from .base import BaseRepository
from database import HotSearch, query_optimizer
from cache import cache_result, CacheKey
import logging

logger = logging.getLogger(__name__)

@dataclass
class SearchFilters:
    """搜索过滤条件"""
    platform: Optional[str] = None
    category: Optional[str] = None
    time_range_hours: Optional[int] = None
    keyword: Optional[str] = None
    min_rank: Optional[int] = None
    max_rank: Optional[int] = None

@dataclass
class PaginationParams:
    """分页参数"""
    offset: int = 0
    limit: int = 50

class HotSearchRepository(BaseRepository[HotSearch]):
    """热搜数据Repository"""
    
    def get_model_class(self) -> type:
        return HotSearch
    
    def get_hot_searches(
        self, 
        filters: SearchFilters = None, 
        pagination: PaginationParams = None
    ) -> List[HotSearch]:
        """
        获取热搜数据（优化版本，带缓存）
        
        Args:
            filters: 搜索过滤条件
            pagination: 分页参数
            
        Returns:
            List[HotSearch]: 热搜数据列表
        """
        if filters is None:
            filters = SearchFilters()
        if pagination is None:
            pagination = PaginationParams()
        
        try:
            # 使用优化的查询方法
            results = query_optimizer.get_hot_searches_optimized(
                db=self.db,
                platform=filters.platform,
                limit=pagination.limit,
                offset=pagination.offset,
                hours=filters.time_range_hours
            )
            
            logger.debug(f"查询热搜数据: {len(results)} 条")
            return results
            
        except Exception as e:
            logger.error(f"查询热搜数据失败: {e}")
            return []
    
    def get_trending_keywords(self, hours: int = 24, limit: int = 20) -> List[Dict[str, Any]]:
        """
        获取趋势关键词（优化版本，带缓存）
        
        Args:
            hours: 时间范围（小时）
            limit: 返回数量限制
            
        Returns:
            List[Dict]: 关键词统计列表
        """
        try:
            # 使用优化的关键词统计查询
            results = query_optimizer.get_trending_keywords_optimized(
                db=self.db, 
                hours=hours, 
                limit=limit
            )
            
            # 转换为字典格式
            keyword_stats = []
            for row in results:
                if hasattr(row, 'keyword'):
                    # 查询结果是Row对象
                    keyword_stats.append({
                        'keyword': row.keyword,
                        'count': getattr(row, 'count', 1),
                        'platform_count': getattr(row, 'platform_count', 1)
                    })
                else:
                    # 降级查询的结果处理
                    keywords_str = row.keywords if hasattr(row, 'keywords') else str(row)
                    if keywords_str:
                        for keyword in keywords_str.split(','):
                            keyword = keyword.strip()
                            if len(keyword) > 1:
                                keyword_stats.append({
                                    'keyword': keyword,
                                    'count': 1,
                                    'platform_count': 1
                                })
            
            logger.debug(f"查询趋势关键词: {len(keyword_stats)} 个")
            return keyword_stats[:limit]
            
        except Exception as e:
            logger.error(f"查询趋势关键词失败: {e}")
            return []
    
    def get_platform_stats(self, hours: int = 24) -> List[Dict[str, Any]]:
        """
        获取平台统计信息（带缓存）
        
        Args:
            hours: 时间范围（小时）
            
        Returns:
            List[Dict]: 平台统计信息
        """
        try:
            # 使用优化的平台统计查询
            results = query_optimizer.get_platform_stats_optimized(
                db=self.db, 
                hours=hours
            )
            
            platform_stats = []
            for row in results:
                platform_stats.append({
                    'platform': row.platform,
                    'count': row.count,
                    'last_update': row.last_update.isoformat() if row.last_update else None,
                    'avg_heat': float(row.avg_heat) if row.avg_heat else 0.0
                })
            
            logger.debug(f"查询平台统计: {len(platform_stats)} 个平台")
            return platform_stats
            
        except Exception as e:
            logger.error(f"查询平台统计失败: {e}")
            return []
    
    def search_by_keyword(self, keyword: str, limit: int = 20) -> List[HotSearch]:
        """
        根据关键词搜索热搜（带缓存）
        
        Args:
            keyword: 搜索关键词
            limit: 返回数量限制
            
        Returns:
            List[HotSearch]: 匹配的热搜列表
        """
        cache_key = CacheKey.generate("search_keyword", keyword=keyword, limit=limit)
        
        # 先查缓存
        cached_result = self.cache.get(cache_key)
        if cached_result:
            return cached_result
        
        try:
            # 构建搜索查询
            query = self.db.query(HotSearch).filter(
                or_(
                    HotSearch.title.contains(keyword),
                    HotSearch.description.contains(keyword),
                    HotSearch.keywords.contains(keyword)
                )
            ).order_by(desc(HotSearch.created_at), HotSearch.rank).limit(limit)
            
            results = query.all()
            
            # 存入缓存
            self.cache.set(cache_key, results, ttl=180)  # 较短的TTL
            
            logger.debug(f"关键词搜索 '{keyword}': {len(results)} 条结果")
            return results
            
        except Exception as e:
            logger.error(f"关键词搜索失败: {e}")
            return []
    
    def get_recent_hot_searches(self, platform: str = None, hours: int = 24) -> List[HotSearch]:
        """
        获取最近的热搜数据
        
        Args:
            platform: 平台过滤
            hours: 时间范围（小时）
            
        Returns:
            List[HotSearch]: 最近的热搜列表
        """
        cache_key = CacheKey.generate("recent_hot_searches", platform=platform, hours=hours)
        
        # 先查缓存
        cached_result = self.cache.get(cache_key)
        if cached_result:
            return cached_result
        
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            query = self.db.query(HotSearch).filter(
                HotSearch.created_at >= cutoff_time
            )
            
            if platform:
                query = query.filter(HotSearch.platform == platform)
            
            results = query.order_by(desc(HotSearch.created_at)).all()
            
            # 存入缓存
            self.cache.set(cache_key, results, ttl=120, is_hot=True)
            
            logger.debug(f"查询最近热搜: {len(results)} 条")
            return results
            
        except Exception as e:
            logger.error(f"查询最近热搜失败: {e}")
            return []
    
    def get_top_categories(self, limit: int = 10, hours: int = 24) -> List[Dict[str, Any]]:
        """
        获取热门分类统计
        
        Args:
            limit: 返回数量限制
            hours: 时间范围（小时）
            
        Returns:
            List[Dict]: 分类统计列表
        """
        cache_key = CacheKey.generate("top_categories", limit=limit, hours=hours)
        
        # 先查缓存
        cached_result = self.cache.get(cache_key)
        if cached_result:
            return cached_result
        
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            results = self.db.query(
                HotSearch.category,
                func.count(HotSearch.id).label('count'),
                func.avg(HotSearch.rank).label('avg_rank')
            ).filter(
                HotSearch.created_at >= cutoff_time,
                HotSearch.category.isnot(None),
                HotSearch.category != ''
            ).group_by(
                HotSearch.category
            ).order_by(
                desc('count')
            ).limit(limit).all()
            
            category_stats = []
            for row in results:
                category_stats.append({
                    'category': row.category,
                    'count': row.count,
                    'avg_rank': round(float(row.avg_rank), 2) if row.avg_rank else 0
                })
            
            # 存入缓存
            self.cache.set(cache_key, category_stats, ttl=300)
            
            logger.debug(f"查询热门分类: {len(category_stats)} 个")
            return category_stats
            
        except Exception as e:
            logger.error(f"查询热门分类失败: {e}")
            return []
    
    def batch_create(self, hot_searches_data: List[Dict[str, Any]]) -> int:
        """
        批量创建热搜记录
        
        Args:
            hot_searches_data: 热搜数据列表
            
        Returns:
            int: 成功创建的记录数
        """
        if not hot_searches_data:
            return 0
        
        try:
            # 批量创建模型实例
            instances = []
            for data in hot_searches_data:
                instance = HotSearch(**data)
                instances.append(instance)
            
            # 批量插入
            self.db.add_all(instances)
            self.db.commit()
            
            # 批量操作后失效相关缓存
            self.clear_cache()
            
            logger.info(f"批量创建热搜记录成功: {len(instances)} 条")
            return len(instances)
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"批量创建热搜记录失败: {e}")
            return 0
    
    def cleanup_old_data(self, days: int = 30) -> int:
        """
        清理旧数据
        
        Args:
            days: 保留天数
            
        Returns:
            int: 删除的记录数
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(days=days)
            
            # 计算要删除的记录数
            delete_count = self.db.query(HotSearch).filter(
                HotSearch.created_at < cutoff_time
            ).count()
            
            if delete_count == 0:
                return 0
            
            # 执行删除
            deleted = self.db.query(HotSearch).filter(
                HotSearch.created_at < cutoff_time
            ).delete()
            
            self.db.commit()
            
            # 清理后失效缓存
            self.clear_cache()
            
            logger.info(f"清理旧数据完成: 删除 {deleted} 条记录")
            return deleted
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"清理旧数据失败: {e}")
            return 0
    
    def get_statistics_summary(self) -> Dict[str, Any]:
        """
        获取统计摘要信息（带缓存）
        
        Returns:
            Dict[str, Any]: 统计摘要
        """
        cache_key = "hot_searches:statistics_summary"
        
        # 先查缓存
        cached_result = self.cache.get(cache_key)
        if cached_result:
            return cached_result
        
        try:
            # 总记录数
            total_count = self.count()
            
            # 平台数量
            platforms_count = self.db.query(HotSearch.platform).distinct().count()
            
            # 最新数据时间
            latest_record = self.db.query(func.max(HotSearch.created_at)).scalar()
            
            # 今天的数据量
            today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            today_count = self.db.query(HotSearch).filter(
                HotSearch.created_at >= today_start
            ).count()
            
            summary = {
                'total_records': total_count,
                'platforms_count': platforms_count,
                'today_records': today_count,
                'latest_update': latest_record.isoformat() if latest_record else None,
                'data_freshness_hours': None
            }
            
            # 计算数据新鲜度
            if latest_record:
                hours_diff = (datetime.utcnow() - latest_record).total_seconds() / 3600
                summary['data_freshness_hours'] = round(hours_diff, 2)
            
            # 存入缓存
            self.cache.set(cache_key, summary, ttl=300)
            
            logger.debug("获取统计摘要完成")
            return summary
            
        except Exception as e:
            logger.error(f"获取统计摘要失败: {e}")
            return {
                'total_records': 0,
                'platforms_count': 0,
                'today_records': 0,
                'latest_update': None,
                'data_freshness_hours': None
            }

# 注册Repository
from .base import repository_manager
repository_manager.register('hot_search', HotSearchRepository)