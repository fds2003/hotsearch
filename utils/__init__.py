"""
工具模块
提供错误处理、日志配置、重试机制等通用功能
"""

from .error_handling import (
    ErrorHandler,
    RetryStrategy,
    CircuitBreaker,
    HotSearchError,
    ScraperError,
    DatabaseError,
    CacheError,
    AIGenerationError
)

from .logging_config import (
    setup_logging,
    get_logger,
    LogConfig,
    create_context_logger
)

from .decorators import (
    retry_on_failure,
    circuit_breaker,
    log_execution_time,
    exception_handler
)

__all__ = [
    # 错误处理
    'ErrorHandler',
    'RetryStrategy', 
    'CircuitBreaker',
    'HotSearchError',
    'ScraperError',
    'DatabaseError',
    'CacheError',
    'AIGenerationError',
    
    # 日志配置
    'setup_logging',
    'get_logger',
    'LogConfig',
    'create_context_logger',
    
    # 装饰器
    'retry_on_failure',
    'circuit_breaker',
    'log_execution_time',
    'exception_handler'
]