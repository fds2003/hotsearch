"""
告警管理模块
提供基于规则的告警检测和通知功能
"""

import time
import logging
import asyncio
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass
from enum import Enum
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class AlertLevel(Enum):
    """告警级别"""
    INFO = "info"
    WARNING = "warning"  
    CRITICAL = "critical"


class AlertStatus(Enum):
    """告警状态"""
    ACTIVE = "active"
    RESOLVED = "resolved"
    SUPPRESSED = "suppressed"


@dataclass
class AlertRule:
    """告警规则"""
    name: str
    condition: Callable[[Dict[str, Any]], bool]
    level: AlertLevel
    message_template: str
    cooldown_seconds: int = 300  # 冷却时间，防止重复告警
    description: str = ""
    enabled: bool = True
    
    def evaluate(self, metrics: Dict[str, Any]) -> bool:
        """评估规则是否触发"""
        if not self.enabled:
            return False
        try:
            return self.condition(metrics)
        except Exception as e:
            logger.error(f"告警规则 {self.name} 评估失败: {e}")
            return False


@dataclass
class Alert:
    """告警实例"""
    rule_name: str
    level: AlertLevel
    message: str
    status: AlertStatus
    created_at: float
    resolved_at: Optional[float] = None
    last_updated: float = None
    count: int = 1
    details: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.last_updated is None:
            self.last_updated = self.created_at
        if self.details is None:
            self.details = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "rule_name": self.rule_name,
            "level": self.level.value,
            "message": self.message,
            "status": self.status.value,
            "created_at": self.created_at,
            "resolved_at": self.resolved_at,
            "last_updated": self.last_updated,
            "count": self.count,
            "duration_seconds": (
                (self.resolved_at or time.time()) - self.created_at
            ),
            "created_datetime": datetime.fromtimestamp(self.created_at).isoformat(),
            "details": self.details
        }


class AlertNotifier:
    """告警通知器基类"""
    
    async def send_alert(self, alert: Alert) -> bool:
        """发送告警通知"""
        raise NotImplementedError
    
    async def send_resolution(self, alert: Alert) -> bool:
        """发送告警解除通知"""
        raise NotImplementedError


class LogAlertNotifier(AlertNotifier):
    """日志告警通知器"""
    
    async def send_alert(self, alert: Alert) -> bool:
        """记录告警到日志"""
        level_map = {
            AlertLevel.INFO: logging.INFO,
            AlertLevel.WARNING: logging.WARNING,
            AlertLevel.CRITICAL: logging.CRITICAL
        }
        
        logger.log(
            level_map.get(alert.level, logging.WARNING),
            f"ALERT [{alert.level.value.upper()}] {alert.rule_name}: {alert.message}"
        )
        return True
    
    async def send_resolution(self, alert: Alert) -> bool:
        """记录告警解除到日志"""
        logger.info(f"RESOLVED [{alert.level.value.upper()}] {alert.rule_name}: {alert.message}")
        return True


class WebhookAlertNotifier(AlertNotifier):
    """Webhook告警通知器"""
    
    def __init__(self, webhook_url: str, timeout: int = 30):
        self.webhook_url = webhook_url
        self.timeout = timeout
    
    async def send_alert(self, alert: Alert) -> bool:
        """发送告警到Webhook"""
        try:
            import httpx
            
            payload = {
                "alert_type": "alert",
                "rule_name": alert.rule_name,
                "level": alert.level.value,
                "message": alert.message,
                "status": alert.status.value,
                "timestamp": alert.created_at,
                "details": alert.details
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json=payload,
                    timeout=self.timeout
                )
                
                if response.status_code == 200:
                    logger.debug(f"告警通知发送成功: {alert.rule_name}")
                    return True
                else:
                    logger.error(f"告警通知发送失败: {response.status_code}")
                    return False
                    
        except Exception as e:
            logger.error(f"发送Webhook告警失败: {e}")
            return False
    
    async def send_resolution(self, alert: Alert) -> bool:
        """发送告警解除到Webhook"""
        try:
            import httpx
            
            payload = {
                "alert_type": "resolution",
                "rule_name": alert.rule_name,
                "level": alert.level.value,
                "message": alert.message,
                "status": alert.status.value,
                "created_at": alert.created_at,
                "resolved_at": alert.resolved_at,
                "duration": alert.resolved_at - alert.created_at,
                "details": alert.details
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json=payload,
                    timeout=self.timeout
                )
                
                if response.status_code == 200:
                    logger.debug(f"告警解除通知发送成功: {alert.rule_name}")
                    return True
                else:
                    logger.error(f"告警解除通知发送失败: {response.status_code}")
                    return False
                    
        except Exception as e:
            logger.error(f"发送Webhook告警解除失败: {e}")
            return False


class AlertManager:
    """告警管理器"""
    
    def __init__(self):
        self.rules: Dict[str, AlertRule] = {}
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []
        self.notifiers: List[AlertNotifier] = []
        self.last_check_time: Optional[float] = None
        self.cooldown_cache: Dict[str, float] = {}  # 规则名 -> 最后触发时间
        
        # 默认使用日志通知器
        self.add_notifier(LogAlertNotifier())
        
        # 设置默认告警规则
        self._setup_default_rules()
    
    def _setup_default_rules(self):
        """设置默认告警规则"""
        # 系统资源告警
        self.add_rule(AlertRule(
            name="high_memory_usage",
            condition=lambda m: m.get("system_stats", {}).get("memory_percent", 0) > 85,
            level=AlertLevel.WARNING,
            message_template="系统内存使用率过高: {memory_percent:.1f}%",
            cooldown_seconds=300,
            description="内存使用率超过85%"
        ))
        
        self.add_rule(AlertRule(
            name="high_cpu_usage",
            condition=lambda m: m.get("system_stats", {}).get("cpu_percent", 0) > 80,
            level=AlertLevel.WARNING,
            message_template="系统CPU使用率过高: {cpu_percent:.1f}%",
            cooldown_seconds=300,
            description="CPU使用率超过80%"
        ))
        
        self.add_rule(AlertRule(
            name="high_disk_usage",
            condition=lambda m: m.get("system_stats", {}).get("disk_percent", 0) > 90,
            level=AlertLevel.CRITICAL,
            message_template="系统磁盘使用率过高: {disk_percent:.1f}%",
            cooldown_seconds=600,
            description="磁盘使用率超过90%"
        ))
        
        # 爬虫成功率告警
        self.add_rule(AlertRule(
            name="low_scraper_success_rate",
            condition=lambda m: self._check_scraper_success_rate(m) < 0.5,
            level=AlertLevel.CRITICAL,
            message_template="爬虫成功率过低: {success_rate:.1%}",
            cooldown_seconds=600,
            description="爬虫成功率低于50%"
        ))
        
        # 数据库响应时间告警  
        self.add_rule(AlertRule(
            name="slow_database_queries",
            condition=lambda m: self._check_database_response_time(m) > 1.0,
            level=AlertLevel.WARNING,
            message_template="数据库查询响应缓慢: {avg_response_time:.2f}s",
            cooldown_seconds=300,
            description="数据库平均响应时间超过1秒"
        ))
        
        # 缓存命中率告警
        self.add_rule(AlertRule(
            name="low_cache_hit_rate",
            condition=lambda m: self._check_cache_hit_rate(m) < 30,
            level=AlertLevel.WARNING,
            message_template="缓存命中率过低: {hit_rate:.1f}%",
            cooldown_seconds=300,
            description="缓存命中率低于30%"
        ))
    
    def _check_scraper_success_rate(self, metrics: Dict[str, Any]) -> float:
        """检查爬虫成功率"""
        scraper_metric = metrics.get("scraper_success_rate", {})
        if isinstance(scraper_metric, dict):
            labels = scraper_metric.get("labels", {})
            if labels:
                # 计算平均成功率
                rates = list(labels.values())
                return sum(rates) / len(rates) if rates else 0
            return scraper_metric.get("value", 0)
        return 0
    
    def _check_database_response_time(self, metrics: Dict[str, Any]) -> float:
        """检查数据库响应时间"""
        db_metric = metrics.get("database_query_duration", {})
        if isinstance(db_metric, dict):
            stats = db_metric.get("stats", {})
            return stats.get("avg", 0)
        return 0
    
    def _check_cache_hit_rate(self, metrics: Dict[str, Any]) -> float:
        """检查缓存命中率"""
        cache_metric = metrics.get("cache_hit_rate", {})
        if isinstance(cache_metric, dict):
            return cache_metric.get("value", 0)
        return 0
    
    def add_rule(self, rule: AlertRule):
        """添加告警规则"""
        self.rules[rule.name] = rule
        logger.info(f"添加告警规则: {rule.name}")
    
    def remove_rule(self, rule_name: str) -> bool:
        """移除告警规则"""
        if rule_name in self.rules:
            del self.rules[rule_name]
            logger.info(f"移除告警规则: {rule_name}")
            return True
        return False
    
    def enable_rule(self, rule_name: str, enabled: bool = True):
        """启用/禁用告警规则"""
        if rule_name in self.rules:
            self.rules[rule_name].enabled = enabled
            status = "启用" if enabled else "禁用"
            logger.info(f"{status}告警规则: {rule_name}")
    
    def add_notifier(self, notifier: AlertNotifier):
        """添加通知器"""
        self.notifiers.append(notifier)
        logger.info(f"添加告警通知器: {type(notifier).__name__}")
    
    async def evaluate_rules(self, metrics: Dict[str, Any]) -> List[Alert]:
        """评估所有告警规则"""
        self.last_check_time = time.time()
        new_alerts = []
        resolved_alerts = []
        
        # 评估每个规则
        for rule_name, rule in self.rules.items():
            try:
                # 检查冷却时间
                last_trigger = self.cooldown_cache.get(rule_name, 0)
                if time.time() - last_trigger < rule.cooldown_seconds:
                    continue
                
                # 评估规则条件
                if rule.evaluate(metrics):
                    # 规则触发
                    if rule_name in self.active_alerts:
                        # 更新现有告警
                        alert = self.active_alerts[rule_name]
                        alert.count += 1
                        alert.last_updated = time.time()
                    else:
                        # 创建新告警
                        message = rule.message_template.format(
                            **metrics.get("system_stats", {}),
                            success_rate=self._check_scraper_success_rate(metrics),
                            avg_response_time=self._check_database_response_time(metrics),
                            hit_rate=self._check_cache_hit_rate(metrics)
                        )
                        
                        alert = Alert(
                            rule_name=rule_name,
                            level=rule.level,
                            message=message,
                            status=AlertStatus.ACTIVE,
                            created_at=time.time(),
                            details={"metrics_snapshot": metrics}
                        )
                        
                        self.active_alerts[rule_name] = alert
                        self.alert_history.append(alert)
                        new_alerts.append(alert)
                        
                        # 更新冷却时间
                        self.cooldown_cache[rule_name] = time.time()
                
                else:
                    # 规则未触发，检查是否需要解除告警
                    if rule_name in self.active_alerts:
                        alert = self.active_alerts[rule_name]
                        alert.status = AlertStatus.RESOLVED
                        alert.resolved_at = time.time()
                        alert.last_updated = time.time()
                        
                        resolved_alerts.append(alert)
                        del self.active_alerts[rule_name]
                        
            except Exception as e:
                logger.error(f"评估告警规则 {rule_name} 失败: {e}")
        
        # 发送通知
        await self._send_notifications(new_alerts, resolved_alerts)
        
        return new_alerts + resolved_alerts
    
    async def _send_notifications(self, new_alerts: List[Alert], resolved_alerts: List[Alert]):
        """发送通知"""
        tasks = []
        
        # 发送新告警通知
        for alert in new_alerts:
            for notifier in self.notifiers:
                tasks.append(notifier.send_alert(alert))
        
        # 发送告警解除通知
        for alert in resolved_alerts:
            for notifier in self.notifiers:
                tasks.append(notifier.send_resolution(alert))
        
        # 并发执行所有通知
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            success_count = sum(1 for r in results if r is True)
            logger.debug(f"通知发送完成: {success_count}/{len(tasks)} 成功")
    
    def get_active_alerts(self) -> List[Dict[str, Any]]:
        """获取活跃告警"""
        return [alert.to_dict() for alert in self.active_alerts.values()]
    
    def get_alert_history(self, hours: int = 24) -> List[Dict[str, Any]]:
        """获取告警历史"""
        cutoff_time = time.time() - (hours * 3600)
        recent_alerts = [
            alert for alert in self.alert_history
            if alert.created_at >= cutoff_time
        ]
        return [alert.to_dict() for alert in recent_alerts]
    
    def get_alert_statistics(self) -> Dict[str, Any]:
        """获取告警统计"""
        now = time.time()
        last_24h = now - 86400
        last_7d = now - 604800
        
        # 24小时内的告警
        alerts_24h = [a for a in self.alert_history if a.created_at >= last_24h]
        alerts_7d = [a for a in self.alert_history if a.created_at >= last_7d]
        
        # 按级别统计
        level_stats_24h = {}
        level_stats_7d = {}
        
        for level in AlertLevel:
            level_stats_24h[level.value] = len([a for a in alerts_24h if a.level == level])
            level_stats_7d[level.value] = len([a for a in alerts_7d if a.level == level])
        
        return {
            "active_alerts_count": len(self.active_alerts),
            "total_rules": len(self.rules),
            "enabled_rules": len([r for r in self.rules.values() if r.enabled]),
            "alerts_24h": len(alerts_24h),
            "alerts_7d": len(alerts_7d),
            "level_stats_24h": level_stats_24h,
            "level_stats_7d": level_stats_7d,
            "last_check_time": self.last_check_time,
            "last_check_datetime": (
                datetime.fromtimestamp(self.last_check_time).isoformat()
                if self.last_check_time else None
            )
        }
    
    def silence_alert(self, rule_name: str, duration_seconds: int = 3600):
        """静默告警"""
        if rule_name in self.active_alerts:
            self.active_alerts[rule_name].status = AlertStatus.SUPPRESSED
            self.cooldown_cache[rule_name] = time.time() + duration_seconds
            logger.info(f"告警 {rule_name} 已静默 {duration_seconds} 秒")
    
    def acknowledge_alert(self, rule_name: str):
        """确认告警"""
        if rule_name in self.active_alerts:
            alert = self.active_alerts[rule_name]
            alert.details["acknowledged"] = True
            alert.details["acknowledged_at"] = time.time()
            alert.last_updated = time.time()
            logger.info(f"告警 {rule_name} 已确认")


# 全局告警管理器实例
_alert_manager: Optional[AlertManager] = None


def get_alert_manager() -> AlertManager:
    """获取全局告警管理器"""
    global _alert_manager
    if _alert_manager is None:
        _alert_manager = AlertManager()
        logger.info("全局告警管理器已初始化")
    
    return _alert_manager


def init_alert_manager(webhook_url: str = None) -> AlertManager:
    """初始化告警管理器"""
    manager = get_alert_manager()
    
    # 添加Webhook通知器
    if webhook_url:
        manager.add_notifier(WebhookAlertNotifier(webhook_url))
    
    return manager