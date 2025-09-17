"""
日志配置模块
提供结构化日志配置和上下文日志记录功能
"""

import os
import sys
import json
import logging
import logging.config
import threading
from typing import Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime
from contextvars import ContextVar
from pathlib import Path

# 上下文变量，用于在异步环境中传递日志上下文
log_context: ContextVar[Dict[str, Any]] = ContextVar('log_context', default={})


@dataclass
class LogConfig:
    """日志配置"""
    level: str = "INFO"
    format_type: str = "json"  # json 或 text
    output: str = "both"       # console, file, 或 both
    log_file: str = "logs/hotsearch.log"
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    backup_count: int = 5
    enable_console: bool = True
    enable_structured: bool = True
    
    def __post_init__(self):
        # 确保日志目录存在
        log_dir = Path(self.log_file).parent
        log_dir.mkdir(parents=True, exist_ok=True)


class StructuredFormatter(logging.Formatter):
    """结构化日志格式化器"""
    
    def __init__(self, include_extra: bool = True):
        super().__init__()
        self.include_extra = include_extra
    
    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录"""
        # 基础日志信息
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "process_id": os.getpid(),
            "thread_id": threading.get_ident(),
            "thread_name": threading.current_thread().name,
        }
        
        # 添加异常信息
        if record.exc_info:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": self.formatException(record.exc_info)
            }
        
        # 添加额外字段
        if self.include_extra:
            # 从record中提取额外字段
            extra_fields = {}
            for key, value in record.__dict__.items():
                if key not in {
                    'name', 'msg', 'args', 'levelname', 'levelno', 'pathname',
                    'filename', 'module', 'exc_info', 'exc_text', 'stack_info',
                    'lineno', 'funcName', 'created', 'msecs', 'relativeCreated',
                    'thread', 'threadName', 'processName', 'process', 'getMessage',
                    'message'
                }:
                    try:
                        # 确保值可以JSON序列化
                        json.dumps(value)
                        extra_fields[key] = value
                    except (TypeError, ValueError):
                        extra_fields[key] = str(value)
            
            if extra_fields:
                log_entry["extra"] = extra_fields
            
            # 添加日志上下文
            context = log_context.get({})
            if context:
                log_entry["context"] = context
        
        return json.dumps(log_entry, ensure_ascii=False)


class ColoredFormatter(logging.Formatter):
    """彩色控制台日志格式化器"""
    
    COLORS = {
        'DEBUG': '\033[36m',    # 青色
        'INFO': '\033[32m',     # 绿色
        'WARNING': '\033[33m',  # 黄色
        'ERROR': '\033[31m',    # 红色
        'CRITICAL': '\033[35m', # 紫色
    }
    RESET = '\033[0m'
    
    def __init__(self, use_colors: bool = True):
        self.use_colors = use_colors and hasattr(sys.stderr, 'isatty') and sys.stderr.isatty()
        super().__init__(
            fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s [%(filename)s:%(lineno)d]',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    
    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录"""
        formatted = super().format(record)
        
        if self.use_colors and record.levelname in self.COLORS:
            color = self.COLORS[record.levelname]
            formatted = f"{color}{formatted}{self.RESET}"
        
        return formatted


class ContextLogger:
    """上下文日志记录器"""
    
    def __init__(self, logger: logging.Logger, context: Dict[str, Any]):
        self.logger = logger
        self.base_context = context
    
    def _log_with_context(self, level: int, message: str, *args, **kwargs):
        """带上下文的日志记录"""
        # 合并基础上下文和临时上下文
        current_context = log_context.get({})
        merged_context = {**self.base_context, **current_context}
        
        # 设置上下文并记录日志
        token = log_context.set(merged_context)
        try:
            self.logger.log(level, message, *args, **kwargs)
        finally:
            log_context.reset(token)
    
    def debug(self, message: str, *args, **kwargs):
        """记录DEBUG级别日志"""
        self._log_with_context(logging.DEBUG, message, *args, **kwargs)
    
    def info(self, message: str, *args, **kwargs):
        """记录INFO级别日志"""
        self._log_with_context(logging.INFO, message, *args, **kwargs)
    
    def warning(self, message: str, *args, **kwargs):
        """记录WARNING级别日志"""
        self._log_with_context(logging.WARNING, message, *args, **kwargs)
    
    def error(self, message: str, *args, **kwargs):
        """记录ERROR级别日志"""
        self._log_with_context(logging.ERROR, message, *args, **kwargs)
    
    def critical(self, message: str, *args, **kwargs):
        """记录CRITICAL级别日志"""
        self._log_with_context(logging.CRITICAL, message, *args, **kwargs)
    
    def exception(self, message: str, *args, **kwargs):
        """记录异常信息"""
        kwargs.setdefault('exc_info', True)
        self.error(message, *args, **kwargs)


def setup_logging(config: LogConfig = None) -> None:
    """设置日志配置"""
    if config is None:
        config = LogConfig()
    
    # 创建根日志配置
    logging_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "structured": {
                "()": StructuredFormatter,
                "include_extra": True
            },
            "console": {
                "()": ColoredFormatter,
                "use_colors": True
            },
            "file": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s [%(filename)s:%(lineno)d]",
                "datefmt": "%Y-%m-%d %H:%M:%S"
            }
        },
        "handlers": {},
        "loggers": {
            "": {  # 根日志器
                "level": config.level,
                "handlers": [],
                "propagate": False
            },
            "httpx": {  # 减少HTTP客户端日志噪音
                "level": "WARNING",
                "handlers": [],
                "propagate": True
            },
            "urllib3": {  # 减少urllib3日志噪音
                "level": "WARNING", 
                "handlers": [],
                "propagate": True
            }
        }
    }
    
    # 配置控制台处理器
    if config.enable_console and config.output in ["console", "both"]:
        console_formatter = "structured" if config.format_type == "json" else "console"
        logging_config["handlers"]["console"] = {
            "class": "logging.StreamHandler",
            "level": config.level,
            "formatter": console_formatter,
            "stream": "ext://sys.stdout"
        }
        logging_config["loggers"][""]["handlers"].append("console")
    
    # 配置文件处理器
    if config.output in ["file", "both"]:
        file_formatter = "structured" if config.format_type == "json" else "file"
        logging_config["handlers"]["file"] = {
            "class": "logging.handlers.RotatingFileHandler",
            "level": config.level,
            "formatter": file_formatter,
            "filename": config.log_file,
            "maxBytes": config.max_file_size,
            "backupCount": config.backup_count,
            "encoding": "utf-8"
        }
        logging_config["loggers"][""]["handlers"].append("file")
        
        # 添加错误日志文件
        error_log_file = config.log_file.replace('.log', '_error.log')
        logging_config["handlers"]["error_file"] = {
            "class": "logging.handlers.RotatingFileHandler",
            "level": "ERROR",
            "formatter": file_formatter,
            "filename": error_log_file,
            "maxBytes": config.max_file_size,
            "backupCount": config.backup_count,
            "encoding": "utf-8"
        }
        logging_config["loggers"][""]["handlers"].append("error_file")
    
    # 应用日志配置
    logging.config.dictConfig(logging_config)
    
    # 记录配置完成信息
    logger = logging.getLogger(__name__)
    logger.info(f"日志系统初始化完成 - 级别: {config.level}, 格式: {config.format_type}, 输出: {config.output}")


def get_logger(name: str) -> logging.Logger:
    """获取日志记录器"""
    return logging.getLogger(name)


def create_context_logger(name: str, context: Dict[str, Any]) -> ContextLogger:
    """创建带上下文的日志记录器"""
    logger = logging.getLogger(name)
    return ContextLogger(logger, context)


def set_log_context(**kwargs):
    """设置日志上下文"""
    current_context = log_context.get({})
    new_context = {**current_context, **kwargs}
    return log_context.set(new_context)


def clear_log_context():
    """清除日志上下文"""
    log_context.set({})


class LogContextManager:
    """日志上下文管理器"""
    
    def __init__(self, **context):
        self.context = context
        self.token = None
    
    def __enter__(self):
        current_context = log_context.get({})
        merged_context = {**current_context, **self.context}
        self.token = log_context.set(merged_context)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.token:
            log_context.reset(self.token)


def with_log_context(**context):
    """日志上下文装饰器"""
    def decorator(func):
        if asyncio.iscoroutinefunction(func):
            async def async_wrapper(*args, **kwargs):
                with LogContextManager(**context):
                    return await func(*args, **kwargs)
            return async_wrapper
        else:
            def sync_wrapper(*args, **kwargs):
                with LogContextManager(**context):
                    return func(*args, **kwargs)
            return sync_wrapper
    
    return decorator


# 预定义的日志配置
DEVELOPMENT_CONFIG = LogConfig(
    level="DEBUG",
    format_type="text",
    output="both",
    enable_console=True,
    enable_structured=False
)

PRODUCTION_CONFIG = LogConfig(
    level="INFO",
    format_type="json",
    output="both",
    enable_console=True,
    enable_structured=True
)

TESTING_CONFIG = LogConfig(
    level="WARNING",
    format_type="text", 
    output="console",
    enable_console=True,
    enable_structured=False
)


def get_default_config() -> LogConfig:
    """获取默认日志配置"""
    env = os.getenv("ENVIRONMENT", "development").lower()
    
    if env == "production":
        return PRODUCTION_CONFIG
    elif env == "testing":
        return TESTING_CONFIG
    else:
        return DEVELOPMENT_CONFIG


def init_logging(config: LogConfig = None):
    """初始化日志系统"""
    if config is None:
        config = get_default_config()
    
    setup_logging(config)
    return config