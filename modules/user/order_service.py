"""
用户端 - 订单服务模块
实现订单创建、查询、取消、评价等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from decimal import Decimal
from enum import Enum
import threading

from models import Order, OrderStatus, PaymentStatus, generate_id, generate_order_no

class OrderService:
    _instance: Optional['OrderService'] = None
    _lock: threading.Lock = threading.Lock()
    
    def __new__(cls) -> 'OrderService':
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._lock = threading.RLock()
        self._orders: Dict[str, Order] = {}
        self._order_no_map: Dict[str, str] = {}
        self._user_orders: Dict[str, List[str]] = {}
        
        self._initialized = True
    
    def create_order(
        self,
        user_id: str,
        merchant_id: str,
        address_id: str,
        items: List[Dict[str, Any]],
        total_amount: Decimal,
        discount_amount: Decimal,
        delivery_fee: Decimal,
        package_fee: Decimal,
        actual_amount: Decimal,
        remark: Optional[str] = None,
        coupon_id: Optional[str] = None,
        points_used: int = 0
    ) -> Dict[str, Any]:
        if not items:
            return {
                'success': False,
                'message': '订单商品不能为空',
                'code': 'EMPTY_ITEMS'
            }
        
        order_id = generate_id()
        order_no = generate_order_no()
        
        estimated_delivery_time = datetime.now() + timedelta(minutes=45)
        
        order = Order(
            id=order_id,
            order_no=order_no,
            user_id=user_id,
            merchant_id=merchant_id,
            delivery_id=None,
            address_id=address_id,
            total_amount=total_amount,
            discount_amount=discount_amount,
            delivery_fee=delivery_fee,
            package_fee=package_fee,
            actual_amount=actual_amount,
            status=OrderStatus.PENDING_PAYMENT,
            payment_status=PaymentStatus.PENDING,
            payment_method=None,
            payment_time=None,
            estimated_delivery_time=estimated_delivery_time,
            actual_delivery_time=None,
            remark=remark,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            items=items,
            coupon_id=coupon_id,
            points_used=points_used
        )
        
        self._orders[order_id] = order
        self._order_no_map[order_no] = order_id
        
        if user_id not in self._user_orders:
            self._user_orders[user_id] = []
        self._user_orders[user_id].append(order_id)
        
        return {
            'success': True,
            'message': '订单创建成功',
            'data': self._order_to_dict(order)
        }
    
    def get_order(self, order_id: str) -> Dict[str, Any]:
        order = self._orders.get(order_id)
        if not order:
            return {
                'success': False,
                'message': '订单不存在',
                'code': 'ORDER_NOT_FOUND'
            }
        
        return {
            'success': True,
            'data': self._order_to_dict(order)
        }
    
    def get_order_by_no(self, order_no: str) -> Dict[str, Any]:
        order_id = self._order_no_map.get(order_no)
        if not order_id:
            return {
                'success': False,
                'message': '订单不存在',
                'code': 'ORDER_NOT_FOUND'
            }
        
        return self.get_order(order_id)
    
    def get_user_orders(
        self,
        user_id: str,
        status: Optional[OrderStatus] = None,
        page: int = 1,
        page_size: int = 10
    ) -> Dict[str, Any]:
        order_ids = self._user_orders.get(user_id, [])
        
        orders = []
        for order_id in order_ids:
            order = self._orders.get(order_id)
            if order:
                if status is None or order.status == status:
                    orders.append(order)
        
        orders.sort(key=lambda x: x.created_at, reverse=True)
        
        total = len(orders)
        start = (page - 1) * page_size
        end = start + page_size
        paginated_orders = orders[start:end]
        
        return {
            'success': True,
            'data': {
                'orders': [self._order_to_dict(order) for order in paginated_orders],
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def cancel_order(self, order_id: str, user_id: str, reason: str) -> Dict[str, Any]:
        order = self._orders.get(order_id)
        if not order:
            return {
                'success': False,
                'message': '订单不存在',
                'code': 'ORDER_NOT_FOUND'
            }
        
        if order.user_id != user_id:
            return {
                'success': False,
                'message': '无权限操作此订单',
                'code': 'PERMISSION_DENIED'
            }
        
        cancelable_statuses = [
            OrderStatus.PENDING_PAYMENT,
            OrderStatus.PAID,
            OrderStatus.MERCHANT_CONFIRMED
        ]
        
        if order.status not in cancelable_statuses:
            return {
                'success': False,
                'message': '当前订单状态不可取消',
                'code': 'CANCEL_NOT_ALLOWED'
            }
        
        order.status = OrderStatus.CANCELLED
        order.updated_at = datetime.now()
        
        return {
            'success': True,
            'message': '订单已取消',
            'data': self._order_to_dict(order)
        }
    
    def confirm_receipt(self, order_id: str, user_id: str) -> Dict[str, Any]:
        order = self._orders.get(order_id)
        if not order:
            return {
                'success': False,
                'message': '订单不存在',
                'code': 'ORDER_NOT_FOUND'
            }
        
        if order.user_id != user_id:
            return {
                'success': False,
                'message': '无权限操作此订单',
                'code': 'PERMISSION_DENIED'
            }
        
        if order.status != OrderStatus.DELIVERING:
            return {
                'success': False,
                'message': '当前订单状态不可确认收货',
                'code': 'CONFIRM_NOT_ALLOWED'
            }
        
        order.status = OrderStatus.DELIVERED
        order.actual_delivery_time = datetime.now()
        order.updated_at = datetime.now()
        
        return {
            'success': True,
            'message': '确认收货成功',
            'data': self._order_to_dict(order)
        }
    
    def update_order_status(
        self,
        order_id: str,
        new_status: OrderStatus,
        updater_id: str,
        updater_role: str
    ) -> Dict[str, Any]:
        order = self._orders.get(order_id)
        if not order:
            return {
                'success': False,
                'message': '订单不存在',
                'code': 'ORDER_NOT_FOUND'
            }
        
        if updater_role == 'merchant':
            if order.merchant_id != updater_id:
                return {
                    'success': False,
                    'message': '无权限操作此订单',
                    'code': 'PERMISSION_DENIED'
                }
        
        elif updater_role == 'delivery':
            if order.delivery_id and order.delivery_id != updater_id:
                return {
                    'success': False,
                    'message': '无权限操作此订单',
                    'code': 'PERMISSION_DENIED'
                }
        
        valid_transitions = self._get_valid_transitions(order.status)
        if new_status not in valid_transitions:
            return {
                'success': False,
                'message': '无效的订单状态转换',
                'code': 'INVALID_STATUS_TRANSITION'
            }
        
        order.status = new_status
        order.updated_at = datetime.now()
        
        return {
            'success': True,
            'message': '订单状态更新成功',
            'data': self._order_to_dict(order)
        }
    
    def process_payment_success(
        self,
        order_id: str,
        payment_method: str,
        payment_time: Optional[datetime] = None
    ) -> Dict[str, Any]:
        with self._lock:
            order = self._orders.get(order_id)
            if not order:
                return {
                    'success': False,
                    'message': '订单不存在',
                    'code': 'ORDER_NOT_FOUND'
                }
            
            if order.status != OrderStatus.PENDING_PAYMENT:
                return {
                    'success': False,
                    'message': '订单状态不允许支付',
                    'code': 'INVALID_ORDER_STATUS'
                }
            
            if order.payment_status != PaymentStatus.PENDING:
                return {
                    'success': False,
                    'message': '订单支付状态异常',
                    'code': 'INVALID_PAYMENT_STATUS'
                }
            
            order.status = OrderStatus.PAID
            order.payment_status = PaymentStatus.SUCCESS
            order.payment_method = payment_method
            order.payment_time = payment_time or datetime.now()
            order.updated_at = datetime.now()
            
            return {
                'success': True,
                'message': '支付成功',
                'data': self._order_to_dict(order)
            }
    
    def process_payment_failed(
        self,
        order_id: str
    ) -> Dict[str, Any]:
        with self._lock:
            order = self._orders.get(order_id)
            if not order:
                return {
                    'success': False,
                    'message': '订单不存在',
                    'code': 'ORDER_NOT_FOUND'
                }
            
            if order.payment_status != PaymentStatus.PENDING:
                return {
                    'success': False,
                    'message': '订单支付状态异常',
                    'code': 'INVALID_PAYMENT_STATUS'
                }
            
            order.payment_status = PaymentStatus.FAILED
            order.updated_at = datetime.now()
            
            return {
                'success': True,
                'message': '支付失败',
                'data': self._order_to_dict(order)
            }
    
    def _get_valid_transitions(self, current_status: OrderStatus) -> List[OrderStatus]:
        transitions = {
            OrderStatus.PENDING_PAYMENT: [OrderStatus.PAID, OrderStatus.CANCELLED],
            OrderStatus.PAID: [OrderStatus.MERCHANT_CONFIRMED, OrderStatus.CANCELLED, OrderStatus.REFUNDED],
            OrderStatus.MERCHANT_CONFIRMED: [OrderStatus.PREPARING, OrderStatus.CANCELLED],
            OrderStatus.PREPARING: [OrderStatus.READY_FOR_PICKUP],
            OrderStatus.READY_FOR_PICKUP: [OrderStatus.PICKED_UP],
            OrderStatus.PICKED_UP: [OrderStatus.DELIVERING],
            OrderStatus.DELIVERING: [OrderStatus.DELIVERED],
            OrderStatus.DELIVERED: [OrderStatus.REFUNDED],
            OrderStatus.CANCELLED: [],
            OrderStatus.REFUNDED: []
        }
        return transitions.get(current_status, [])
    
    def get_order_timeline(self, order_id: str) -> Dict[str, Any]:
        order = self._orders.get(order_id)
        if not order:
            return {
                'success': False,
                'message': '订单不存在',
                'code': 'ORDER_NOT_FOUND'
            }
        
        timeline = []
        
        timeline.append({
            'status': OrderStatus.PENDING_PAYMENT.value,
            'status_display': '待支付',
            'time': order.created_at.isoformat(),
            'description': '订单已创建'
        })
        
        if order.payment_time:
            timeline.append({
                'status': OrderStatus.PAID.value,
                'status_display': '已支付',
                'time': order.payment_time.isoformat(),
                'description': '支付成功'
            })
        
        if order.status.value in ['merchant_confirmed', 'preparing', 'ready_for_pickup', 'picked_up', 'delivering', 'delivered']:
            timeline.append({
                'status': OrderStatus.MERCHANT_CONFIRMED.value,
                'status_display': '商家已接单',
                'time': order.updated_at.isoformat(),
                'description': '商家已接受订单'
            })
        
        if order.status.value in ['preparing', 'ready_for_pickup', 'picked_up', 'delivering', 'delivered']:
            timeline.append({
                'status': OrderStatus.PREPARING.value,
                'status_display': '备餐中',
                'time': order.updated_at.isoformat(),
                'description': '商家正在准备您的餐品'
            })
        
        if order.status.value in ['ready_for_pickup', 'picked_up', 'delivering', 'delivered']:
            timeline.append({
                'status': OrderStatus.READY_FOR_PICKUP.value,
                'status_display': '待取餐',
                'time': order.updated_at.isoformat(),
                'description': '餐品已准备好，等待骑手取餐'
            })
        
        if order.status.value in ['picked_up', 'delivering', 'delivered']:
            timeline.append({
                'status': OrderStatus.PICKED_UP.value,
                'status_display': '已取餐',
                'time': order.updated_at.isoformat(),
                'description': '骑手已取餐'
            })
        
        if order.status.value in ['delivering', 'delivered']:
            timeline.append({
                'status': OrderStatus.DELIVERING.value,
                'status_display': '配送中',
                'time': order.updated_at.isoformat(),
                'description': '骑手正在配送中'
            })
        
        if order.actual_delivery_time:
            timeline.append({
                'status': OrderStatus.DELIVERED.value,
                'status_display': '已送达',
                'time': order.actual_delivery_time.isoformat(),
                'description': '订单已送达'
            })
        
        return {
            'success': True,
            'data': {
                'order_id': order.id,
                'order_no': order.order_no,
                'current_status': order.status.value,
                'current_status_display': order.get_status_display(),
                'timeline': timeline
            }
        }
    
    def _order_to_dict(self, order: Order) -> Dict[str, Any]:
        return {
            'id': order.id,
            'order_no': order.order_no,
            'user_id': order.user_id,
            'merchant_id': order.merchant_id,
            'delivery_id': order.delivery_id,
            'address_id': order.address_id,
            'total_amount': float(order.total_amount),
            'discount_amount': float(order.discount_amount),
            'delivery_fee': float(order.delivery_fee),
            'package_fee': float(order.package_fee),
            'actual_amount': float(order.actual_amount),
            'status': order.status.value,
            'status_display': order.get_status_display(),
            'payment_status': order.payment_status.value,
            'payment_method': order.payment_method,
            'payment_time': order.payment_time.isoformat() if order.payment_time else None,
            'estimated_delivery_time': order.estimated_delivery_time.isoformat() if order.estimated_delivery_time else None,
            'actual_delivery_time': order.actual_delivery_time.isoformat() if order.actual_delivery_time else None,
            'remark': order.remark,
            'created_at': order.created_at.isoformat(),
            'updated_at': order.updated_at.isoformat(),
            'items': order.items,
            'coupon_id': order.coupon_id,
            'points_used': order.points_used
        }
