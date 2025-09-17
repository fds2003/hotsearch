"""
pytest 配置文件
提供测试所需的固定装置和配置
"""

import pytest
import asyncio
import tempfile
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from unittest.mock import MagicMock

from database import Base, HotSearch
from cache.local_cache import LocalCacheManager
from scrapers.base import ScraperConfig


@pytest.fixture(scope="session")
def event_loop():
    """创建事件循环用于异步测试"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_db():
    """创建测试数据库"""
    # 创建临时数据库文件
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    temp_db.close()
    
    # 创建数据库引擎
    engine = create_engine(f'sqlite:///{temp_db.name}')
    Base.metadata.create_all(engine)
    
    # 创建会话
    TestSession = sessionmaker(bind=engine)
    session = TestSession()
    
    yield session
    
    # 清理
    session.close()
    os.unlink(temp_db.name)


@pytest.fixture
def test_cache():
    """创建测试缓存管理器"""
    cache = LocalCacheManager(ttl_size=100, lru_size=50, default_ttl=60)
    yield cache
    cache.clear()


@pytest.fixture
def sample_hot_search_data():
    """提供示例热搜数据"""
    return [
        {
            'platform': 'weibo',
            'title': '测试热搜1',
            'rank': 1,
            'heat_value': '100万',
            'url': 'https://test1.com',
            'category': '娱乐',
            'description': '这是一个测试热搜',
            'keywords': '测试,热搜'
        },
        {
            'platform': 'weibo', 
            'title': '测试热搜2',
            'rank': 2,
            'heat_value': '80万',
            'url': 'https://test2.com',
            'category': '社会',
            'description': '这是另一个测试热搜',
            'keywords': '测试,新闻'
        }
    ]


@pytest.fixture
def sample_scraper_config():
    """提供示例爬虫配置"""
    return ScraperConfig(
        platform='test',
        timeout=10.0,
        max_retries=2,
        rate_limit_delay=0.1
    )


@pytest.fixture
def mock_http_response():
    """模拟HTTP响应"""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = '<html><body>测试内容</body></html>'
    mock_response.json.return_value = {'data': []}
    return mock_response


@pytest.fixture
def populate_test_db(test_db, sample_hot_search_data):
    """填充测试数据库"""
    for data in sample_hot_search_data:
        hot_search = HotSearch(**data)
        test_db.add(hot_search)
    test_db.commit()
    
    return test_db