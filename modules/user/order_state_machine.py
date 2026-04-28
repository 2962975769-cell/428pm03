"""
订单状态机服务
实现订单状态的严格转换、状态流转日志、状态监听器等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Callable, TypeVar, Generic
from dataclasses import dataclass, field
from enum import Enum
import threading
from collections import defaultdict

from models import Order, OrderStatus, PaymentStatus, generate_id

T = TypeVar('T')
StateCallback = Callable[[str, OrderStatus, OrderStatus, Dict[str, Any]], None]

class StateTransitionError(Exception):
    """状态转换错误"""
    pass

class InvalidStateError(StateTransitionError):
    """无效状态错误"""
    pass

class StateLockedError(StateTransitionError):
    """状态被锁定错误"""
    pass

@dataclass
class StateTransitionRecord:
    record_id: str
    order_id: str
    from_status: OrderStatus
    to_status: OrderStatus
    transition_time: datetime
    triggered_by: str
    reason: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class OrderStateLock:
    order_id: str
    lock_holder: str
    lock_time: datetime
    expires_at: datetime
    reason: str

class OrderStateMachine:
    _instance: Optional['OrderStateMachine'] = None
    _lock: threading.Lock = threading.Lock()
    
    STATE_TRANSITIONS = {
        OrderStatus.PENDING_PAYMENT: {
            'allowed_to': {OrderStatus.PAID, OrderStatus.CANCELLED},
            'allowed_by': {'user', 'system'}
        },
        OrderStatus.PAID: {
            'allowed_to': {OrderStatus.MERCHANT_CONFIRMED, OrderStatus.CANCELLED, OrderStatus.REFUND_PROCESSING},
            'allowed_by': {'merchant', 'user', 'system'}
        },
        OrderStatus.MERCHANT_CONFIRMED: {
            'allowed_to': {OrderStatus.PREPARING, OrderStatus.CANCELLED},
            'allowed_by': {'merchant', 'system'}
        },
        OrderStatus.PREPARING: {
            'allowed_to': {OrderStatus.READY_FOR_PICKUP, OrderStatus.CANCELLED},
            'allowed_by': {'merchant', 'system'}
        },
        OrderStatus.READY_FOR_PICKUP: {
            'allowed_to': {OrderStatus.PICKED_UP, OrderStatus.CANCELLED},
            'allowed_by': {'delivery', 'system'}
        },
        OrderStatus.PICKED_UP: {
            'allowed_to': {OrderStatus.DELIVERING},
            'allowed_by': {'delivery', 'system'}
        },
        OrderStatus.DELIVERING: {
            'allowed_to': {OrderStatus.DELIVERED},
            'allowed_by': {'delivery', 'user', 'system'}
        },
        OrderStatus.DELIVERED: {
            'allowed_to': {OrderStatus.REFUND_PROCESSING},
            'allowed_by': {'user', 'system'}
        },
        OrderStatus.REFUND_PROCESSING: {
            'allowed_to': {OrderStatus.REFUNDED, OrderStatus.PAID},
            'allowed_by': {'system', 'merchant'}
        },
        OrderStatus.CANCELLED: {
            'allowed_to': set(),
            'allowed_by': set()
        },
        OrderStatus.REFUNDED: {
            'allowed_to': set(),
            'allowed_by': set()
        }
    }
    
    def __new__(cls) -> 'OrderStateMachine':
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
        self._transition_records: Dict[str, List[StateTransitionRecord]] = defaultdict(list)
        self._state_locks: Dict[str, OrderStateLock] = {}
        self._listeners: Dict[str, List[StateCallback]] = defaultdict(list)
        self._global_listeners: List[StateCallback] = []
        
        self._initialized = True
    
    def can_transition(
        self,
        current_status: OrderStatus,
        target_status: OrderStatus,
        actor_role: str
    ) -> Tuple[bool, Optional[str]]:
        if current_status not in self.STATE_TRANSITIONS:
            return False, f"未知的当前状态: {current_status}"
        
        rules = self.STATE_TRANSITIONS[current_status]
        
        if target_status not in rules['allowed_to']:
            return False, f"不允许从 {current_status.value} 转换到 {target_status.value}"
        
        if actor_role not in rules['allowed_by']:
            return False, f"角色 {actor_role} 无权执行此转换"
        
        return True, None
    
    def transition(
        self,
        order_id: str,
        current_status: OrderStatus,
        target_status: OrderStatus,
        actor_role: str,
        actor_id: Optional[str] = None,
        reason: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, Optional[str], Optional[StateTransitionRecord]]:
        with self._lock:
            if order_id in self._state_locks:
                lock = self._state_locks[order_id]
                if datetime.now() < lock.expires_at:
                    return False, f"订单状态被锁定: {lock.reason}", None
                else:
                    del self._state_locks[order_id]
            
            can_do, error_msg = self.can_transition(
                current_status, target_status, actor_role
            )
            
            if not can_do:
                return False, error_msg, None
            
            record = StateTransitionRecord(
                record_id=generate_id(),
                order_id=order_id,
                from_status=current_status,
                to_status=target_status,
                transition_time=datetime.now(),
                triggered_by=f"{actor_role}:{actor_id}" if actor_id else actor_role,
                reason=reason,
                metadata=metadata or {}
            )
            
            self._transition_records[order_id].append(record)
            
            self._notify_listeners(
                order_id, current_status, target_status,
                {
                    'actor_role': actor_role,
                    'actor_id': actor_id,
                    'reason': reason,
                    'metadata': metadata or {},
                    'transition_time': record.transition_time.isoformat()
                }
            )
            
            return True, None, record
    
    def lock_state(
        self,
        order_id: str,
        holder: str,
        reason: str,
        timeout_seconds: int = 60
    ) -> bool:
        with self._lock:
            if order_id in self._state_locks:
                lock = self._state_locks[order_id]
                if datetime.now() < lock.expires_at:
                    return False
            
            self._state_locks[order_id] = OrderStateLock(
                order_id=order_id,
                lock_holder=holder,
                lock_time=datetime.now(),
                expires_at=datetime.now() + timedelta(seconds=timeout_seconds),
                reason=reason
            )
            
            return True
    
    def unlock_state(self, order_id: str, holder: str) -> bool:
        with self._lock:
            if order_id not in self._state_locks:
                return True
            
            lock = self._state_locks[order_id]
            if lock.lock_holder != holder:
                return False
            
            del self._state_locks[order_id]
            return True
    
    def is_locked(self, order_id: str) -> Tuple[bool, Optional[OrderStateLock]]:
        with self._lock:
            if order_id in self._state_locks:
                lock = self._state_locks[order_id]
                if datetime.now() < lock.expires_at:
                    return True, lock
                else:
                    del self._state_locks[order_id]
            
            return False, None
    
    def get_transition_history(
        self,
        order_id: str,
        limit: Optional[int] = None
    ) -> List[StateTransitionRecord]:
        with self._lock:
            records = self._transition_records.get(order_id, [])
            if limit:
                return records[-limit:]
            return list(records)
    
    def get_allowed_transitions(
        self,
        current_status: OrderStatus,
        actor_role: str
    ) -> List[OrderStatus]:
        if current_status not in self.STATE_TRANSITIONS:
            return []
        
        rules = self.STATE_TRANSITIONS[current_status]
        
        if actor_role not in rules['allowed_by']:
            return []
        
        return list(rules['allowed_to'])
    
    def add_listener(
        self,
        callback: StateCallback,
        state_pattern: Optional[str] = None
    ):
        with self._lock:
            if state_pattern:
                self._listeners[state_pattern].append(callback)
            else:
                self._global_listeners.append(callback)
    
    def remove_listener(
        self,
        callback: StateCallback,
        state_pattern: Optional[str] = None
    ):
        with self._lock:
            if state_pattern and state_pattern in self._listeners:
                if callback in self._listeners[state_pattern]:
                    self._listeners[state_pattern].remove(callback)
            else:
                if callback in self._global_listeners:
                    self._global_listeners.remove(callback)
    
    def _notify_listeners(
        self,
        order_id: str,
        from_status: OrderStatus,
        to_status: OrderStatus,
        context: Dict[str, Any]
    ):
        for callback in self._global_listeners:
            try:
                callback(order_id, from_status, to_status, context)
            except Exception as e:
                print(f"[OrderStateMachine] Global listener error: {e}")
        
        transition_key = f"{from_status.value}:{to_status.value}"
        if transition_key in self._listeners:
            for callback in self._listeners[transition_key]:
                try:
                    callback(order_id, from_status, to_status, context)
                except Exception as e:
                    print(f"[OrderStateMachine] Listener error for {transition_key}: {e}")
        
        to_key = f"to:{to_status.value}"
        if to_key in self._listeners:
            for callback in self._listeners[to_key]:
                try:
                    callback(order_id, from_status, to_status, context)
                except Exception as e:
                    print(f"[OrderStateMachine] Listener error for {to_key}: {e}")
        
        from_key = f"from:{from_status.value}"
        if from_key in self._listeners:
            for callback in self._listeners[from_key]:
                try:
                    callback(order_id, from_status, to_status, context)
                except Exception as e:
                    print(f"[OrderStateMachine] Listener error for {from_key}: {e}")
    
    def validate_state_consistency(
        self,
        order: Order
    ) -> List[str]:
        issues = []
        
        if order.status not in self.STATE_TRANSITIONS:
            issues.append(f"无效的订单状态: {order.status}")
        
        if order.status == OrderStatus.PAID:
            if order.payment_status != PaymentStatus.SUCCESS:
                issues.append(f"订单状态为PAID但支付状态为{order.payment_status}")
            if not order.payment_time:
                issues.append("订单状态为PAID但没有支付时间")
        
        if order.status == OrderStatus.REFUNDED:
            if order.payment_status != PaymentStatus.REFUNDED:
                issues.append(f"订单状态为REFUNDED但支付状态为{order.payment_status}")
        
        if order.status == OrderStatus.DELIVERED:
            if not order.delivered_at:
                issues.append("订单状态为DELIVERED但没有送达时间")
        
        if order.status in {OrderStatus.PICKED_UP, OrderStatus.DELIVERING, OrderStatus.DELIVERED}:
            if not order.delivery_id:
                issues.append("订单已分配配送但没有配送员ID")
        
        return issues

def get_order_state_machine() -> OrderStateMachine:
    return OrderStateMachine()
