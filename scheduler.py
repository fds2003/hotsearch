import asyncio
import schedule
import time
from datetime import datetime, timedelta
import logging
from typing import Callable
import threading
from scrapers import scrape_all_platforms
from classifier import HotSearchClassifier
from database import get_db, HotSearch
from sqlalchemy import and_
from config.collection_manager import collection_manager, CollectionMode
from ai_content_generator_v2 import ai_content_generator_v2

logger = logging.getLogger(__name__)

class HotSearchScheduler:
    def __init__(self):
        self.classifier = HotSearchClassifier()
        self.collection_manager = collection_manager
        self.is_running = False
        self.scheduler_thread = None
        self.ai_generator = ai_content_generator_v2
    
    async def scrape_and_save_job(self, force_manual: bool = False):
        """智能抓取任务（支持自动和手动模式）"""
        try:
            # 检查采集模式
            collection_mode = self.collection_manager.get_collection_mode()
            if not force_manual and collection_mode == CollectionMode.MANUAL:
                logger.info("当前为手动模式，跳过自动抓取")
                return
            
            # 获取启用的平台
            enabled_platforms = self.collection_manager.get_enabled_platforms()
            if not enabled_platforms:
                logger.warning("没有启用任何平台，跳过抓取")
                return
            
            logger.info(f"开始{'手动' if force_manual else '自动'}抓取任务，目标平台: {enabled_platforms}")
            
            # 抓取数据
            platform_results = await scrape_all_platforms(enabled_platforms)
            
            if not platform_results:
                logger.warning("未获取到任何热搜数据")
                self.collection_manager.update_collection_stats('all', False, 0)
                return
            
            # 将平台结果转换为扁平的热搜列表
            hot_searches = []
            for platform, searches in platform_results.items():
                hot_searches.extend(searches)
            
            if not hot_searches:
                logger.warning("未获取到任何热搜数据")
                self.collection_manager.update_collection_stats('all', False, 0)
                return
            
            # 分类处理
            classified_searches = self.classifier.batch_classify(hot_searches)
            
            # 保存到数据库
            saved_count = await self._save_to_database(classified_searches)
            
            # 自动生成内容
            if self.collection_manager.is_content_generation_enabled() and saved_count > 0:
                await self._generate_content_for_new_items(classified_searches)
            
            # 更新统计
            self.collection_manager.update_collection_stats('all', True, saved_count)
            logger.info(f"{'手动' if force_manual else '自动'}抓取完成，保存了 {saved_count} 条新数据")
                
        except Exception as e:
            logger.error(f"抓取任务失败: {e}")
            self.collection_manager.update_collection_stats('all', False, 0)
    
    def schedule_jobs(self):
        """动态配置定时任务"""
        # 清除现有任务
        schedule.clear()
        
        # 检查是否启用自动采集
        if not self.collection_manager.is_auto_collection_enabled():
            logger.info("自动采集已禁用，仅配置清理任务")
            # 只配置清理任务
            if self.collection_manager.is_auto_cleanup_enabled():
                cleanup_time = self.collection_manager.get_cleanup_time()
                schedule.every().day.at(cleanup_time).do(self.run_async_job, self.cleanup_old_data)
            return
        
        # 动态获取采集间隔
        intervals = self.collection_manager.get_auto_collection_intervals()
        
        # 快速采集任务（高频）
        if intervals.get('quick_scrape', 0) > 0:
            schedule.every(intervals['quick_scrape']).minutes.do(
                self.run_async_job, self.scrape_and_save_job
            )
            
        # 完整采集任务（中频）
        if intervals.get('full_scrape', 0) > 0:
            schedule.every(intervals['full_scrape']).minutes.do(
                self.run_async_job, lambda: self.scrape_and_save_job()
            )
            
        # 深度采集任务（低频）
        if intervals.get('deep_scrape', 0) > 0:
            schedule.every(intervals['deep_scrape']).minutes.do(
                self.run_async_job, lambda: self.deep_scrape_job()
            )
        
        # 数据清理任务
        if self.collection_manager.is_auto_cleanup_enabled():
            cleanup_time = self.collection_manager.get_cleanup_time()
            schedule.every().day.at(cleanup_time).do(self.run_async_job, self.cleanup_old_data)
        
        logger.info(f"定时任务已配置 - 快速:{intervals.get('quick_scrape')}分钟, 完整:{intervals.get('full_scrape')}分钟, 深度:{intervals.get('deep_scrape')}分钟")
    
    def run_async_job(self, job_func: Callable):
        """运行异步任务"""
        try:
            # 在新的事件循环中运行异步任务
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(job_func())
            loop.close()
        except Exception as e:
            logger.error(f"异步任务执行失败: {e}")
    
    async def cleanup_old_data(self):
        """智能清理旧数据"""
        try:
            logger.info("开始清理旧数据...")
            
            # 从配置获取保留天数
            retention_days = self.collection_manager.get_retention_days()
            cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
            
            db = next(get_db())
            try:
                # 先查询要删除的数据数量
                to_delete_count = db.query(HotSearch).filter(
                    HotSearch.created_at < cutoff_date
                ).count()
                
                if to_delete_count > 0:
                    deleted_count = db.query(HotSearch).filter(
                        HotSearch.created_at < cutoff_date
                    ).delete()
                    
                    db.commit()
                    logger.info(f"清理完成，删除了 {deleted_count} 条超过 {retention_days} 天的数据")
                else:
                    logger.info("没有需要清理的旧数据")
                
            except Exception as e:
                db.rollback()
                logger.error(f"清理数据失败: {e}")
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"清理任务失败: {e}")
    
    async def _save_to_database(self, classified_searches: list) -> int:
        """保存数据到数据库"""
        db = next(get_db())
        try:
            saved_count = 0
            for hs_data in classified_searches:
                # 检查是否已存在相同的数据
                existing = db.query(HotSearch).filter(
                    and_(
                        HotSearch.platform == hs_data['platform'],
                        HotSearch.title == hs_data['title'],
                        HotSearch.created_at >= datetime.utcnow() - timedelta(hours=2)
                    )
                ).first()
                
                if not existing:
                    hot_search = HotSearch(**hs_data)
                    db.add(hot_search)
                    saved_count += 1
            
            db.commit()
            return saved_count
            
        except Exception as e:
            db.rollback()
            logger.error(f"保存数据失败: {e}")
            return 0
        finally:
            db.close()
    
    async def _generate_content_for_new_items(self, classified_searches: list):
        """为新数据生成AI内容"""
        try:
            content_config = self.collection_manager.get_content_generation_config()
            batch_size = content_config.get('batch_size', 20)
            
            # 过滤符合条件的数据
            filtered_searches = []
            filters = content_config.get('filters', {})
            
            for item in classified_searches[:batch_size]:
                # 检查平台过滤
                include_platforms = filters.get('include_platforms', [])
                if include_platforms and item.get('platform') not in include_platforms:
                    continue
                
                # 检查分类过滤
                exclude_categories = filters.get('exclude_categories', [])
                if item.get('category') in exclude_categories:
                    continue
                
                # 检查热度值过滤
                min_heat = filters.get('min_heat_value', 0)
                heat_value = item.get('heat_value', 0)
                if isinstance(heat_value, str):
                    # 提取数字
                    import re
                    heat_numbers = re.findall(r'\d+', str(heat_value))
                    if heat_numbers:
                        heat_value = int(heat_numbers[0])
                    else:
                        heat_value = 0
                
                if heat_value >= min_heat:
                    filtered_searches.append(item)
            
            if filtered_searches:
                logger.info(f"开始为 {len(filtered_searches)} 个热搜生成AI内容")
                await self.ai_generator.batch_generate_content(filtered_searches)
                
        except Exception as e:
            logger.error(f"生成AI内容失败: {e}")
    
    async def deep_scrape_job(self):
        """深度采集任务（包含内容增强和质量检查）"""
        try:
            logger.info("开始深度采集任务...")
            
            # 执行标准采集
            await self.scrape_and_save_job()
            
            # 执行数据清理
            if self.collection_manager.is_auto_cleanup_enabled():
                await self.cleanup_old_data()
            
            # 生成采集报告
            stats = self.collection_manager.get_stats()
            logger.info(f"深度采集完成 - 总采集: {stats['total_collections']}, 成功率: {stats['success_rate']}%")
            
        except Exception as e:
            logger.error(f"深度采集任务失败: {e}")
    
    def start(self):
        """启动调度器"""
        if self.is_running:
            logger.warning("调度器已在运行")
            return
        
        self.is_running = True
        self.schedule_jobs()
        
        def run_scheduler():
            logger.info("调度器启动")
            while self.is_running:
                schedule.run_pending()
                time.sleep(1)
            logger.info("调度器停止")
        
        self.scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
        self.scheduler_thread.start()
    
    def stop(self):
        """停止调度器"""
        self.is_running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)
        logger.info("调度器已停止")

# 全局调度器实例
scheduler_instance = HotSearchScheduler()

def start_scheduler():
    """启动全局调度器"""
    scheduler_instance.start()

def reload_scheduler_config():
    """重新加载调度器配置"""
    collection_manager.load_config()
    scheduler_instance.schedule_jobs()
    logger.info("调度器配置已重新加载")

def get_scheduler_status():
    """获取调度器状态"""
    return {
        'is_running': scheduler_instance.is_running,
        'collection_mode': collection_manager.get_collection_mode().value,
        'auto_collection_enabled': collection_manager.is_auto_collection_enabled(),
        'enabled_platforms': collection_manager.get_enabled_platforms(),
        'current_interval': collection_manager.get_current_interval(),
        'stats': collection_manager.get_stats(),
        'scheduled_jobs': len(schedule.jobs)
    }

def stop_scheduler():
    """停止全局调度器"""
    scheduler_instance.stop()

async def run_immediate_scrape():
    """立即执行一次抓取"""
    await scheduler_instance.scrape_and_save_job(force_manual=True)

async def run_manual_scrape(platforms: list = None):
    """手动执行指定平台的抓取"""
    if platforms:
        # 临时设置平台配置
        original_config = {}
        for platform in collection_manager.get_enabled_platforms():
            original_config[platform] = collection_manager.get_platform_config(platform).enabled
            config = collection_manager.get_platform_config(platform)
            config.enabled = platform in platforms
            collection_manager.update_platform_config(platform, config)
    
    try:
        await scheduler_instance.scrape_and_save_job(force_manual=True)
    finally:
        # 恢复原始配置
        if platforms:
            for platform, enabled in original_config.items():
                config = collection_manager.get_platform_config(platform)
                config.enabled = enabled
                collection_manager.update_platform_config(platform, config)

if __name__ == "__main__":
    # 测试调度器
    import sys
    import signal
    
    def signal_handler(sig, frame):
        print('\n正在停止调度器...')
        stop_scheduler()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    print("启动热搜抓取调度器...")
    start_scheduler()
    
    # 立即执行一次抓取
    asyncio.run(run_immediate_scrape())
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass