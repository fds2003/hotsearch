"""
自动采集配置管理器
支持手动/自动采集模式，配置管理，监控统计等功能
"""
import json
import os
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, time
from dataclasses import dataclass, asdict
import asyncio
from enum import Enum

logger = logging.getLogger(__name__)

class CollectionMode(Enum):
    AUTO = "auto"
    MANUAL = "manual"
    HYBRID = "hybrid"

class ScheduleType(Enum):
    INTERVAL = "interval"
    DAILY = "daily"
    WEEKLY = "weekly"
    CUSTOM = "custom"

@dataclass
class PlatformConfig:
    enabled: bool = True
    priority: int = 1
    max_items: int = 20
    retry_times: int = 3
    use_selenium: bool = False
    custom_headers: dict = None
    rate_limit: dict = None
    
    def __post_init__(self):
        if self.custom_headers is None:
            self.custom_headers = {}
        if self.rate_limit is None:
            self.rate_limit = {
                "requests_per_minute": 20,
                "delay_between_requests": 3
            }

@dataclass
class CollectionStats:
    total_collections: int = 0
    successful_collections: int = 0
    failed_collections: int = 0
    total_items_collected: int = 0
    last_collection_time: Optional[datetime] = None
    success_rate: float = 0.0
    
    def update_stats(self, success: bool, items_count: int = 0):
        self.total_collections += 1
        if success:
            self.successful_collections += 1
            self.total_items_collected += items_count
        else:
            self.failed_collections += 1
        
        self.success_rate = (self.successful_collections / self.total_collections) * 100
        self.last_collection_time = datetime.now()

class CollectionManager:
    def __init__(self, config_path: str = "config/collection_config.json"):
        self.config_path = config_path
        self.config = {}
        self.platform_configs = {}
        self.stats = CollectionStats()
        self.load_config()
    
    def load_config(self) -> bool:
        """加载采集配置"""
        try:
            if not os.path.exists(self.config_path):
                logger.warning(f"配置文件不存在: {self.config_path}")
                self._create_default_config()
                return True
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
            
            self.config = config_data.get('collection_settings', {})
            
            # 加载平台配置
            platforms_data = self.config.get('platforms', {})
            for platform_name, platform_data in platforms_data.items():
                self.platform_configs[platform_name] = PlatformConfig(**platform_data)
            
            logger.info(f"成功加载采集配置，支持 {len(self.platform_configs)} 个平台")
            return True
            
        except Exception as e:
            logger.error(f"加载采集配置失败: {e}")
            self._create_default_config()
            return False
    
    def save_config(self) -> bool:
        """保存采集配置"""
        try:
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            
            # 转换平台配置
            platforms_dict = {}
            for platform_name, platform_config in self.platform_configs.items():
                platforms_dict[platform_name] = asdict(platform_config)
            
            self.config['platforms'] = platforms_dict
            
            config_data = {
                "collection_settings": self.config,
                "meta": {
                    "version": "1.0",
                    "last_modified": datetime.now().isoformat(),
                    "description": "自动采集系统配置文件"
                }
            }
            
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, ensure_ascii=False, indent=2)
            
            logger.info("采集配置保存成功")
            return True
            
        except Exception as e:
            logger.error(f"保存采集配置失败: {e}")
            return False
    
    def get_collection_mode(self) -> CollectionMode:
        """获取采集模式"""
        mode_str = self.config.get('mode', 'auto')
        try:
            return CollectionMode(mode_str)
        except ValueError:
            logger.warning(f"未知的采集模式: {mode_str}，使用默认模式: auto")
            return CollectionMode.AUTO
    
    def set_collection_mode(self, mode: CollectionMode) -> bool:
        """设置采集模式"""
        try:
            self.config['mode'] = mode.value
            return self.save_config()
        except Exception as e:
            logger.error(f"设置采集模式失败: {e}")
            return False
    
    def is_auto_collection_enabled(self) -> bool:
        """检查是否启用自动采集"""
        return self.config.get('auto_collection', {}).get('enabled', True)
    
    def is_manual_collection_enabled(self) -> bool:
        """检查是否启用手动采集"""
        return self.config.get('manual_collection', {}).get('enabled', True)
    
    def get_auto_collection_intervals(self) -> Dict[str, int]:
        """获取自动采集间隔配置"""
        return self.config.get('auto_collection', {}).get('intervals', {
            'quick_scrape': 5,
            'full_scrape': 30,
            'deep_scrape': 120
        })
    
    def get_current_interval(self) -> int:
        """根据当前时间获取采集间隔"""
        current_time = datetime.now().time()
        schedules = self.config.get('auto_collection', {}).get('schedules', [])
        
        for schedule in schedules:
            if not schedule.get('enabled', True):
                continue
            
            time_range = schedule.get('time_range')
            if time_range and len(time_range) == 2:
                start_time = time.fromisoformat(time_range[0])
                end_time = time.fromisoformat(time_range[1])
                
                # 处理跨午夜的时间范围
                if start_time <= end_time:
                    if start_time <= current_time <= end_time:
                        return schedule.get('interval', 30)
                else:
                    if current_time >= start_time or current_time <= end_time:
                        return schedule.get('interval', 30)
        
        # 默认返回标准间隔
        return self.get_auto_collection_intervals().get('full_scrape', 30)
    
    def get_enabled_platforms(self) -> List[str]:
        """获取启用的平台列表"""
        enabled_platforms = []
        for platform_name, config in self.platform_configs.items():
            if config.enabled:
                enabled_platforms.append(platform_name)
        return sorted(enabled_platforms, key=lambda p: self.platform_configs[p].priority)
    
    def get_platform_config(self, platform: str) -> Optional[PlatformConfig]:
        """获取指定平台的配置"""
        return self.platform_configs.get(platform)
    
    def update_platform_config(self, platform: str, config: PlatformConfig) -> bool:
        """更新平台配置"""
        try:
            self.platform_configs[platform] = config
            return self.save_config()
        except Exception as e:
            logger.error(f"更新平台配置失败: {e}")
            return False
    
    def is_content_generation_enabled(self) -> bool:
        """检查是否启用自动内容生成"""
        return self.config.get('content_generation', {}).get('auto_generate', True)
    
    def get_content_generation_config(self) -> Dict:
        """获取内容生成配置"""
        return self.config.get('content_generation', {
            'auto_generate': True,
            'generation_mode': 'immediate',
            'batch_size': 20,
            'retry_failed': True,
            'filters': {
                'min_heat_value': 1000,
                'exclude_categories': [],
                'include_platforms': ['weibo', 'zhihu', 'baidu']
            }
        })
    
    def is_auto_cleanup_enabled(self) -> bool:
        """检查是否启用自动清理"""
        return self.config.get('data_management', {}).get('auto_cleanup', True)
    
    def get_retention_days(self) -> int:
        """获取数据保留天数"""
        return self.config.get('data_management', {}).get('retention_days', 30)
    
    def get_cleanup_time(self) -> str:
        """获取清理时间"""
        return self.config.get('data_management', {}).get('cleanup_time', '02:00')
    
    def is_monitoring_enabled(self) -> bool:
        """检查是否启用监控"""
        return self.config.get('monitoring', {}).get('enable_stats', True)
    
    def should_alert_on_failure(self) -> bool:
        """检查是否在失败时发出警报"""
        return self.config.get('monitoring', {}).get('alert_on_failure', True)
    
    def get_success_rate_threshold(self) -> float:
        """获取成功率阈值"""
        return self.config.get('monitoring', {}).get('success_rate_threshold', 80.0)
    
    def update_collection_stats(self, platform: str, success: bool, items_count: int = 0):
        """更新采集统计"""
        self.stats.update_stats(success, items_count)
        
        if self.is_monitoring_enabled():
            logger.info(f"平台 {platform} 采集{'成功' if success else '失败'}，获取 {items_count} 条数据")
            
            # 检查成功率阈值
            if (self.stats.success_rate < self.get_success_rate_threshold() and 
                self.stats.total_collections > 10 and 
                self.should_alert_on_failure()):
                logger.warning(f"采集成功率过低: {self.stats.success_rate:.1f}% < {self.get_success_rate_threshold()}%")
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            'total_collections': self.stats.total_collections,
            'successful_collections': self.stats.successful_collections,
            'failed_collections': self.stats.failed_collections,
            'total_items_collected': self.stats.total_items_collected,
            'success_rate': round(self.stats.success_rate, 2),
            'last_collection_time': self.stats.last_collection_time.isoformat() if self.stats.last_collection_time else None,
            'enabled_platforms': self.get_enabled_platforms(),
            'current_mode': self.get_collection_mode().value,
            'auto_collection_enabled': self.is_auto_collection_enabled(),
            'content_generation_enabled': self.is_content_generation_enabled(),
            'monitoring_enabled': self.is_monitoring_enabled()
        }
    
    def validate_config(self) -> Dict[str, List[str]]:
        """验证配置"""
        errors = []
        warnings = []
        
        # 检查基础配置
        if not self.config:
            errors.append("配置文件为空")
            return {'errors': errors, 'warnings': warnings}
        
        # 检查平台配置
        if not self.platform_configs:
            warnings.append("没有配置任何平台")
        else:
            enabled_count = len(self.get_enabled_platforms())
            if enabled_count == 0:
                warnings.append("没有启用任何平台")
            elif enabled_count == 1:
                warnings.append("只启用了一个平台，建议启用多个平台以提高数据覆盖度")
        
        # 检查采集间隔
        intervals = self.get_auto_collection_intervals()
        if intervals.get('quick_scrape', 0) < 1:
            errors.append("快速采集间隔不能少于1分钟")
        if intervals.get('quick_scrape', 0) > intervals.get('full_scrape', 30):
            warnings.append("快速采集间隔大于完整采集间隔")
        
        # 检查内容生成配置
        content_config = self.get_content_generation_config()
        if content_config.get('batch_size', 0) <= 0:
            errors.append("内容生成批处理大小必须大于0")
        
        return {'errors': errors, 'warnings': warnings}
    
    def _create_default_config(self):
        """创建默认配置"""
        self.config = {
            'mode': 'auto',
            'auto_collection': {
                'enabled': True,
                'intervals': {
                    'quick_scrape': 5,
                    'full_scrape': 30,
                    'deep_scrape': 120
                },
                'schedules': [
                    {
                        'name': 'peak_hours',
                        'enabled': True,
                        'time_range': ['08:00', '22:00'],
                        'interval': 5,
                        'description': '高峰时段快速采集'
                    },
                    {
                        'name': 'off_hours',
                        'enabled': True,
                        'time_range': ['22:00', '08:00'],
                        'interval': 30,
                        'description': '非高峰时段常规采集'
                    }
                ]
            },
            'manual_collection': {
                'enabled': True,
                'immediate_execution': True,
                'batch_size': 100,
                'timeout': 300
            },
            'content_generation': {
                'auto_generate': True,
                'generation_mode': 'immediate',
                'batch_size': 20,
                'retry_failed': True
            },
            'data_management': {
                'auto_cleanup': True,
                'retention_days': 30,
                'cleanup_time': '02:00'
            },
            'monitoring': {
                'enable_stats': True,
                'alert_on_failure': True,
                'success_rate_threshold': 80.0
            }
        }
        
        # 默认平台配置
        default_platforms = ['weibo', 'xiaohongshu', 'zhihu', 'toutiao', 'baidu', 'netease', 'sina', 'bilibili']
        for platform in default_platforms:
            self.platform_configs[platform] = PlatformConfig()
        
        self.save_config()

# 全局实例
collection_manager = CollectionManager()