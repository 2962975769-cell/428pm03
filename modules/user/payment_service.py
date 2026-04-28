"""
用户端 - 支付服务模块
实现多支付方式的统一接口
"""

from datetime import datetime
from typing import Dict, Any, Optional
from decimal import Decimal
import uuid

from models import Order, OrderStatus, PaymentStatus

class PaymentMethod:
    ALIPAY = "alipay"
    WECHAT = "wechat"
    BALANCE = "balance"
    POINTS = "points"

class PaymentService:
    def __init__(self, order_service: Any = None):
        self._order_service = order_service
        self._transactions: Dict[str, Dict[str, Any]] = {}
        self._payment_records: Dict[str, Dict[str, Any]] = {}
    
    def create_payment(
        self,
        order_id: str,
        payment_method: str,
        amount: Decimal,
        user_balance: Decimal = Decimal('0'),
        user_points: int = 0
    ) -> Dict[str, Any]:
        valid_methods = [
            PaymentMethod.ALIPAY,
            PaymentMethod.WECHAT,
            PaymentMethod.BALANCE
        ]
        
        if payment_method not in valid_methods:
            return {
                'success': False,
                'message': '不支持的支付方式',
                'code': 'INVALID_PAYMENT_METHOD'
            }
        
        if payment_method == PaymentMethod.BALANCE:
            if user_balance < amount:
                return {
                    'success': False,
                    'message': '余额不足',
                    'code': 'INSUFFICIENT_BALANCE'
                }
        
        transaction_id = self._generate_transaction_id()
        payment_record = {
            'transaction_id': transaction_id,
            'order_id': order_id,
            'payment_method': payment_method,
            'amount': float(amount),
            'status': 'pending',
            'created_at': datetime.now().isoformat(),
            'paid_at': None
        }
        
        self._transactions[transaction_id] = payment_record
        self._payment_records[order_id] = payment_record
        
        payment_info = self._generate_payment_info(
            payment_method,
            transaction_id,
            amount
        )
        
        return {
            'success': True,
            'message': '支付订单创建成功',
            'data': {
                'transaction_id': transaction_id,
                'order_id': order_id,
                'payment_method': payment_method,
                'amount': float(amount),
                'payment_info': payment_info,
                'status': 'pending'
            }
        }
    
    def _generate_transaction_id(self) -> str:
        now = datetime.now()
        timestamp = now.strftime("%Y%m%d%H%M%S")
        random_part = uuid.uuid4().hex[:8].upper()
        return f"TXN{timestamp}{random_part}"
    
    def _generate_payment_info(
        self,
        payment_method: str,
        transaction_id: str,
        amount: Decimal
    ) -> Dict[str, Any]:
        if payment_method == PaymentMethod.ALIPAY:
            return {
                'type': 'alipay_qr',
                'qr_code': f'alipay://platformapi/startapp?appId=20000067&url=https://qr.alipay.com/{transaction_id}',
                'qr_text': f'https://qr.alipay.com/{transaction_id}',
                'expire_seconds': 900
            }
        
        elif payment_method == PaymentMethod.WECHAT:
            return {
                'type': 'wechat_qr',
                'qr_code': f'weixin://wxpay/bizpayurl?pr={transaction_id}',
                'qr_text': f'weixin://wxpay/bizpayurl?pr={transaction_id}',
                'expire_seconds': 900
            }
        
        elif payment_method == PaymentMethod.BALANCE:
            return {
                'type': 'balance',
                'message': '请确认支付密码完成支付',
                'require_password': True
            }
        
        return {}
    
    def process_payment_callback(
        self,
        transaction_id: str,
        payment_method: str,
        success: bool,
        third_party_transaction_id: Optional[str] = None
    ) -> Dict[str, Any]:
        transaction = self._transactions.get(transaction_id)
        if not transaction:
            return {
                'success': False,
                'message': '交易不存在',
                'code': 'TRANSACTION_NOT_FOUND'
            }
        
        if transaction['status'] != 'pending':
            return {
                'success': False,
                'message': '交易已处理',
                'code': 'TRANSACTION_ALREADY_PROCESSED'
            }
        
        if success:
            transaction['status'] = 'success'
            transaction['paid_at'] = datetime.now().isoformat()
            transaction['third_party_transaction_id'] = third_party_transaction_id
            
            order_id = transaction['order_id']
            if self._order_service:
                from models import OrderStatus, PaymentStatus
                
                order_result = self._order_service.get_order(order_id)
                if order_result['success']:
                    order_data = order_result['data']
                    
                    self._order_service._orders[order_id].status = OrderStatus.PAID
                    self._order_service._orders[order_id].payment_status = PaymentStatus.SUCCESS
                    self._order_service._orders[order_id].payment_method = payment_method
                    self._order_service._orders[order_id].payment_time = datetime.now()
                    self._order_service._orders[order_id].updated_at = datetime.now()
            
            return {
                'success': True,
                'message': '支付成功',
                'data': {
                    'transaction_id': transaction_id,
                    'order_id': order_id,
                    'amount': transaction['amount'],
                    'status': 'success',
                    'paid_at': transaction['paid_at']
                }
            }
        else:
            transaction['status'] = 'failed'
            return {
                'success': False,
                'message': '支付失败',
                'code': 'PAYMENT_FAILED'
            }
    
    def query_payment_status(self, transaction_id: str) -> Dict[str, Any]:
        transaction = self._transactions.get(transaction_id)
        if not transaction:
            return {
                'success': False,
                'message': '交易不存在',
                'code': 'TRANSACTION_NOT_FOUND'
            }
        
        return {
            'success': True,
            'data': {
                'transaction_id': transaction['transaction_id'],
                'order_id': transaction['order_id'],
                'payment_method': transaction['payment_method'],
                'amount': transaction['amount'],
                'status': transaction['status'],
                'created_at': transaction['created_at'],
                'paid_at': transaction.get('paid_at')
            }
        }
    
    def refund(
        self,
        order_id: str,
        amount: Decimal,
        reason: str
    ) -> Dict[str, Any]:
        payment_record = self._payment_records.get(order_id)
        if not payment_record:
            return {
                'success': False,
                'message': '支付记录不存在',
                'code': 'PAYMENT_NOT_FOUND'
            }
        
        if payment_record['status'] != 'success':
            return {
                'success': False,
                'message': '未支付的订单无法退款',
                'code': 'REFUND_NOT_ALLOWED'
            }
        
        if Decimal(str(amount)) > Decimal(str(payment_record['amount'])):
            return {
                'success': False,
                'message': '退款金额不能大于支付金额',
                'code': 'INVALID_REFUND_AMOUNT'
            }
        
        refund_transaction_id = f"REF{self._generate_transaction_id()[3:]}"
        
        refund_record = {
            'refund_transaction_id': refund_transaction_id,
            'original_transaction_id': payment_record['transaction_id'],
            'order_id': order_id,
            'amount': float(amount),
            'reason': reason,
            'status': 'pending',
            'created_at': datetime.now().isoformat()
        }
        
        payment_record['refund_record'] = refund_record
        
        refund_record['status'] = 'success'
        refund_record['refunded_at'] = datetime.now().isoformat()
        
        return {
            'success': True,
            'message': '退款申请已提交',
            'data': {
                'refund_transaction_id': refund_transaction_id,
                'order_id': order_id,
                'amount': float(amount),
                'status': 'success',
                'estimated_arrival': (datetime.now() + datetime.timedelta(days=1)).isoformat()
            }
        }
    
    def get_payment_methods(self) -> Dict[str, Any]:
        methods = [
            {
                'code': PaymentMethod.ALIPAY,
                'name': '支付宝',
                'icon': 'alipay',
                'description': '推荐使用，支付快捷',
                'is_available': True
            },
            {
                'code': PaymentMethod.WECHAT,
                'name': '微信支付',
                'icon': 'wechat',
                'description': '微信扫码支付',
                'is_available': True
            },
            {
                'code': PaymentMethod.BALANCE,
                'name': '余额支付',
                'icon': 'balance',
                'description': '使用账户余额支付',
                'is_available': True
            }
        ]
        
        return {
            'success': True,
            'data': methods
        }
