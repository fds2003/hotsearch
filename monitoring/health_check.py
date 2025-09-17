"""
系统健康检查模块
提供数据库、缓存、内存、磁盘等关键组件的健康检查
"""

import time
import psutil
import asyncio
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class ComponentStatus(Enum):
    """组件状态枚举"""
    HEALTHY = "healthy"
    DEGRADED = "degraded" 
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class HealthStatus:
    """健康状态数据类"""
    status: ComponentStatus
    message: str
    details: Dict[str, Any] = None
    timestamp: float = None
    response_time_ms: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()
        if self.details is None:
            self.details = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = asdict(self)
        result['status'] = self.status.value
        return result


class DatabaseHealthCheck:
    """数据库健康检查"""
    
    def __init__(self, db_session_factory):
        self.db_session_factory = db_session_factory
    
    async def check(self) -> HealthStatus:
        """检查数据库健康状态"""
        start_time = time.time()
        
        try:
            db = self.db_session_factory()
            
            try:
                # 执行简单查询测试连接
                result = db.execute("SELECT 1").scalar()
                response_time = (time.time() - start_time) * 1000
                
                if response_time > 1000:  # 超过1秒认为性能下降
                    return HealthStatus(
                        status=ComponentStatus.DEGRADED,
                        message=f"数据库响应缓慢: {response_time:.1f}ms",
                        details={
                            "response_time_ms": response_time,
                            "query_result": result
                        },
                        response_time_ms=response_time
                    )
                
                return HealthStatus(
                    status=ComponentStatus.HEALTHY,
                    message="数据库连接正常",
                    details={
                        "response_time_ms": response_time,
                        "query_result": result
                    },
                    response_time_ms=response_time
                )
                
            finally:
                db.close()
                
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            logger.error(f"数据库健康检查失败: {e}")
            
            return HealthStatus(
                status=ComponentStatus.UNHEALTHY,
                message=f"数据库连接失败: {str(e)}",
                details={
                    "error": str(e),
                    "error_type": type(e).__name__
                },
                response_time_ms=response_time
            )


class CacheHealthCheck:
    """缓存健康检查"""
    
    def __init__(self, cache_manager):
        self.cache_manager = cache_manager
    
    async def check(self) -> HealthStatus:
        """检查缓存健康状态"""
        start_time = time.time()
        
        try:
            # 测试缓存读写
            test_key = f"health_check_{int(time.time())}"
            test_value = "health_check_value"
            
            # 写入测试
            self.cache_manager.set(test_key, test_value, ttl=60)
            
            # 读取测试
            retrieved_value = self.cache_manager.get(test_key)
            
            # 清理测试数据
            self.cache_manager.invalidate(test_key)
            
            response_time = (time.time() - start_time) * 1000
            
            if retrieved_value == test_value:
                # 获取缓存统计
                stats = self.cache_manager.get_stats()
                hit_rate = stats.get('hit_rate', 0)
                
                if hit_rate < 30:  # 命中率低于30%认为性能下降
                    status = ComponentStatus.DEGRADED
                    message = f"缓存命中率偏低: {hit_rate:.1f}%"
                else:
                    status = ComponentStatus.HEALTHY
                    message = "缓存系统正常"
                
                return HealthStatus(
                    status=status,
                    message=message,
                    details={
                        "response_time_ms": response_time,
                        "hit_rate": hit_rate,
                        "cache_stats": stats
                    },
                    response_time_ms=response_time
                )
            else:
                return HealthStatus(
                    status=ComponentStatus.UNHEALTHY,
                    message="缓存读写测试失败",
                    details={
                        "expected": test_value,
                        "actual": retrieved_value
                    },
                    response_time_ms=response_time
                )
                
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            logger.error(f"缓存健康检查失败: {e}")
            
            return HealthStatus(
                status=ComponentStatus.UNHEALTHY,
                message=f"缓存系统错误: {str(e)}",
                details={
                    "error": str(e),
                    "error_type": type(e).__name__
                },
                response_time_ms=response_time
            )


class SystemResourcesHealthCheck:
    """系统资源健康检查"""
    
    def __init__(self, 
                 memory_threshold: float = 85.0,
                 disk_threshold: float = 90.0,
                 cpu_threshold: float = 80.0):
        self.memory_threshold = memory_threshold
        self.disk_threshold = disk_threshold
        self.cpu_threshold = cpu_threshold
    
    async def check(self) -> HealthStatus:
        """检查系统资源"""
        start_time = time.time()
        
        try:
            # 获取系统资源信息
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            cpu_percent = psutil.cpu_percent(interval=1)
            
            response_time = (time.time() - start_time) * 1000
            
            # 检查资源使用率
            issues = []
            status = ComponentStatus.HEALTHY
            
            if memory.percent > self.memory_threshold:
                issues.append(f"内存使用率过高: {memory.percent:.1f}%")
                status = ComponentStatus.UNHEALTHY
            elif memory.percent > self.memory_threshold * 0.8:
                issues.append(f"内存使用率偏高: {memory.percent:.1f}%")
                if status == ComponentStatus.HEALTHY:
                    status = ComponentStatus.DEGRADED
            
            if disk.percent > self.disk_threshold:
                issues.append(f"磁盘使用率过高: {disk.percent:.1f}%")
                status = ComponentStatus.UNHEALTHY
            elif disk.percent > self.disk_threshold * 0.8:
                issues.append(f"磁盘使用率偏高: {disk.percent:.1f}%")
                if status == ComponentStatus.HEALTHY:
                    status = ComponentStatus.DEGRADED
            
            if cpu_percent > self.cpu_threshold:
                issues.append(f"CPU使用率过高: {cpu_percent:.1f}%")
                status = ComponentStatus.UNHEALTHY
            elif cpu_percent > self.cpu_threshold * 0.8:
                issues.append(f"CPU使用率偏高: {cpu_percent:.1f}%")
                if status == ComponentStatus.HEALTHY:
                    status = ComponentStatus.DEGRADED
            
            message = "系统资源正常" if not issues else "; ".join(issues)
            
            return HealthStatus(
                status=status,
                message=message,
                details={
                    "memory_percent": memory.percent,
                    "memory_available_gb": memory.available / 1024 / 1024 / 1024,
                    "disk_percent": disk.percent,
                    "disk_free_gb": disk.free / 1024 / 1024 / 1024,
                    "cpu_percent": cpu_percent,
                    "issues": issues
                },
                response_time_ms=response_time
            )
            
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            logger.error(f"系统资源检查失败: {e}")
            
            return HealthStatus(
                status=ComponentStatus.UNKNOWN,
                message=f"系统资源检查失败: {str(e)}",
                details={
                    "error": str(e),
                    "error_type": type(e).__name__
                },
                response_time_ms=response_time
            )


class ScrapersHealthCheck:
    """爬虫健康检查"""
    
    def __init__(self, scraper_factory=None):
        self.scraper_factory = scraper_factory
    
    async def check(self) -> HealthStatus:
        """检查爬虫健康状态"""
        start_time = time.time()
        
        try:
            if not self.scraper_factory:
                return HealthStatus(
                    status=ComponentStatus.UNKNOWN,
                    message="爬虫工厂未初始化",
                    response_time_ms=(time.time() - start_time) * 1000
                )
            
            # 获取已注册的平台
            platforms = self.scraper_factory.get_available_platforms()
            
            if not platforms:
                return HealthStatus(
                    status=ComponentStatus.UNHEALTHY,
                    message="没有可用的爬虫平台",
                    response_time_ms=(time.time() - start_time) * 1000
                )
            
            # 获取爬虫统计信息
            scraper_stats = self.scraper_factory.get_scrapers_stats()
            
            # 分析爬虫状态
            healthy_count = 0
            issues = []
            
            for platform, stats in scraper_stats.items():
                success_rate = stats.get('success_rate', 0)
                if success_rate < 0.5:  # 成功率低于50%
                    issues.append(f"{platform}爬虫成功率低: {success_rate:.1%}")
                else:
                    healthy_count += 1
            
            response_time = (time.time() - start_time) * 1000
            
            if len(issues) == len(platforms):  # 所有爬虫都有问题
                status = ComponentStatus.UNHEALTHY
                message = f"所有爬虫都存在问题: {'; '.join(issues)}"
            elif issues:  # 部分爬虫有问题
                status = ComponentStatus.DEGRADED
                message = f"部分爬虫存在问题: {'; '.join(issues)}"
            else:
                status = ComponentStatus.HEALTHY
                message = f"所有 {len(platforms)} 个爬虫平台正常"
            
            return HealthStatus(
                status=status,
                message=message,
                details={
                    "total_platforms": len(platforms),
                    "healthy_platforms": healthy_count,
                    "platforms": platforms,
                    "stats": scraper_stats,
                    "issues": issues
                },
                response_time_ms=response_time
            )
            
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            logger.error(f"爬虫健康检查失败: {e}")
            
            return HealthStatus(
                status=ComponentStatus.UNKNOWN,
                message=f"爬虫健康检查失败: {str(e)}",
                details={
                    "error": str(e),
                    "error_type": type(e).__name__
                },
                response_time_ms=response_time
            )


class HealthChecker:
    """主健康检查器"""
    
    def __init__(self):
        self.checks: Dict[str, Any] = {}
        self.last_check_time: Optional[float] = None
        self.last_results: Dict[str, HealthStatus] = {}
    
    def register_check(self, name: str, check_instance):
        """注册健康检查"""
        self.checks[name] = check_instance
        logger.info(f"注册健康检查: {name}")
    
    async def check_component(self, component_name: str) -> Optional[HealthStatus]:
        """检查单个组件"""
        if component_name not in self.checks:
            return None
        
        try:
            result = await self.checks[component_name].check()
            self.last_results[component_name] = result
            return result
        except Exception as e:
            logger.error(f"检查组件 {component_name} 失败: {e}")
            error_status = HealthStatus(
                status=ComponentStatus.UNKNOWN,
                message=f"检查失败: {str(e)}",
                details={"error": str(e), "error_type": type(e).__name__}
            )
            self.last_results[component_name] = error_status
            return error_status
    
    async def check_all(self) -> Dict[str, Any]:
        """执行全面健康检查"""
        start_time = time.time()
        self.last_check_time = start_time
        
        logger.info("开始全面健康检查...")
        
        # 并发执行所有检查
        tasks = []
        for name in self.checks.keys():
            tasks.append(self.check_component(name))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 整理结果
        component_results = {}
        overall_status = ComponentStatus.HEALTHY
        
        for i, (name, result) in enumerate(zip(self.checks.keys(), results)):
            if isinstance(result, Exception):
                logger.error(f"组件 {name} 检查异常: {result}")
                component_results[name] = HealthStatus(
                    status=ComponentStatus.UNKNOWN,
                    message=f"检查异常: {str(result)}"
                ).to_dict()
                overall_status = ComponentStatus.UNHEALTHY
            else:
                component_results[name] = result.to_dict()
                
                # 更新总体状态
                if result.status == ComponentStatus.UNHEALTHY:
                    overall_status = ComponentStatus.UNHEALTHY
                elif (result.status == ComponentStatus.DEGRADED and 
                      overall_status != ComponentStatus.UNHEALTHY):
                    overall_status = ComponentStatus.DEGRADED
        
        total_time = time.time() - start_time
        
        summary = {
            "overall_status": overall_status.value,
            "total_checks": len(self.checks),
            "healthy_count": sum(1 for r in component_results.values() 
                               if r["status"] == ComponentStatus.HEALTHY.value),
            "check_duration_ms": total_time * 1000,
            "timestamp": datetime.utcnow().isoformat(),
            "components": component_results
        }
        
        logger.info(f"健康检查完成: {overall_status.value} ({total_time*1000:.1f}ms)")
        
        return summary
    
    def get_last_results(self) -> Dict[str, Dict[str, Any]]:
        """获取最后的检查结果"""
        return {name: status.to_dict() for name, status in self.last_results.items()}
    
    def is_healthy(self) -> bool:
        """检查系统是否健康"""
        if not self.last_results:
            return False
        
        return all(status.status in [ComponentStatus.HEALTHY, ComponentStatus.DEGRADED]
                  for status in self.last_results.values())


# 全局健康检查器实例
health_checker = HealthChecker()


def get_health_checker() -> HealthChecker:
    """获取全局健康检查器"""
    return health_checker


def setup_health_checks(db_session_factory=None, cache_manager=None, scraper_factory=None):
    """设置健康检查"""
    global health_checker
    
    if db_session_factory:
        health_checker.register_check("database", DatabaseHealthCheck(db_session_factory))
    
    if cache_manager:
        health_checker.register_check("cache", CacheHealthCheck(cache_manager))
    
    health_checker.register_check("system_resources", SystemResourcesHealthCheck())
    
    if scraper_factory:
        health_checker.register_check("scrapers", ScrapersHealthCheck(scraper_factory))
    
    logger.info("健康检查设置完成")