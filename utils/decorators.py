"""
通用装饰器模块
提供重试、熔断器、执行时间记录、异常处理等装饰器
"""

import time
import asyncio
import functools
import logging
from typing import Callable, Optional, Type, Union, Any
from .error_handling import RetryStrategy, CircuitBreaker, ErrorContext, get_error_handler
from .logging_config import LogContextManager

logger = logging.getLogger(__name__)


def retry_on_failure(
    strategy: RetryStrategy = None,
    exceptions: Union[Type[Exception], tuple] = Exception,
    on_retry: Callable = None,
    on_failure: Callable = None
):
    """重试装饰器
    
    Args:
        strategy: 重试策略
        exceptions: 需要重试的异常类型
        on_retry: 重试前的回调函数
        on_failure: 最终失败的回调函数
    """
    if strategy is None:
        strategy = RetryStrategy()
    
    def decorator(func: Callable):
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(1, strategy.max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    
                    if not strategy.should_retry(attempt, e):
                        break
                    
                    if attempt < strategy.max_attempts:
                        delay = strategy.get_delay(attempt)
                        
                        if on_retry:
                            on_retry(attempt, e, delay)
                        
                        logger.warning(
                            f"函数 {func.__name__} 第 {attempt} 次执行失败，{delay:.2f}s 后重试: {e}"
                        )
                        
                        time.sleep(delay)
            
            # 所有重试都失败了
            if on_failure:
                on_failure(strategy.max_attempts, last_exception)
            
            logger.error(f"函数 {func.__name__} 执行失败，已达最大重试次数 {strategy.max_attempts}")
            raise last_exception
        
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(1, strategy.max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    
                    if not strategy.should_retry(attempt, e):
                        break
                    
                    if attempt < strategy.max_attempts:
                        delay = strategy.get_delay(attempt)
                        
                        if on_retry:
                            if asyncio.iscoroutinefunction(on_retry):
                                await on_retry(attempt, e, delay)
                            else:
                                on_retry(attempt, e, delay)
                        
                        logger.warning(
                            f"异步函数 {func.__name__} 第 {attempt} 次执行失败，{delay:.2f}s 后重试: {e}"
                        )
                        
                        await asyncio.sleep(delay)
            
            # 所有重试都失败了
            if on_failure:
                if asyncio.iscoroutinefunction(on_failure):
                    await on_failure(strategy.max_attempts, last_exception)
                else:
                    on_failure(strategy.max_attempts, last_exception)
            
            logger.error(f"异步函数 {func.__name__} 执行失败，已达最大重试次数 {strategy.max_attempts}")
            raise last_exception
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator


def circuit_breaker(
    breaker: CircuitBreaker = None,
    fallback: Callable = None,
    on_open: Callable = None,
    on_close: Callable = None
):
    """熔断器装饰器
    
    Args:
        breaker: 熔断器实例
        fallback: 熔断时的降级函数
        on_open: 熔断器开启时的回调
        on_close: 熔断器关闭时的回调
    """
    if breaker is None:
        breaker = CircuitBreaker()
    
    def decorator(func: Callable):
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            if not breaker.can_execute():
                if on_open:
                    on_open(breaker.get_state_info())
                
                if fallback:
                    logger.info(f"熔断器开启，调用降级函数: {func.__name__}")
                    return fallback(*args, **kwargs)
                else:
                    from .error_handling import HotSearchError, ErrorCategory, ErrorSeverity
                    raise HotSearchError(
                        f"服务 {func.__name__} 暂时不可用 (熔断器开启)",
                        category=ErrorCategory.SYSTEM,
                        severity=ErrorSeverity.HIGH,
                        error_code="circuit_breaker_open"
                    )
            
            try:
                result = func(*args, **kwargs)
                breaker.record_success()
                
                if breaker.state.value == "half_open" and on_close:
                    on_close(breaker.get_state_info())
                
                return result
            except Exception as e:
                breaker.record_failure(e)
                raise
        
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            if not breaker.can_execute():
                if on_open:
                    if asyncio.iscoroutinefunction(on_open):
                        await on_open(breaker.get_state_info())
                    else:
                        on_open(breaker.get_state_info())
                
                if fallback:
                    logger.info(f"熔断器开启，调用降级函数: {func.__name__}")
                    if asyncio.iscoroutinefunction(fallback):
                        return await fallback(*args, **kwargs)
                    else:
                        return fallback(*args, **kwargs)
                else:
                    from .error_handling import HotSearchError, ErrorCategory, ErrorSeverity
                    raise HotSearchError(
                        f"服务 {func.__name__} 暂时不可用 (熔断器开启)",
                        category=ErrorCategory.SYSTEM,
                        severity=ErrorSeverity.HIGH,
                        error_code="circuit_breaker_open"
                    )
            
            try:
                result = await func(*args, **kwargs)
                breaker.record_success()
                
                if breaker.state.value == "half_open" and on_close:
                    if asyncio.iscoroutinefunction(on_close):
                        await on_close(breaker.get_state_info())
                    else:
                        on_close(breaker.get_state_info())
                
                return result
            except Exception as e:
                breaker.record_failure(e)
                raise
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator


def log_execution_time(
    logger_name: str = None,
    level: int = logging.INFO,
    include_args: bool = False,
    include_result: bool = False
):
    """记录函数执行时间装饰器
    
    Args:
        logger_name: 日志记录器名称
        level: 日志级别
        include_args: 是否包含参数信息
        include_result: 是否包含返回结果
    """
    def decorator(func: Callable):
        func_logger = logging.getLogger(logger_name or func.__module__)
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()
            
            # 构建日志上下文
            log_context = {
                "function": func.__name__,
                "module": func.__module__
            }
            
            if include_args:
                log_context["args"] = str(args)[:500] if args else None
                log_context["kwargs"] = str(kwargs)[:500] if kwargs else None
            
            with LogContextManager(**log_context):
                try:
                    result = func(*args, **kwargs)
                    duration = time.time() - start_time
                    
                    log_message = f"函数 {func.__name__} 执行完成，耗时 {duration:.3f}s"
                    
                    extra = {"duration": duration, "status": "success"}
                    if include_result and result is not None:
                        extra["result"] = str(result)[:200]
                    
                    func_logger.log(level, log_message, extra=extra)
                    return result
                    
                except Exception as e:
                    duration = time.time() - start_time
                    
                    log_message = f"函数 {func.__name__} 执行失败，耗时 {duration:.3f}s: {e}"
                    
                    extra = {"duration": duration, "status": "error", "error": str(e)}
                    func_logger.log(logging.ERROR, log_message, extra=extra)
                    raise
        
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()
            
            # 构建日志上下文
            log_context = {
                "function": func.__name__,
                "module": func.__module__
            }
            
            if include_args:
                log_context["args"] = str(args)[:500] if args else None
                log_context["kwargs"] = str(kwargs)[:500] if kwargs else None
            
            with LogContextManager(**log_context):
                try:
                    result = await func(*args, **kwargs)
                    duration = time.time() - start_time
                    
                    log_message = f"异步函数 {func.__name__} 执行完成，耗时 {duration:.3f}s"
                    
                    extra = {"duration": duration, "status": "success"}
                    if include_result and result is not None:
                        extra["result"] = str(result)[:200]
                    
                    func_logger.log(level, log_message, extra=extra)
                    return result
                    
                except Exception as e:
                    duration = time.time() - start_time
                    
                    log_message = f"异步函数 {func.__name__} 执行失败，耗时 {duration:.3f}s: {e}"
                    
                    extra = {"duration": duration, "status": "error", "error": str(e)}
                    func_logger.log(logging.ERROR, log_message, extra=extra)
                    raise
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator


def exception_handler(
    component: str = None,
    operation: str = None,
    should_raise: bool = True,
    default_return: Any = None,
    log_level: int = logging.ERROR
):
    """异常处理装饰器
    
    Args:
        component: 组件名称
        operation: 操作名称
        should_raise: 是否重新抛出异常
        default_return: 异常时的默认返回值
        log_level: 日志级别
    """
    def decorator(func: Callable):
        error_handler = get_error_handler()
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            context = ErrorContext(
                component=component or func.__module__,
                operation=operation or func.__name__
            )
            
            try:
                return func(*args, **kwargs)
            except Exception as e:
                try:
                    error_handler.handle_error(e, context, should_raise=False)
                except Exception:
                    # 如果错误处理器本身出错，只记录原始异常
                    logger.log(log_level, f"函数 {func.__name__} 执行失败: {e}", exc_info=True)
                
                if should_raise:
                    raise
                else:
                    return default_return
        
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            context = ErrorContext(
                component=component or func.__module__,
                operation=operation or func.__name__
            )
            
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                try:
                    error_handler.handle_error(e, context, should_raise=False)
                except Exception:
                    # 如果错误处理器本身出错，只记录原始异常
                    logger.log(log_level, f"异步函数 {func.__name__} 执行失败: {e}", exc_info=True)
                
                if should_raise:
                    raise
                else:
                    return default_return
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator


def rate_limit(calls: int, period: int):
    """简单的速率限制装饰器
    
    Args:
        calls: 时间段内允许的调用次数
        period: 时间段长度（秒）
    """
    def decorator(func: Callable):
        call_times = []
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            current_time = time.time()
            
            # 清理过期的调用记录
            call_times[:] = [t for t in call_times if current_time - t < period]
            
            if len(call_times) >= calls:
                from .error_handling import HotSearchError, ErrorCategory, ErrorSeverity
                raise HotSearchError(
                    f"速率限制：{period}秒内只能调用{calls}次",
                    category=ErrorCategory.SYSTEM,
                    severity=ErrorSeverity.MEDIUM,
                    error_code="rate_limit_exceeded"
                )
            
            call_times.append(current_time)
            return func(*args, **kwargs)
        
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            current_time = time.time()
            
            # 清理过期的调用记录
            call_times[:] = [t for t in call_times if current_time - t < period]
            
            if len(call_times) >= calls:
                from .error_handling import HotSearchError, ErrorCategory, ErrorSeverity
                raise HotSearchError(
                    f"速率限制：{period}秒内只能调用{calls}次",
                    category=ErrorCategory.SYSTEM,
                    severity=ErrorSeverity.MEDIUM,
                    error_code="rate_limit_exceeded"
                )
            
            call_times.append(current_time)
            return await func(*args, **kwargs)
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator


def timeout(seconds: float):
    """超时装饰器
    
    Args:
        seconds: 超时时间（秒）
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                return await asyncio.wait_for(func(*args, **kwargs), timeout=seconds)
            except asyncio.TimeoutError:
                from .error_handling import HotSearchError, ErrorCategory, ErrorSeverity
                raise HotSearchError(
                    f"函数 {func.__name__} 执行超时 ({seconds}s)",
                    category=ErrorCategory.SYSTEM,
                    severity=ErrorSeverity.HIGH,
                    error_code="execution_timeout"
                )
        
        def sync_wrapper(*args, **kwargs):
            import signal
            
            def timeout_handler(signum, frame):
                from .error_handling import HotSearchError, ErrorCategory, ErrorSeverity
                raise HotSearchError(
                    f"函数 {func.__name__} 执行超时 ({seconds}s)",
                    category=ErrorCategory.SYSTEM,
                    severity=ErrorSeverity.HIGH,
                    error_code="execution_timeout"
                )
            
            # 设置信号处理器
            old_handler = signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(int(seconds))
            
            try:
                return func(*args, **kwargs)
            finally:
                signal.alarm(0)  # 取消闹钟
                signal.signal(signal.SIGALRM, old_handler)  # 恢复原处理器
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator


def cache_result(key_prefix: str = None, ttl: int = 300, cache_manager=None):
    """结果缓存装饰器
    
    Args:
        key_prefix: 缓存键前缀
        ttl: 过期时间（秒）
        cache_manager: 缓存管理器实例
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if cache_manager is None:
                # 如果没有提供缓存管理器，直接执行函数
                return func(*args, **kwargs)
            
            # 生成缓存键
            import hashlib
            import json
            
            key_data = {
                'function': func.__name__,
                'args': str(args),
                'kwargs': sorted(kwargs.items())
            }
            key_str = json.dumps(key_data, sort_keys=True)
            key_hash = hashlib.md5(key_str.encode()).hexdigest()[:8]
            cache_key = f"{key_prefix or func.__name__}:{key_hash}"
            
            # 尝试从缓存获取结果
            cached_result = cache_manager.get(cache_key)
            if cached_result is not None:
                return cached_result
            
            # 执行函数并缓存结果
            result = func(*args, **kwargs)
            cache_manager.set(cache_key, result, ttl=ttl)
            
            return result
        
        return wrapper
    
    return decorator