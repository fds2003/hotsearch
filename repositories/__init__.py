"""
Repository模式实现
提供数据访问层抽象，集成缓存机制
"""

from .base import BaseRepository
from .hot_search_repository import HotSearchRepository
from .prompt_repository import PromptRepository

__all__ = [
    'BaseRepository',
    'HotSearchRepository',
    'PromptRepository'
]