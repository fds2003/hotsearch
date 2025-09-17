#!/usr/bin/env python3
"""
热搜爬虫系统优化成果测试脚本

测试内容：
1. 新爬虫架构功能
2. 数据库优化效果
3. 缓存系统性能
4. Repository模式集成
"""

import asyncio
import time
import logging
import sys
from typing import Dict, Any

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def test_scraper_architecture():
    """测试新的爬虫架构"""
    logger.info("🕷️ 测试爬虫架构优化...")
    
    try:
        from scrapers import create_scraper, get_available_platforms
        from scrapers.weibo import WeiboScraper
        
        # 测试工厂模式
        platforms = get_available_platforms()
        logger.info(f"可用平台: {platforms}")
        
        # 测试微博爬虫
        weibo_scraper = create_scraper('weibo')
        logger.info(f"创建微博爬虫成功: {type(weibo_scraper).__name__}")
        
        # 测试抓取功能
        async with weibo_scraper:
            start_time = time.time()
            results = await weibo_scraper.scrape()
            duration = time.time() - start_time
            
            logger.info(f"微博数据抓取完成: {len(results)} 条数据，耗时 {duration:.2f}s")
            
            # 显示前3条数据
            for i, item in enumerate(results[:3], 1):
                logger.info(f"  {i}. {item.title} (排名: {item.rank})")
            
            # 获取性能统计
            stats = weibo_scraper.get_stats()
            logger.info(f"爬虫性能统计: 成功率={stats['success_rate']:.2%}, 平均响应时间={stats['average_response_time']:.2f}s")
        
        return True
        
    except Exception as e:
        logger.error(f"爬虫架构测试失败: {e}")
        return False

def test_database_optimization():
    """测试数据库优化效果"""
    logger.info("🗄️ 测试数据库优化...")
    
    try:
        from database import db_manager, db_health_check, query_optimizer, SessionLocal
        
        # 测试数据库连接
        is_connected, msg = db_health_check.check_connection()
        logger.info(f"数据库连接状态: {msg}")
        
        if not is_connected:
            return False
        
        # 测试表结构检查
        tables_ok, tables_msg = db_health_check.check_tables()
        logger.info(f"数据库表检查: {tables_msg}")
        
        # 获取数据库统计
        stats = db_health_check.get_database_stats()
        logger.info(f"数据库统计: {stats}")
        
        # 测试优化查询
        db = SessionLocal()
        try:
            start_time = time.time()
            results = query_optimizer.get_hot_searches_optimized(db, limit=10)
            query_time = time.time() - start_time
            
            logger.info(f"优化查询测试: {len(results)} 条记录，查询时间 {query_time*1000:.1f}ms")
            
            # 测试关键词统计查询
            start_time = time.time()
            keywords = query_optimizer.get_trending_keywords_optimized(db, limit=5)
            keyword_query_time = time.time() - start_time
            
            logger.info(f"关键词统计查询: {len(keywords)} 个关键词，查询时间 {keyword_query_time*1000:.1f}ms")
            
        finally:
            db.close()
        
        return True
        
    except Exception as e:
        logger.error(f"数据库优化测试失败: {e}")
        return False

def test_cache_system():
    """测试缓存系统性能"""
    logger.info("💾 测试缓存系统...")
    
    try:
        from cache import get_cache_manager, CacheKey
        from cache.decorators import cache_result, get_cache_stats
        
        cache = get_cache_manager()
        
        # 测试基础缓存操作
        test_data = {'message': 'Hello Cache!', 'timestamp': time.time()}
        cache_key = CacheKey.generate('test', action='basic')
        
        # 写入缓存
        cache.set(cache_key, test_data, ttl=60, is_hot=True)
        logger.info("缓存写入测试: ✓")
        
        # 读取缓存
        cached_data = cache.get(cache_key)
        if cached_data and cached_data['message'] == test_data['message']:
            logger.info("缓存读取测试: ✓")
        else:
            logger.warning("缓存读取测试: ✗")
        
        # 测试缓存装饰器
        @cache_result(key_prefix="test_func", ttl=30, is_hot=True)
        def test_function(param1, param2=None):
            """测试函数"""
            time.sleep(0.1)  # 模拟耗时操作
            return f"Result: {param1}-{param2}"
        
        # 第一次调用（缓存未命中）
        start_time = time.time()
        result1 = test_function("hello", param2="world")
        first_call_time = time.time() - start_time
        
        # 第二次调用（缓存命中）
        start_time = time.time()
        result2 = test_function("hello", param2="world")
        second_call_time = time.time() - start_time
        
        logger.info(f"装饰器测试: 第一次调用 {first_call_time*1000:.1f}ms，第二次调用 {second_call_time*1000:.1f}ms")
        logger.info(f"缓存加速效果: {first_call_time/second_call_time:.1f}x")
        
        # 获取缓存统计
        stats = cache.get_stats()
        logger.info(f"缓存统计: 命中率={stats['hit_rate']:.1f}%, 总请求={stats['total_requests']}")
        
        return True
        
    except Exception as e:
        logger.error(f"缓存系统测试失败: {e}")
        return False

def test_repository_pattern():
    """测试Repository模式"""
    logger.info("🏛️ 测试Repository模式...")
    
    try:
        from repositories import HotSearchRepository, PromptRepository
        from repositories.hot_search_repository import SearchFilters, PaginationParams
        from database import SessionLocal
        
        db = SessionLocal()
        
        try:
            # 测试热搜Repository
            hot_search_repo = HotSearchRepository(db)
            
            # 测试统计摘要
            start_time = time.time()
            summary = hot_search_repo.get_statistics_summary()
            summary_time = time.time() - start_time
            
            logger.info(f"统计摘要查询: {summary_time*1000:.1f}ms")
            logger.info(f"  总记录数: {summary.get('total_records', 0)}")
            logger.info(f"  平台数量: {summary.get('platforms_count', 0)}")
            logger.info(f"  今日数据: {summary.get('today_records', 0)}")
            
            # 测试带过滤的查询
            filters = SearchFilters(platform='weibo', time_range_hours=24)
            pagination = PaginationParams(limit=5)
            
            start_time = time.time()
            results = hot_search_repo.get_hot_searches(filters, pagination)
            query_time = time.time() - start_time
            
            logger.info(f"Repository查询测试: {len(results)} 条记录，查询时间 {query_time*1000:.1f}ms")
            
            # 测试缓存效果（第二次查询）
            start_time = time.time()
            cached_results = hot_search_repo.get_hot_searches(filters, pagination)
            cached_query_time = time.time() - start_time
            
            logger.info(f"Repository缓存测试: 第二次查询时间 {cached_query_time*1000:.1f}ms")
            if query_time > 0:
                logger.info(f"缓存加速效果: {query_time/cached_query_time:.1f}x")
            
            # 测试关键词统计
            keywords = hot_search_repo.get_trending_keywords(hours=24, limit=5)
            logger.info(f"关键词统计: {len(keywords)} 个关键词")
            for i, kw in enumerate(keywords[:3], 1):
                logger.info(f"  {i}. {kw.get('keyword', 'N/A')} (出现{kw.get('count', 0)}次)")
            
            return True
            
        finally:
            db.close()
        
    except Exception as e:
        logger.error(f"Repository模式测试失败: {e}")
        return False

def test_performance_comparison():
    """测试性能对比"""
    logger.info("⚡ 性能对比测试...")
    
    try:
        from database import SessionLocal
        from repositories import HotSearchRepository
        
        db = SessionLocal()
        repo = HotSearchRepository(db)
        
        # 测试多次查询的平均性能
        query_times = []
        cache_times = []
        
        for i in range(5):
            # 清除缓存确保测试准确性
            repo.clear_cache()
            
            # 数据库查询时间
            start_time = time.time()
            results = repo.get_hot_searches()
            query_time = time.time() - start_time
            query_times.append(query_time)
            
            # 缓存查询时间
            start_time = time.time()
            cached_results = repo.get_hot_searches()
            cache_time = time.time() - start_time
            cache_times.append(cache_time)
        
        avg_query_time = sum(query_times) / len(query_times)
        avg_cache_time = sum(cache_times) / len(cache_times)
        
        logger.info(f"性能测试结果:")
        logger.info(f"  数据库查询平均时间: {avg_query_time*1000:.1f}ms")
        logger.info(f"  缓存查询平均时间: {avg_cache_time*1000:.1f}ms")
        logger.info(f"  性能提升: {avg_query_time/avg_cache_time:.1f}x")
        
        db.close()
        return True
        
    except Exception as e:
        logger.error(f"性能对比测试失败: {e}")
        return False

async def run_all_tests() -> Dict[str, bool]:
    """运行所有测试"""
    logger.info("🚀 开始热搜爬虫系统优化成果测试\n")
    
    test_results = {}
    
    # 执行各项测试
    tests = [
        ("爬虫架构优化", test_scraper_architecture()),
        ("数据库优化", lambda: test_database_optimization()),
        ("缓存系统", lambda: test_cache_system()),
        ("Repository模式", lambda: test_repository_pattern()),
        ("性能对比", lambda: test_performance_comparison())
    ]
    
    for test_name, test_func in tests:
        logger.info(f"\n{'='*50}")
        logger.info(f"测试项目: {test_name}")
        logger.info(f"{'='*50}")
        
        try:
            if asyncio.iscoroutine(test_func):
                result = await test_func
            else:
                result = test_func()
            
            test_results[test_name] = result
            status = "✅ 通过" if result else "❌ 失败"
            logger.info(f"{test_name}: {status}")
            
        except Exception as e:
            test_results[test_name] = False
            logger.error(f"{test_name}: ❌ 异常 - {e}")
    
    return test_results

def print_summary(test_results: Dict[str, bool]):
    """打印测试总结"""
    logger.info(f"\n{'='*60}")
    logger.info("🎯 测试总结")
    logger.info(f"{'='*60}")
    
    passed = sum(1 for result in test_results.values() if result)
    total = len(test_results)
    
    logger.info(f"总测试项: {total}")
    logger.info(f"通过: {passed}")
    logger.info(f"失败: {total - passed}")
    logger.info(f"成功率: {passed/total:.1%}")
    
    logger.info("\n详细结果:")
    for test_name, result in test_results.items():
        status = "✅" if result else "❌"
        logger.info(f"  {status} {test_name}")
    
    if passed == total:
        logger.info("\n🎉 所有测试通过！系统优化成功！")
    else:
        logger.warning(f"\n⚠️ 有 {total - passed} 个测试失败，请检查相关功能")

async def main():
    """主函数"""
    try:
        # 运行所有测试
        test_results = await run_all_tests()
        
        # 打印总结
        print_summary(test_results)
        
        # 根据测试结果设置退出码
        failed_count = sum(1 for result in test_results.values() if not result)
        sys.exit(failed_count)
        
    except KeyboardInterrupt:
        logger.info("\n测试被用户中断")
        sys.exit(1)
    except Exception as e:
        logger.error(f"测试过程中发生异常: {e}")
        sys.exit(1)

if __name__ == "__main__":
    # 添加必要的依赖检查
    try:
        import cachetools
        logger.info("✓ cachetools 依赖检查通过")
    except ImportError:
        logger.error("❌ 缺少 cachetools 依赖，请运行: pip install cachetools")
        sys.exit(1)
    
    # 运行测试
    asyncio.run(main())