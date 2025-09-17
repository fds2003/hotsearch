"""
统一错误处理模块
提供自定义异常、重试机制、熔断器等错误处理功能
"""

import time
import logging
import asyncio
import functools
from typing import Dict, Any, Optional, Callable, List, Type
from enum import Enum
from dataclasses import dataclass
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class ErrorSeverity(Enum):
    """错误严重级别"""
    LOW = "low"
    MEDIUM = "medium"  
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(Enum):
    """错误类别"""
    NETWORK = "network"
    DATABASE = "database"
    CACHE = "cache"
    SCRAPER = "scraper"
    AI_GENERATION = "ai_generation"
    VALIDATION = "validation"
    SYSTEM = "system"
    UNKNOWN = "unknown"


@dataclass
class ErrorContext:
    """错误上下文信息"""
    component: str
    operation: str
    timestamp: float = None
    request_id: str = None
    user_id: str = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()
        if self.metadata is None:
            self.metadata = {}


class HotSearchError(Exception):
    """热搜系统基础异常类"""
    
    def __init__(self, 
                 message: str,
                 category: ErrorCategory = ErrorCategory.UNKNOWN,
                 severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                 context: ErrorContext = None,
                 original_exception: Exception = None,
                 error_code: str = None):
        super().__init__(message)
        self.message = message
        self.category = category
        self.severity = severity
        self.context = context or ErrorContext("unknown", "unknown")
        self.original_exception = original_exception
        self.error_code = error_code or f"{category.value}_error"
        self.timestamp = time.time()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "error_code": self.error_code,
            "message": self.message,
            "category": self.category.value,
            "severity": self.severity.value,
            "timestamp": self.timestamp,
            "datetime": datetime.fromtimestamp(self.timestamp).isoformat(),
            "context": {
                "component": self.context.component,
                "operation": self.context.operation,
                "request_id": self.context.request_id,
                "metadata": self.context.metadata
            },
            "original_exception": str(self.original_exception) if self.original_exception else None,
            "traceback": self._get_traceback()
        }
    
    def _get_traceback(self) -> Optional[str]:
        """获取异常堆栈信息"""
        import traceback
        if self.original_exception:
            return ''.join(traceback.format_exception(
                type(self.original_exception),
                self.original_exception,
                self.original_exception.__traceback__
            ))
        return None


class ScraperError(HotSearchError):
    """爬虫相关错误"""
    
    def __init__(self, message: str, platform: str = None, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.SCRAPER,
            **kwargs
        )
        self.platform = platform
        if platform and self.context:
            self.context.metadata["platform"] = platform


class DatabaseError(HotSearchError):
    """数据库相关错误"""
    
    def __init__(self, message: str, query: str = None, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.DATABASE,
            **kwargs
        )
        self.query = query
        if query and self.context:
            self.context.metadata["query"] = query[:500]  # 限制长度


class CacheError(HotSearchError):
    """缓存相关错误"""
    
    def __init__(self, message: str, cache_key: str = None, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.CACHE,
            **kwargs
        )
        self.cache_key = cache_key
        if cache_key and self.context:
            self.context.metadata["cache_key"] = cache_key


class AIGenerationError(HotSearchError):
    """AI内容生成相关错误"""
    
    def __init__(self, message: str, model: str = None, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.AI_GENERATION,
            **kwargs
        )
        self.model = model
        if model and self.context:
            self.context.metadata["ai_model"] = model


class ValidationError(HotSearchError):
    """数据验证错误"""
    
    def __init__(self, message: str, field: str = None, value: Any = None, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.VALIDATION,
            **kwargs
        )
        self.field = field
        self.value = value
        if field and self.context:
            self.context.metadata.update({
                "field": field,
                "value": str(value)[:100] if value is not None else None
            })


class NetworkError(HotSearchError):
    """网络相关错误"""
    
    def __init__(self, message: str, url: str = None, status_code: int = None, **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.NETWORK,
            **kwargs
        )
        self.url = url
        self.status_code = status_code
        if self.context:
            self.context.metadata.update({
                "url": url,
                "status_code": status_code
            })


class RetryStrategy:
    """重试策略"""
    
    def __init__(self, 
                 max_attempts: int = 3,
                 initial_delay: float = 1.0,
                 max_delay: float = 60.0,
                 exponential_base: float = 2.0,
                 jitter: bool = True):
        self.max_attempts = max_attempts
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter
    
    def get_delay(self, attempt: int) -> float:
        """获取重试延迟时间"""
        delay = self.initial_delay * (self.exponential_base ** (attempt - 1))
        delay = min(delay, self.max_delay)
        
        if self.jitter:
            import random
            delay *= (0.5 + random.random() * 0.5)  # 添加50%的随机抖动
        
        return delay
    
    def should_retry(self, attempt: int, exception: Exception) -> bool:
        """判断是否应该重试"""
        if attempt >= self.max_attempts:
            return False
        
        # 根据异常类型决定是否重试
        if isinstance(exception, (NetworkError, DatabaseError, CacheError)):
            return True
        
        if isinstance(exception, ValidationError):
            return False  # 验证错误不需要重试
        
        return True


class CircuitBreakerState(Enum):
    """熔断器状态"""
    CLOSED = "closed"      # 关闭状态，正常工作
    OPEN = "open"          # 开启状态，拒绝请求
    HALF_OPEN = "half_open"  # 半开状态，尝试恢复


class CircuitBreaker:
    """熔断器实现"""
    
    def __init__(self,
                 failure_threshold: int = 5,
                 recovery_timeout: int = 60,
                 expected_exception: Type[Exception] = Exception):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.last_failure_time: Optional[float] = None
        self.successful_calls = 0
    
    def can_execute(self) -> bool:
        """判断是否可以执行操作"""
        current_time = time.time()
        
        if self.state == CircuitBreakerState.CLOSED:
            return True
        elif self.state == CircuitBreakerState.OPEN:
            if (self.last_failure_time and 
                current_time - self.last_failure_time >= self.recovery_timeout):
                self.state = CircuitBreakerState.HALF_OPEN
                self.successful_calls = 0
                return True
            return False
        elif self.state == CircuitBreakerState.HALF_OPEN:
            return True
        
        return False
    
    def record_success(self):
        """记录成功调用"""
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.successful_calls += 1
            if self.successful_calls >= 3:  # 连续3次成功后关闭熔断器
                self.state = CircuitBreakerState.CLOSED
                self.failure_count = 0
        elif self.state == CircuitBreakerState.CLOSED:
            self.failure_count = 0  # 重置失败计数
    
    def record_failure(self, exception: Exception):
        """记录失败调用"""
        if isinstance(exception, self.expected_exception):
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            if self.failure_count >= self.failure_threshold:
                self.state = CircuitBreakerState.OPEN
                logger.warning(f"熔断器开启: 失败次数={self.failure_count}")
        
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.state = CircuitBreakerState.OPEN
            logger.warning("熔断器从半开状态重新开启")
    
    def get_state_info(self) -> Dict[str, Any]:
        """获取熔断器状态信息"""
        return {
            "state": self.state.value,
            "failure_count": self.failure_count,
            "failure_threshold": self.failure_threshold,
            "last_failure_time": self.last_failure_time,
            "last_failure_datetime": (
                datetime.fromtimestamp(self.last_failure_time).isoformat()
                if self.last_failure_time else None
            ),
            "successful_calls": self.successful_calls,
            "recovery_timeout": self.recovery_timeout
        }


class ErrorHandler:
    """统一错误处理器"""
    
    def __init__(self):
        self.error_history: List[Dict[str, Any]] = []
        self.error_stats: Dict[str, int] = {}
        self.max_history = 1000  # 最多保存1000条错误记录
    
    def handle_error(self, 
                    error: Exception,
                    context: ErrorContext = None,
                    should_raise: bool = True) -> Optional[HotSearchError]:
        """处理错误"""
        # 转换为标准化错误
        if isinstance(error, HotSearchError):
            hot_search_error = error
        else:
            hot_search_error = self._convert_to_hot_search_error(error, context)
        
        # 记录错误
        self._record_error(hot_search_error)
        
        # 记录日志
        self._log_error(hot_search_error)
        
        # 发送通知（如果是高级别错误）
        if hot_search_error.severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL]:
            self._send_error_notification(hot_search_error)
        
        if should_raise:
            raise hot_search_error
        
        return hot_search_error
    
    def _convert_to_hot_search_error(self, 
                                   error: Exception, 
                                   context: ErrorContext = None) -> HotSearchError:
        """将普通异常转换为HotSearchError"""
        error_message = str(error)
        
        # 根据异常类型确定类别和严重级别
        if isinstance(error, (ConnectionError, TimeoutError)):
            return NetworkError(
                error_message,
                context=context,
                original_exception=error,
                severity=ErrorSeverity.HIGH
            )
        elif "database" in error_message.lower() or "sql" in error_message.lower():
            return DatabaseError(
                error_message,
                context=context,
                original_exception=error,
                severity=ErrorSeverity.HIGH
            )
        elif "cache" in error_message.lower():
            return CacheError(
                error_message,
                context=context,
                original_exception=error,
                severity=ErrorSeverity.MEDIUM
            )
        else:
            return HotSearchError(
                error_message,
                context=context,
                original_exception=error,
                severity=ErrorSeverity.MEDIUM
            )
    
    def _record_error(self, error: HotSearchError):
        """记录错误到历史记录"""
        error_dict = error.to_dict()
        
        # 添加到错误历史
        self.error_history.append(error_dict)
        
        # 保持历史记录大小限制
        if len(self.error_history) > self.max_history:
            self.error_history.pop(0)
        
        # 更新错误统计
        error_key = f"{error.category.value}_{error.error_code}"
        self.error_stats[error_key] = self.error_stats.get(error_key, 0) + 1
    
    def _log_error(self, error: HotSearchError):
        """记录错误日志"""
        log_level = {
            ErrorSeverity.LOW: logging.INFO,
            ErrorSeverity.MEDIUM: logging.WARNING,
            ErrorSeverity.HIGH: logging.ERROR,
            ErrorSeverity.CRITICAL: logging.CRITICAL
        }.get(error.severity, logging.ERROR)
        
        log_message = (
            f"[{error.category.value.upper()}] {error.message} "
            f"(组件: {error.context.component}, 操作: {error.context.operation})"
        )
        
        extra_info = {
            "error_code": error.error_code,
            "category": error.category.value,
            "severity": error.severity.value,
            "component": error.context.component,
            "operation": error.context.operation
        }
        
        logger.log(log_level, log_message, extra=extra_info)
        
        # 如果有原始异常，也记录堆栈信息
        if error.original_exception and log_level >= logging.ERROR:
            logger.exception("原始异常堆栈:", exc_info=error.original_exception)
    
    def _send_error_notification(self, error: HotSearchError):
        """发送错误通知"""
        # 这里可以集成告警系统
        try:
            from monitoring import get_alert_manager
            alert_manager = get_alert_manager()
            
            # 创建动态告警规则
            if error.severity == ErrorSeverity.CRITICAL:
                logger.critical(f"关键错误发生: {error.message}")
                # 可以发送到外部通知系统
                
        except ImportError:
            # 如果监控模块不可用，只记录日志
            logger.critical(f"关键错误 (无监控系统): {error.message}")
    
    def get_error_statistics(self, hours: int = 24) -> Dict[str, Any]:
        """获取错误统计信息"""
        current_time = time.time()
        cutoff_time = current_time - (hours * 3600)
        
        # 过滤指定时间范围内的错误
        recent_errors = [
            error for error in self.error_history
            if error["timestamp"] >= cutoff_time
        ]
        
        # 按类别统计
        category_stats = {}
        severity_stats = {}
        
        for error in recent_errors:
            category = error["category"]
            severity = error["severity"]
            
            category_stats[category] = category_stats.get(category, 0) + 1
            severity_stats[severity] = severity_stats.get(severity, 0) + 1
        
        return {
            "total_errors": len(recent_errors),
            "time_range_hours": hours,
            "category_breakdown": category_stats,
            "severity_breakdown": severity_stats,
            "error_rate": len(recent_errors) / hours if hours > 0 else 0,
            "top_error_types": dict(sorted(
                self.error_stats.items(),
                key=lambda x: x[1],
                reverse=True
            )[:10])
        }
    
    def get_recent_errors(self, limit: int = 50) -> List[Dict[str, Any]]:
        """获取最近的错误记录"""
        return self.error_history[-limit:] if len(self.error_history) > limit else self.error_history
    
    def clear_history(self):
        """清除错误历史"""
        self.error_history.clear()
        self.error_stats.clear()


# 全局错误处理器实例
_error_handler: Optional[ErrorHandler] = None


def get_error_handler() -> ErrorHandler:
    """获取全局错误处理器"""
    global _error_handler
    if _error_handler is None:
        _error_handler = ErrorHandler()
        logger.info("全局错误处理器已初始化")
    return _error_handler


def handle_exception(func: Callable):
    """异常处理装饰器"""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            context = ErrorContext(
                component=func.__module__,
                operation=func.__name__
            )
            get_error_handler().handle_error(e, context, should_raise=True)
    
    return wrapper


def handle_async_exception(func: Callable):
    """异步异常处理装饰器"""
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            context = ErrorContext(
                component=func.__module__,
                operation=func.__name__
            )
            get_error_handler().handle_error(e, context, should_raise=True)
    
    return wrapper