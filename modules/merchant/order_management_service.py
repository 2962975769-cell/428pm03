"""
商家端 - 订单管理服务模块
实现订单接单、备餐、出餐等状态管理功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from decimal import Decimal

from models import Order, OrderStatus

class MerchantOrderService:
    def __init__(self, order_service: Any = None):
        self._order_service = order_service
        self._merchant_orders: Dict[str, List[str]] = {}
    
    def link_order_service(self, order_service: Any):
        self._order_service = order_service
    
    def record_merchant_order(self, merchant_id: str, order_id: str):
        if merchant_id not in self._merchant_orders:
            self._merchant_orders[merchant_id] = []
        self._merchant_orders[merchant_id].append(order_id)
    
    def get_merchant_orders(
        self,
        merchant_id: str,
        status: Optional[OrderStatus] = None,
        page: int = 1,
        page_size: int = 10
    ) -> Dict[str, Any]:
        if not self._order_service:
            return {
                'success': False,
                'message': '订单服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        order_ids = self._merchant_orders.get(merchant_id, [])
        
        orders = []
        for order_id in order_ids:
            order_result = self._order_service.get_order(order_id)
            if order_result['success']:
                order_data = order_result['data']
                if status is None or order_data['status'] == status.value:
                    orders.append(order_data)
        
        orders.sort(key=lambda x: x['created_at'], reverse=True)
        
        total = len(orders)
        start = (page - 1) * page_size
        end = start + page_size
        paginated_orders = orders[start:end]
        
        stats = self._get_order_stats(merchant_id)
        
        return {
            'success': True,
            'data': {
                'orders': paginated_orders,
                'stats': stats,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def confirm_order(self, merchant_id: str, order_id: str) -> Dict[str, Any]:
        if not self._order_service:
            return {
                'success': False,
                'message': '订单服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        order_result = self._order_service.get_order(order_id)
        if not order_result['success']:
            return order_result
        
        order_data = order_result['data']
        if order_data['merchant_id'] != merchant_id:
            return {
                'success': False,
                'message': '无权限操作此订单',
                'code': 'PERMISSION_DENIED'
            }
        
        if order_data['status'] != OrderStatus.PAID.value:
            return {
                'success': False,
                'message': '只有已支付的订单可以接单',
                'code': 'INVALID_STATUS'
            }
        
        return self._order_service.update_order_status(
            order_id,
            OrderStatus.MERCHANT_CONFIRMED,
            merchant_id,
            'merchant'
        )
    
    def start_preparing(self, merchant_id: str, order_id: str) -> Dict[str, Any]:
        if not self._order_service:
            return {
                'success': False,
                'message': '订单服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        order_result = self._order_service.get_order(order_id)
        if not order_result['success']:
            return order_result
        
        order_data = order_result['data']
        if order_data['merchant_id'] != merchant_id:
            return {
                'success': False,
                'message': '无权限操作此订单',
                'code': 'PERMISSION_DENIED'
            }
        
        if order_data['status'] != OrderStatus.MERCHANT_CONFIRMED.value:
            return {
                'success': False,
                'message': '只有已接单的订单可以开始备餐',
                'code': 'INVALID_STATUS'
            }
        
        return self._order_service.update_order_status(
            order_id,
            OrderStatus.PREPARING,
            merchant_id,
            'merchant'
        )
    
    def ready_for_pickup(self, merchant_id: str, order_id: str) -> Dict[str, Any]:
        if not self._order_service:
            return {
                'success': False,
                'message': '订单服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        order_result = self._order_service.get_order(order_id)
        if not order_result['success']:
            return order_result
        
        order_data = order_result['data']
        if order_data['merchant_id'] != merchant_id:
            return {
                'success': False,
                'message': '无权限操作此订单',
                'code': 'PERMISSION_DENIED'
            }
        
        if order_data['status'] != OrderStatus.PREPARING.value:
            return {
                'success': False,
                'message': '只有备餐中的订单可以标记为待取餐',
                'code': 'INVALID_STATUS'
            }
        
        return self._order_service.update_order_status(
            order_id,
            OrderStatus.READY_FOR_PICKUP,
            merchant_id,
            'merchant'
        )
    
    def cancel_order(
        self,
        merchant_id: str,
        order_id: str,
        reason: str
    ) -> Dict[str, Any]:
        if not self._order_service:
            return {
                'success': False,
                'message': '订单服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        order_result = self._order_service.get_order(order_id)
        if not order_result['success']:
            return order_result
        
        order_data = order_result['data']
        if order_data['merchant_id'] != merchant_id:
            return {
                'success': False,
                'message': '无权限操作此订单',
                'code': 'PERMISSION_DENIED'
            }
        
        cancelable_statuses = [
            OrderStatus.PAID.value,
            OrderStatus.MERCHANT_CONFIRMED.value
        ]
        
        if order_data['status'] not in cancelable_statuses:
            return {
                'success': False,
                'message': '当前订单状态不可取消',
                'code': 'CANCEL_NOT_ALLOWED'
            }
        
        return self._order_service.update_order_status(
            order_id,
            OrderStatus.CANCELLED,
            merchant_id,
            'merchant'
        )
    
    def get_order_detail(self, merchant_id: str, order_id: str) -> Dict[str, Any]:
        if not self._order_service:
            return {
                'success': False,
                'message': '订单服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        order_result = self._order_service.get_order(order_id)
        if not order_result['success']:
            return order_result
        
        order_data = order_result['data']
        if order_data['merchant_id'] != merchant_id:
            return {
                'success': False,
                'message': '无权限查看此订单',
                'code': 'PERMISSION_DENIED'
            }
        
        return {
            'success': True,
            'data': order_data
        }
    
    def _get_order_stats(self, merchant_id: str) -> Dict[str, Any]:
        if not self._order_service:
            return {}
        
        order_ids = self._merchant_orders.get(merchant_id, [])
        
        stats = {
            'total_orders': 0,
            'pending_orders': 0,
            'preparing_orders': 0,
            'completed_orders': 0,
            'cancelled_orders': 0,
            'today_orders': 0,
            'today_revenue': Decimal('0'),
            'total_revenue': Decimal('0')
        }
        
        today = datetime.now().date()
        
        for order_id in order_ids:
            order_result = self._order_service.get_order(order_id)
            if order_result['success']:
                order_data = order_result['data']
                stats['total_orders'] += 1
                
                order_created_at = datetime.fromisoformat(order_data['created_at'])
                
                if order_created_at.date() == today:
                    stats['today_orders'] += 1
                    if order_data['status'] == OrderStatus.DELIVERED.value:
                        stats['today_revenue'] += Decimal(str(order_data['actual_amount']))
                
                if order_data['status'] in [OrderStatus.PAID.value, OrderStatus.MERCHANT_CONFIRMED.value]:
                    stats['pending_orders'] += 1
                elif order_data['status'] == OrderStatus.PREPARING.value:
                    stats['preparing_orders'] += 1
                elif order_data['status'] == OrderStatus.DELIVERED.value:
                    stats['completed_orders'] += 1
                    stats['total_revenue'] += Decimal(str(order_data['actual_amount']))
                elif order_data['status'] == OrderStatus.CANCELLED.value:
                    stats['cancelled_orders'] += 1
        
        return {
            'total_orders': stats['total_orders'],
            'pending_orders': stats['pending_orders'],
            'preparing_orders': stats['preparing_orders'],
            'completed_orders': stats['completed_orders'],
            'cancelled_orders': stats['cancelled_orders'],
            'today_orders': stats['today_orders'],
            'today_revenue': float(stats['today_revenue']),
            'total_revenue': float(stats['total_revenue'])
        }
    
    def get_today_orders(self, merchant_id: str) -> Dict[str, Any]:
        return self.get_merchant_orders(merchant_id, page=1, page_size=100)
