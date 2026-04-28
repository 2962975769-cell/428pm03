"""
退款服务模块
实现退款异步处理、退款回调、退款状态跟踪等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
import threading
import queue
import time
from decimal import Decimal
from collections import defaultdict

from models import Order, OrderStatus, PaymentStatus, generate_id

class RefundStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"

class RefundCallbackStatus(Enum):
    PENDING = "pending"
    DELIVERED = "delivered"
    RETRYING = "retrying"
    FAILED = "failed"

@dataclass
class RefundRecord:
    refund_id: str
    order_id: str
    original_transaction_id: str
    amount: Decimal
    reason: str
    status: RefundStatus
    created_at: datetime
    processed_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    failed_at: Optional[datetime] = None
    failure_reason: Optional[str] = None
    refund_transaction_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    retry_count: int = 0
    next_retry_at: Optional[datetime] = None

@dataclass
class RefundCallback:
    callback_id: str
    refund_id: str
    callback_url: str
    status: RefundCallbackStatus
    created_at: datetime
    delivered_at: Optional[datetime] = None
    retry_count: int = 0
    next_retry_at: Optional[datetime] = None
    last_error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

RefundCallbackHandler = Callable[[RefundRecord, bool, Optional[str]], None]

class RefundService:
    _instance: Optional['RefundService'] = None
    _lock: threading.Lock = threading.Lock()
    
    MAX_RETRY_COUNT = 5
    RETRY_DELAY_SECONDS = [60, 300, 900, 3600, 86400]
    CALLBACK_MAX_RETRY_COUNT = 10
    
    def __new__(cls) -> 'RefundService':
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
        self._refunds: Dict[str, RefundRecord] = {}
        self._order_refunds: Dict[str, List[str]] = defaultdict(list)
        
        self._callbacks: Dict[str, RefundCallback] = {}
        self._refund_callbacks: Dict[str, List[str]] = defaultdict(list)
        
        self._process_queue: queue.Queue = queue.Queue()
        self._callback_queue: queue.Queue = queue.Queue()
        
        self._callbacks_handlers: List[RefundCallbackHandler] = []
        
        self._worker_thread: Optional[threading.Thread] = None
        self._callback_worker_thread: Optional[threading.Thread] = None
        self._running = False
        
        self._order_service = None
        self._payment_service = None
        
        self._initialized = True
    
    def link_services(self, order_service: Any = None, payment_service: Any = None):
        with self._lock:
            if order_service:
                self._order_service = order_service
            if payment_service:
                self._payment_service = payment_service
    
    def start_processing(self):
        if self._running:
            return
        
        self._running = True
        
        self._worker_thread = threading.Thread(target=self._process_worker, daemon=True)
        self._worker_thread.start()
        
        self._callback_worker_thread = threading.Thread(target=self._callback_worker, daemon=True)
        self._callback_worker_thread.start()
    
    def stop_processing(self):
        self._running = False
    
    def _process_worker(self):
        while self._running:
            try:
                try:
                    refund_id = self._process_queue.get(timeout=1.0)
                    self._process_refund(refund_id)
                    self._process_queue.task_done()
                except queue.Empty:
                    pass
                
                self._process_pending_retries()
                
            except Exception as e:
                print(f"[RefundService] Worker error: {e}")
    
    def _callback_worker(self):
        while self._running:
            try:
                try:
                    callback_id = self._callback_queue.get(timeout=1.0)
                    self._process_callback(callback_id)
                    self._callback_queue.task_done()
                except queue.Empty:
                    pass
                
                self._process_pending_callback_retries()
                
            except Exception as e:
                print(f"[RefundService] Callback worker error: {e}")
    
    def create_refund(
        self,
        order_id: str,
        amount: Union[Decimal, float, str],
        reason: str,
        callback_url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        with self._lock:
            if self._order_service:
                order_result = self._order_service.get_order(order_id)
                if not order_result['success']:
                    return {
                        'success': False,
                        'message': '订单不存在',
                        'code': 'ORDER_NOT_FOUND'
                    }
                
                order_data = order_result['data']
                
                if order_data['status'] not in {OrderStatus.PAID.value, OrderStatus.DELIVERED.value}:
                    return {
                        'success': False,
                        'message': '只有已支付或已完成的订单才能退款',
                        'code': 'INVALID_ORDER_STATUS'
                    }
                
                if Decimal(str(amount)) > Decimal(str(order_data['actual_amount'])):
                    return {
                        'success': False,
                        'message': '退款金额不能大于订单实付金额',
                        'code': 'INVALID_REFUND_AMOUNT'
                    }
            else:
                print("[RefundService] Warning: OrderService not linked, skipping validation")
            
            refund_id = f"RF{generate_id()}"
            
            refund = RefundRecord(
                refund_id=refund_id,
                order_id=order_id,
                original_transaction_id=metadata.get('transaction_id', '') if metadata else '',
                amount=Decimal(str(amount)),
                reason=reason,
                status=RefundStatus.PENDING,
                created_at=datetime.now(),
                metadata=metadata or {}
            )
            
            self._refunds[refund_id] = refund
            self._order_refunds[order_id].append(refund_id)
            
            if callback_url:
                self._register_callback(refund_id, callback_url)
            
            self._process_queue.put(refund_id)
            
            return {
                'success': True,
                'message': '退款申请已创建，正在处理中',
                'data': self._refund_to_dict(refund)
            }
    
    def _register_callback(self, refund_id: str, callback_url: str):
        callback_id = f"CB{generate_id()}"
        
        callback = RefundCallback(
            callback_id=callback_id,
            refund_id=refund_id,
            callback_url=callback_url,
            status=RefundCallbackStatus.PENDING,
            created_at=datetime.now()
        )
        
        self._callbacks[callback_id] = callback
        self._refund_callbacks[refund_id].append(callback_id)
    
    def _process_refund(self, refund_id: str):
        with self._lock:
            refund = self._refunds.get(refund_id)
            if not refund:
                return
            
            if refund.status != RefundStatus.PENDING:
                return
            
            refund.status = RefundStatus.PROCESSING
            refund.processed_at = datetime.now()
        
        try:
            success, error_message = self._execute_refund(refund)
            
            with self._lock:
                refund = self._refunds.get(refund_id)
                if not refund:
                    return
                
                if success:
                    refund.status = RefundStatus.SUCCESS
                    refund.completed_at = datetime.now()
                    refund.refund_transaction_id = f"RT{generate_id()}"
                    
                    if self._order_service:
                        self._order_service.update_order_status(
                            order_id=refund.order_id,
                            new_status=OrderStatus.REFUNDED,
                            updater_role='system',
                            updater_id='refund_service'
                        )
                    
                    self._trigger_completion_handlers(refund, True, None)
                    
                    self._queue_callbacks(refund_id)
                    
                else:
                    if refund.retry_count < self.MAX_RETRY_COUNT:
                        refund.retry_count += 1
                        delay = self.RETRY_DELAY_SECONDS[min(refund.retry_count - 1, len(self.RETRY_DELAY_SECONDS) - 1)]
                        refund.next_retry_at = datetime.now() + timedelta(seconds=delay)
                        refund.status = RefundStatus.PENDING
                    else:
                        refund.status = RefundStatus.FAILED
                        refund.failed_at = datetime.now()
                        refund.failure_reason = error_message or '退款失败，已达最大重试次数'
                        
                        self._trigger_completion_handlers(refund, False, refund.failure_reason)
        
        except Exception as e:
            with self._lock:
                refund = self._refunds.get(refund_id)
                if refund:
                    if refund.retry_count < self.MAX_RETRY_COUNT:
                        refund.retry_count += 1
                        delay = self.RETRY_DELAY_SECONDS[min(refund.retry_count - 1, len(self.RETRY_DELAY_SECONDS) - 1)]
                        refund.next_retry_at = datetime.now() + timedelta(seconds=delay)
                        refund.status = RefundStatus.PENDING
                    else:
                        refund.status = RefundStatus.FAILED
                        refund.failed_at = datetime.now()
                        refund.failure_reason = f'处理异常: {str(e)}'
    
    def _execute_refund(self, refund: RefundRecord) -> Tuple[bool, Optional[str]]:
        print(f"[RefundService] Executing refund for order {refund.order_id}, amount: {refund.amount}")
        
        import random
        success = random.choice([True, True, True, False])
        
        if success:
            return True, None
        else:
            return False, "支付网关暂时不可用"
    
    def _process_pending_retries(self):
        with self._lock:
            now = datetime.now()
            for refund in self._refunds.values():
                if (refund.status == RefundStatus.PENDING and 
                    refund.next_retry_at and 
                    now >= refund.next_retry_at):
                    self._process_queue.put(refund.refund_id)
    
    def _queue_callbacks(self, refund_id: str):
        with self._lock:
            callback_ids = self._refund_callbacks.get(refund_id, [])
            for callback_id in callback_ids:
                self._callback_queue.put(callback_id)
    
    def _process_callback(self, callback_id: str):
        with self._lock:
            callback = self._callbacks.get(callback_id)
            if not callback:
                return
            
            refund = self._refunds.get(callback.refund_id)
            if not refund:
                return
        
        try:
            success = self._send_callback(callback, refund)
            
            with self._lock:
                callback = self._callbacks.get(callback_id)
                if callback:
                    if success:
                        callback.status = RefundCallbackStatus.DELIVERED
                        callback.delivered_at = datetime.now()
                    else:
                        if callback.retry_count < self.CALLBACK_MAX_RETRY_COUNT:
                            callback.retry_count += 1
                            callback.status = RefundCallbackStatus.RETRYING
                            callback.next_retry_at = datetime.now() + timedelta(
                                seconds=min(60 * (2 ** (callback.retry_count - 1)), 86400)
                            )
                        else:
                            callback.status = RefundCallbackStatus.FAILED
                            callback.last_error = '回调失败，已达最大重试次数'
        
        except Exception as e:
            with self._lock:
                callback = self._callbacks.get(callback_id)
                if callback:
                    if callback.retry_count < self.CALLBACK_MAX_RETRY_COUNT:
                        callback.retry_count += 1
                        callback.status = RefundCallbackStatus.RETRYING
                        callback.next_retry_at = datetime.now() + timedelta(
                            seconds=min(60 * (2 ** (callback.retry_count - 1)), 86400)
                        )
                    else:
                        callback.status = RefundCallbackStatus.FAILED
                        callback.last_error = f'回调异常: {str(e)}'
    
    def _send_callback(self, callback: RefundCallback, refund: RefundRecord) -> bool:
        print(f"[RefundService] Sending callback to {callback.callback_url} for refund {refund.refund_id}")
        
        import random
        return random.choice([True, True, True, False])
    
    def _process_pending_callback_retries(self):
        with self._lock:
            now = datetime.now()
            for callback in self._callbacks.values():
                if (callback.status in {RefundCallbackStatus.PENDING, RefundCallbackStatus.RETRYING} and 
                    callback.next_retry_at and 
                    now >= callback.next_retry_at):
                    self._callback_queue.put(callback.callback_id)
    
    def add_completion_handler(self, handler: RefundCallbackHandler):
        with self._lock:
            self._callbacks_handlers.append(handler)
    
    def remove_completion_handler(self, handler: RefundCallbackHandler):
        with self._lock:
            if handler in self._callbacks_handlers:
                self._callbacks_handlers.remove(handler)
    
    def _trigger_completion_handlers(
        self,
        refund: RefundRecord,
        success: bool,
        error: Optional[str]
    ):
        with self._lock:
            handlers = list(self._callbacks_handlers)
        
        for handler in handlers:
            try:
                handler(refund, success, error)
            except Exception as e:
                print(f"[RefundService] Handler error: {e}")
    
    def get_refund_status(self, refund_id: str) -> Dict[str, Any]:
        with self._lock:
            refund = self._refunds.get(refund_id)
            if not refund:
                return {
                    'success': False,
                    'message': '退款记录不存在',
                    'code': 'REFUND_NOT_FOUND'
                }
            
            return {
                'success': True,
                'data': self._refund_to_dict(refund)
            }
    
    def get_order_refunds(self, order_id: str) -> Dict[str, Any]:
        with self._lock:
            refund_ids = self._order_refunds.get(order_id, [])
            refunds = [self._refunds.get(rid) for rid in refund_ids if self._refunds.get(rid)]
            
            return {
                'success': True,
                'data': {
                    'order_id': order_id,
                    'refunds': [self._refund_to_dict(r) for r in refunds],
                    'total_refunded': sum(r.amount for r in refunds if r.status == RefundStatus.SUCCESS),
                    'count': len(refunds)
                }
            }
    
    def cancel_refund(self, refund_id: str, reason: str) -> Dict[str, Any]:
        with self._lock:
            refund = self._refunds.get(refund_id)
            if not refund:
                return {
                    'success': False,
                    'message': '退款记录不存在',
                    'code': 'REFUND_NOT_FOUND'
                }
            
            if refund.status not in {RefundStatus.PENDING, RefundStatus.PROCESSING}:
                return {
                    'success': False,
                    'message': f'当前退款状态{refund.status.value}无法取消',
                    'code': 'INVALID_REFUND_STATUS'
                }
            
            refund.status = RefundStatus.CANCELLED
            refund.metadata['cancellation_reason'] = reason
            
            return {
                'success': True,
                'message': '退款已取消',
                'data': self._refund_to_dict(refund)
            }
    
    def _refund_to_dict(self, refund: RefundRecord) -> Dict[str, Any]:
        return {
            'refund_id': refund.refund_id,
            'order_id': refund.order_id,
            'original_transaction_id': refund.original_transaction_id,
            'amount': float(refund.amount),
            'reason': refund.reason,
            'status': refund.status.value,
            'created_at': refund.created_at.isoformat(),
            'processed_at': refund.processed_at.isoformat() if refund.processed_at else None,
            'completed_at': refund.completed_at.isoformat() if refund.completed_at else None,
            'failed_at': refund.failed_at.isoformat() if refund.failed_at else None,
            'failure_reason': refund.failure_reason,
            'refund_transaction_id': refund.refund_transaction_id,
            'retry_count': refund.retry_count,
            'next_retry_at': refund.next_retry_at.isoformat() if refund.next_retry_at else None
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        with self._lock:
            status_counts = defaultdict(int)
            total_amount_by_status = defaultdict(Decimal)
            
            for refund in self._refunds.values():
                status_counts[refund.status.value] += 1
                if refund.status == RefundStatus.SUCCESS:
                    total_amount_by_status['success'] += refund.amount
                elif refund.status == RefundStatus.FAILED:
                    total_amount_by_status['failed'] += refund.amount
            
            return {
                'success': True,
                'data': {
                    'total_refunds': len(self._refunds),
                    'by_status': dict(status_counts),
                    'total_success_amount': float(total_amount_by_status.get('success', 0)),
                    'total_failed_amount': float(total_amount_by_status.get('failed', 0)),
                    'pending_callbacks': sum(
                        1 for c in self._callbacks.values() 
                        if c.status in {RefundCallbackStatus.PENDING, RefundCallbackStatus.RETRYING}
                    )
                }
            }

def get_refund_service() -> RefundService:
    return RefundService()
