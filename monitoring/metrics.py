"""
性能指标收集模块
提供业务指标、系统指标和自定义指标的收集和统计
"""

import time
import threading
import psutil
import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from collections import defaultdict, deque
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


@dataclass
class MetricPoint:
    """指标数据点"""
    timestamp: float
    value: float
    labels: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'timestamp': self.timestamp,
            'value': self.value,
            'labels': self.labels,
            'datetime': datetime.fromtimestamp(self.timestamp).isoformat()
        }


class Counter:
    """计数器指标"""
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self._value = 0
        self._lock = threading.Lock()
        self.labels_values: Dict[str, float] = defaultdict(float)
    
    def inc(self, amount: float = 1.0, labels: Dict[str, str] = None):
        """增加计数"""
        with self._lock:
            self._value += amount
            if labels:
                labels_key = self._labels_to_key(labels)
                self.labels_values[labels_key] += amount
    
    def get_value(self, labels: Dict[str, str] = None) -> float:
        """获取计数值"""
        if labels:
            labels_key = self._labels_to_key(labels)
            return self.labels_values.get(labels_key, 0.0)
        return self._value
    
    def _labels_to_key(self, labels: Dict[str, str]) -> str:
        """将标签转换为键"""
        return "|".join(f"{k}={v}" for k, v in sorted(labels.items()))
    
    def reset(self):
        """重置计数器"""
        with self._lock:
            self._value = 0
            self.labels_values.clear()


class Histogram:
    """直方图指标"""
    
    def __init__(self, name: str, description: str = "", buckets: List[float] = None):
        self.name = name
        self.description = description
        self.buckets = buckets or [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
        self._samples: deque = deque(maxlen=1000)  # 保留最近1000个样本
        self._sum = 0.0
        self._count = 0
        self._lock = threading.Lock()
    
    def observe(self, value: float, labels: Dict[str, str] = None):
        """观察一个值"""
        with self._lock:
            self._samples.append(MetricPoint(time.time(), value, labels or {}))
            self._sum += value
            self._count += 1
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self._lock:
            if not self._samples:
                return {
                    'count': 0,
                    'sum': 0.0,
                    'avg': 0.0,
                    'min': 0.0,
                    'max': 0.0,
                    'percentiles': {}
                }
            
            values = [s.value for s in self._samples]
            values.sort()
            
            percentiles = {}
            for p in [50, 75, 90, 95, 99]:
                idx = int(len(values) * p / 100)
                if idx >= len(values):
                    idx = len(values) - 1
                percentiles[f'p{p}'] = values[idx]
            
            return {
                'count': self._count,
                'sum': self._sum,
                'avg': self._sum / self._count if self._count > 0 else 0,
                'min': min(values),
                'max': max(values),
                'percentiles': percentiles
            }


class Gauge:
    """仪表指标"""
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self._value = 0.0
        self._lock = threading.Lock()
        self.labels_values: Dict[str, float] = {}
    
    def set(self, value: float, labels: Dict[str, str] = None):
        """设置值"""
        with self._lock:
            if labels:
                labels_key = self._labels_to_key(labels)
                self.labels_values[labels_key] = value
            else:
                self._value = value
    
    def inc(self, amount: float = 1.0, labels: Dict[str, str] = None):
        """增加值"""
        with self._lock:
            if labels:
                labels_key = self._labels_to_key(labels)
                self.labels_values[labels_key] = self.labels_values.get(labels_key, 0) + amount
            else:
                self._value += amount
    
    def dec(self, amount: float = 1.0, labels: Dict[str, str] = None):
        """减少值"""
        self.inc(-amount, labels)
    
    def get_value(self, labels: Dict[str, str] = None) -> float:
        """获取值"""
        if labels:
            labels_key = self._labels_to_key(labels)
            return self.labels_values.get(labels_key, 0.0)
        return self._value
    
    def _labels_to_key(self, labels: Dict[str, str]) -> str:
        """将标签转换为键"""
        return "|".join(f"{k}={v}" for k, v in sorted(labels.items()))


class MetricsCollector:
    """指标收集器"""
    
    def __init__(self):
        self.metrics: Dict[str, Any] = {}
        self._system_metrics_thread: Optional[threading.Thread] = None
        self._stop_system_metrics = threading.Event()
        self._system_stats = {}
        
        # 预定义核心业务指标
        self._setup_core_metrics()
    
    def _setup_core_metrics(self):
        """设置核心指标"""
        # HTTP请求指标
        self.http_requests_total = Counter("http_requests_total", "HTTP请求总数")
        self.http_request_duration = Histogram("http_request_duration_seconds", "HTTP请求耗时")
        
        # 爬虫指标
        self.scraper_requests_total = Counter("scraper_requests_total", "爬虫请求总数")
        self.scraper_success_rate = Gauge("scraper_success_rate", "爬虫成功率")
        self.scraper_duration = Histogram("scraper_duration_seconds", "爬虫执行耗时")
        
        # 数据库指标
        self.database_queries_total = Counter("database_queries_total", "数据库查询总数")
        self.database_query_duration = Histogram("database_query_duration_seconds", "数据库查询耗时")
        
        # 缓存指标
        self.cache_operations_total = Counter("cache_operations_total", "缓存操作总数")
        self.cache_hit_rate = Gauge("cache_hit_rate", "缓存命中率")
        
        # 系统资源指标
        self.system_memory_usage = Gauge("system_memory_usage_percent", "系统内存使用率")
        self.system_cpu_usage = Gauge("system_cpu_usage_percent", "系统CPU使用率")
        self.system_disk_usage = Gauge("system_disk_usage_percent", "系统磁盘使用率")
        
        # 注册所有指标
        self.metrics.update({
            "http_requests_total": self.http_requests_total,
            "http_request_duration": self.http_request_duration,
            "scraper_requests_total": self.scraper_requests_total,
            "scraper_success_rate": self.scraper_success_rate,
            "scraper_duration": self.scraper_duration,
            "database_queries_total": self.database_queries_total,
            "database_query_duration": self.database_query_duration,
            "cache_operations_total": self.cache_operations_total,
            "cache_hit_rate": self.cache_hit_rate,
            "system_memory_usage": self.system_memory_usage,
            "system_cpu_usage": self.system_cpu_usage,
            "system_disk_usage": self.system_disk_usage,
        })
    
    def register_metric(self, name: str, metric):
        """注册自定义指标"""
        self.metrics[name] = metric
        logger.debug(f"注册指标: {name}")
    
    def get_metric(self, name: str):
        """获取指标"""
        return self.metrics.get(name)
    
    def record_http_request(self, method: str, endpoint: str, status_code: int, duration: float):
        """记录HTTP请求指标"""
        labels = {
            "method": method,
            "endpoint": endpoint,
            "status": str(status_code)
        }
        
        self.http_requests_total.inc(labels=labels)
        self.http_request_duration.observe(duration, labels=labels)
    
    def record_scraper_result(self, platform: str, success: bool, duration: float, items_count: int = 0):
        """记录爬虫结果指标"""
        labels = {"platform": platform}
        
        self.scraper_requests_total.inc(labels=labels)
        self.scraper_success_rate.set(1.0 if success else 0.0, labels=labels)
        self.scraper_duration.observe(duration, labels=labels)
        
        # 记录爬取数据量
        if hasattr(self, 'scraper_items_total'):
            self.scraper_items_total.inc(items_count, labels=labels)
    
    def record_database_query(self, operation: str, duration: float, success: bool = True):
        """记录数据库查询指标"""
        labels = {
            "operation": operation,
            "status": "success" if success else "error"
        }
        
        self.database_queries_total.inc(labels=labels)
        self.database_query_duration.observe(duration, labels=labels)
    
    def record_cache_operation(self, operation: str, hit: bool = None):
        """记录缓存操作指标"""
        labels = {"operation": operation}
        if hit is not None:
            labels["result"] = "hit" if hit else "miss"
        
        self.cache_operations_total.inc(labels=labels)
    
    def update_cache_hit_rate(self, platform: str, hit_rate: float):
        """更新缓存命中率"""
        self.cache_hit_rate.set(hit_rate, labels={"platform": platform})
    
    def start_system_metrics_collection(self, interval: int = 30):
        """启动系统指标收集"""
        if self._system_metrics_thread and self._system_metrics_thread.is_alive():
            return
        
        self._stop_system_metrics.clear()
        self._system_metrics_thread = threading.Thread(
            target=self._collect_system_metrics,
            args=(interval,),
            daemon=True
        )
        self._system_metrics_thread.start()
        logger.info(f"系统指标收集已启动，间隔: {interval}秒")
    
    def stop_system_metrics_collection(self):
        """停止系统指标收集"""
        if self._system_metrics_thread:
            self._stop_system_metrics.set()
            self._system_metrics_thread.join(timeout=5)
            logger.info("系统指标收集已停止")
    
    def _collect_system_metrics(self, interval: int):
        """收集系统指标"""
        while not self._stop_system_metrics.wait(interval):
            try:
                # 内存使用率
                memory = psutil.virtual_memory()
                self.system_memory_usage.set(memory.percent)
                
                # CPU使用率
                cpu_percent = psutil.cpu_percent(interval=1)
                self.system_cpu_usage.set(cpu_percent)
                
                # 磁盘使用率
                disk = psutil.disk_usage('/')
                self.system_disk_usage.set(disk.percent)
                
                # 更新系统统计
                self._system_stats = {
                    "memory_percent": memory.percent,
                    "memory_available_gb": memory.available / 1024 / 1024 / 1024,
                    "cpu_percent": cpu_percent,
                    "disk_percent": disk.percent,
                    "disk_free_gb": disk.free / 1024 / 1024 / 1024,
                    "timestamp": time.time()
                }
                
            except Exception as e:
                logger.error(f"收集系统指标失败: {e}")
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """获取所有指标的当前值"""
        result = {}
        
        for name, metric in self.metrics.items():
            try:
                if isinstance(metric, Counter):
                    result[name] = {
                        "type": "counter",
                        "value": metric.get_value(),
                        "labels": dict(metric.labels_values)
                    }
                elif isinstance(metric, Histogram):
                    result[name] = {
                        "type": "histogram", 
                        "stats": metric.get_stats()
                    }
                elif isinstance(metric, Gauge):
                    result[name] = {
                        "type": "gauge",
                        "value": metric.get_value(),
                        "labels": dict(metric.labels_values)
                    }
            except Exception as e:
                logger.error(f"获取指标 {name} 失败: {e}")
                result[name] = {"error": str(e)}
        
        # 添加系统统计
        if self._system_stats:
            result["system_stats"] = self._system_stats
        
        return result
    
    def get_prometheus_format(self) -> str:
        """获取Prometheus格式的指标"""
        lines = []
        
        for name, metric in self.metrics.items():
            try:
                if isinstance(metric, Counter):
                    lines.append(f"# HELP {name} {metric.description}")
                    lines.append(f"# TYPE {name} counter")
                    if metric.labels_values:
                        for labels_key, value in metric.labels_values.items():
                            labels_str = "{" + labels_key.replace("|", ",").replace("=", '="') + '"}'
                            lines.append(f"{name}{labels_str} {value}")
                    else:
                        lines.append(f"{name} {metric.get_value()}")
                
                elif isinstance(metric, Gauge):
                    lines.append(f"# HELP {name} {metric.description}")
                    lines.append(f"# TYPE {name} gauge")
                    if metric.labels_values:
                        for labels_key, value in metric.labels_values.items():
                            labels_str = "{" + labels_key.replace("|", ",").replace("=", '="') + '"}'
                            lines.append(f"{name}{labels_str} {value}")
                    else:
                        lines.append(f"{name} {metric.get_value()}")
                
                elif isinstance(metric, Histogram):
                    lines.append(f"# HELP {name} {metric.description}")
                    lines.append(f"# TYPE {name} histogram")
                    stats = metric.get_stats()
                    lines.append(f"{name}_count {stats['count']}")
                    lines.append(f"{name}_sum {stats['sum']}")
                    for percentile, value in stats['percentiles'].items():
                        lines.append(f"{name}_{percentile} {value}")
                        
            except Exception as e:
                logger.error(f"格式化指标 {name} 失败: {e}")
        
        return "\n".join(lines)
    
    def get_summary_stats(self) -> Dict[str, Any]:
        """获取汇总统计信息"""
        return {
            "total_metrics": len(self.metrics),
            "collection_time": datetime.utcnow().isoformat(),
            "system_stats": self._system_stats,
            "uptime_seconds": time.time() - getattr(self, '_start_time', time.time())
        }


# 全局指标收集器实例
_metrics_collector: Optional[MetricsCollector] = None


def get_metrics_collector() -> MetricsCollector:
    """获取全局指标收集器"""
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
        _metrics_collector._start_time = time.time()
        
        # 自动启动系统指标收集
        _metrics_collector.start_system_metrics_collection()
        
        logger.info("全局指标收集器已初始化")
    
    return _metrics_collector


def init_metrics_collector() -> MetricsCollector:
    """初始化指标收集器"""
    return get_metrics_collector()