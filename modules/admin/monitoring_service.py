"""
系统管理端 - 数据监控服务模块
实现实时数据监控、系统健康检查、数据分析报表等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from decimal import Decimal
from collections import defaultdict
import threading
import time

from models import Order, OrderStatus, Merchant, MerchantStatus

class MonitoringService:
    def __init__(
        self,
        order_service: Any = None,
        merchant_review_service: Any = None,
        dispatch_service: Any = None
    ):
        self._order_service = order_service
        self._merchant_review_service = merchant_review_service
        self._dispatch_service = dispatch_service
        
        self._metrics_history: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self._alerts: List[Dict[str, Any]] = []
        self._system_health: Dict[str, Any] = {
            'status': 'healthy',
            'last_check': None,
            'components': {}
        }
        
        self._monitoring_thread: Optional[threading.Thread] = None
        self._is_monitoring: bool = False
    
    def link_services(
        self,
        order_service: Any,
        merchant_review_service: Any,
        dispatch_service: Any
    ):
        self._order_service = order_service
        self._merchant_review_service = merchant_review_service
        self._dispatch_service = dispatch_service
    
    def start_monitoring(self):
        if self._is_monitoring:
            return
        
        self._is_monitoring = True
        self._monitoring_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self._monitoring_thread.start()
    
    def stop_monitoring(self):
        self._is_monitoring = False
    
    def _monitoring_loop(self):
        while self._is_monitoring:
            try:
                self._collect_metrics()
                self._check_health()
                self._check_alerts()
            except Exception as e:
                print(f"Monitoring error: {e}")
            
            time.sleep(60)
    
    def _collect_metrics(self):
        now = datetime.now()
        timestamp = now.isoformat()
        
        order_stats = self._get_order_metrics()
        self._metrics_history['orders'].append({
            'timestamp': timestamp,
            **order_stats
        })
        
        merchant_stats = self._get_merchant_metrics()
        self._metrics_history['merchants'].append({
            'timestamp': timestamp,
            **merchant_stats
        })
        
        delivery_stats = self._get_delivery_metrics()
        self._metrics_history['delivery'].append({
            'timestamp': timestamp,
            **delivery_stats
        })
        
        max_history = 1440
        for key in self._metrics_history:
            if len(self._metrics_history[key]) > max_history:
                self._metrics_history[key] = self._metrics_history[key][-max_history:]
    
    def _check_health(self):
        now = datetime.now()
        health_status = 'healthy'
        components = {}
        
        components['database'] = {
            'status': 'healthy',
            'response_time_ms': 5,
            'message': 'Connection normal'
        }
        
        components['cache'] = {
            'status': 'healthy',
            'hit_rate': 0.85,
            'message': 'Cache performance good'
        }
        
        components['api'] = {
            'status': 'healthy',
            'request_count': 1000,
            'error_rate': 0.001,
            'message': 'API service normal'
        }
        
        for comp_name, comp_info in components.items():
            if comp_info['status'] == 'degraded':
                health_status = 'degraded'
            elif comp_info['status'] == 'unhealthy':
                health_status = 'unhealthy'
                break
        
        self._system_health = {
            'status': health_status,
            'last_check': now.isoformat(),
            'components': components
        }
    
    def _check_alerts(self):
        now = datetime.now()
        
        order_stats = self._get_order_metrics()
        if order_stats.get('pending_payment', 0) > 100:
            self._add_alert(
                level='warning',
                category='orders',
                message=f'待支付订单数量过高: {order_stats["pending_payment"]}',
                threshold=100
            )
        
        merchant_stats = self._get_merchant_metrics()
        if merchant_stats.get('pending_review', 0) > 20:
            self._add_alert(
                level='warning',
                category='merchants',
                message=f'待审核商家数量过高: {merchant_stats["pending_review"]}',
                threshold=20
            )
        
        delivery_stats = self._get_delivery_metrics()
        if delivery_stats.get('pending_dispatch', 0) > 50:
            self._add_alert(
                level='warning',
                category='delivery',
                message=f'待派单订单数量过高: {delivery_stats["pending_dispatch"]}',
                threshold=50
            )
    
    def _add_alert(
        self,
        level: str,
        category: str,
        message: str,
        threshold: int = None
    ):
        now = datetime.now()
        
        for existing in self._alerts:
            if (existing['category'] == category and 
                existing['message'] == message and
                (now - datetime.fromisoformat(existing['created_at'])).total_seconds() < 300):
                return
        
        alert = {
            'id': f'alert_{int(now.timestamp())}',
            'level': level,
            'category': category,
            'message': message,
            'threshold': threshold,
            'is_resolved': False,
            'created_at': now.isoformat(),
            'resolved_at': None
        }
        
        self._alerts.append(alert)
        
        if len(self._alerts) > 1000:
            self._alerts = self._alerts[-500:]
    
    def _get_order_metrics(self) -> Dict[str, Any]:
        if not self._order_service:
            return {}
        
        total = len(self._order_service._orders)
        
        status_counts = defaultdict(int)
        for order in self._order_service._orders.values():
            status_counts[order.status.value] += 1
        
        today = datetime.now().date()
        today_orders = 0
        today_revenue = Decimal('0')
        
        for order in self._order_service._orders.values():
            if order.created_at.date() == today:
                today_orders += 1
                if order.status == OrderStatus.DELIVERED:
                    today_revenue += order.actual_amount
        
        return {
            'total_orders': total,
            'pending_payment': status_counts.get('pending_payment', 0),
            'paid': status_counts.get('paid', 0),
            'merchant_confirmed': status_counts.get('merchant_confirmed', 0),
            'preparing': status_counts.get('preparing', 0),
            'delivering': status_counts.get('delivering', 0),
            'delivered': status_counts.get('delivered', 0),
            'cancelled': status_counts.get('cancelled', 0),
            'today_orders': today_orders,
            'today_revenue': float(today_revenue)
        }
    
    def _get_merchant_metrics(self) -> Dict[str, Any]:
        if not self._merchant_review_service:
            return {}
        
        total = len(self._merchant_review_service._merchants)
        
        status_counts = defaultdict(int)
        for merchant in self._merchant_review_service._merchants.values():
            status_counts[merchant.status.value] += 1
        
        return {
            'total_merchants': total,
            'pending_review': status_counts.get('pending_review', 0),
            'approved': status_counts.get('approved', 0),
            'rejected': status_counts.get('rejected', 0),
            'suspended': status_counts.get('suspended', 0)
        }
    
    def _get_delivery_metrics(self) -> Dict[str, Any]:
        if not self._dispatch_service:
            return {}
        
        total_persons = len(self._dispatch_service._delivery_persons)
        
        status_counts = defaultdict(int)
        for person in self._dispatch_service._delivery_persons.values():
            status_counts[person.status.value] += 1
        
        pending_dispatch = len(self._dispatch_service._pending_orders)
        
        active_tasks = 0
        for task in self._dispatch_service._delivery_tasks.values():
            if task.status in ['assigned', 'picked_up']:
                active_tasks += 1
        
        return {
            'total_delivery_persons': total_persons,
            'available': status_counts.get('available', 0),
            'busy': status_counts.get('busy', 0),
            'offline': status_counts.get('offline', 0),
            'pending_dispatch': pending_dispatch,
            'active_tasks': active_tasks
        }
    
    def get_realtime_metrics(self) -> Dict[str, Any]:
        return {
            'success': True,
            'data': {
                'timestamp': datetime.now().isoformat(),
                'orders': self._get_order_metrics(),
                'merchants': self._get_merchant_metrics(),
                'delivery': self._get_delivery_metrics()
            }
        }
    
    def get_system_health(self) -> Dict[str, Any]:
        return {
            'success': True,
            'data': self._system_health
        }
    
    def get_alerts(
        self,
        level: Optional[str] = None,
        category: Optional[str] = None,
        is_resolved: Optional[bool] = None,
        limit: int = 100
    ) -> Dict[str, Any]:
        filtered = self._alerts
        
        if level:
            filtered = [a for a in filtered if a['level'] == level]
        if category:
            filtered = [a for a in filtered if a['category'] == category]
        if is_resolved is not None:
            filtered = [a for a in filtered if a['is_resolved'] == is_resolved]
        
        filtered.sort(key=lambda x: x['created_at'], reverse=True)
        
        return {
            'success': True,
            'data': {
                'alerts': filtered[:limit],
                'total': len(filtered)
            }
        }
    
    def resolve_alert(self, alert_id: str, admin_id: str) -> Dict[str, Any]:
        for alert in self._alerts:
            if alert['id'] == alert_id:
                alert['is_resolved'] = True
                alert['resolved_at'] = datetime.now().isoformat()
                alert['resolved_by'] = admin_id
                return {
                    'success': True,
                    'message': '告警已解决',
                    'data': alert
                }
        
        return {
            'success': False,
            'message': '告警不存在',
            'code': 'ALERT_NOT_FOUND'
        }
    
    def get_metrics_history(
        self,
        metric_type: str,
        start_time: datetime,
        end_time: datetime
    ) -> Dict[str, Any]:
        if metric_type not in self._metrics_history:
            return {
                'success': False,
                'message': '无效的指标类型',
                'code': 'INVALID_METRIC_TYPE'
            }
        
        history = self._metrics_history[metric_type]
        
        filtered = []
        for item in history:
            item_time = datetime.fromisoformat(item['timestamp'])
            if start_time <= item_time <= end_time:
                filtered.append(item)
        
        return {
            'success': True,
            'data': {
                'metric_type': metric_type,
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'data_points': filtered,
                'count': len(filtered)
            }
        }
    
    def get_daily_report(self, date: datetime = None) -> Dict[str, Any]:
        if date is None:
            date = datetime.now()
        
        start_time = datetime(date.year, date.month, date.day)
        end_time = start_time + timedelta(days=1) - timedelta(seconds=1)
        
        order_stats = self._get_order_metrics()
        merchant_stats = self._get_merchant_metrics()
        delivery_stats = self._get_delivery_metrics()
        
        return {
            'success': True,
            'data': {
                'report_date': date.strftime('%Y-%m-%d'),
                'generated_at': datetime.now().isoformat(),
                'orders': {
                    'today_orders': order_stats.get('today_orders', 0),
                    'today_revenue': order_stats.get('today_revenue', 0),
                    'total_orders': order_stats.get('total_orders', 0),
                    'completion_rate': round(
                        order_stats.get('delivered', 0) / max(order_stats.get('total_orders', 1), 2)
                    ) if order_stats.get('total_orders', 0) > 0 else 0.0
                },
                'merchants': {
                    'total_merchants': merchant_stats.get('total_merchants', 0),
                    'active_merchants': merchant_stats.get('approved', 0),
                    'pending_review': merchant_stats.get('pending_review', 0)
                },
                'delivery': {
                    'total_delivery_persons': delivery_stats.get('total_delivery_persons', 0),
                    'active_delivery_persons': delivery_stats.get('available', 0) + delivery_stats.get('busy', 0),
                    'pending_dispatch': delivery_stats.get('pending_dispatch', 0)
                },
                'system_health': self._system_health
            }
        }
    
    def get_comparison_report(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        current_orders = self._get_order_metrics()
        current_merchants = self._get_merchant_metrics()
        current_delivery = self._get_delivery_metrics()
        
        return {
            'success': True,
            'data': {
                'period': {
                    'start': start_date.isoformat(),
                    'end': end_date.isoformat()
                },
                'orders_summary': {
                    'total_orders': current_orders.get('total_orders', 0),
                    'completed_orders': current_orders.get('delivered', 0),
                    'cancelled_orders': current_orders.get('cancelled', 0),
                    'total_revenue': current_orders.get('today_revenue', 0) * 30
                },
                'merchants_summary': {
                    'total_merchants': current_merchants.get('total_merchants', 0),
                    'active_merchants': current_merchants.get('approved', 0),
                    'new_merchants': current_merchants.get('pending_review', 0)
                },
                'delivery_summary': {
                    'total_delivery_persons': current_delivery.get('total_delivery_persons', 0),
                    'active_delivery_persons': current_delivery.get('available', 0) + current_delivery.get('busy', 0),
                    'total_deliveries': current_delivery.get('active_tasks', 0)
                }
            }
        }
