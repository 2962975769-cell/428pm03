"""
系统管理端 - 营销工具服务模块
实现优惠券管理、积分系统、促销活动等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from decimal import Decimal

from models import (
    Coupon, UserCoupon, PointsAccount, PointsTransaction,
    generate_id
)

class CouponType:
    FIXED = "fixed"
    PERCENT = "percent"
    FREE_DELIVERY = "free_delivery"

class MarketingService:
    def __init__(self):
        self._coupons: Dict[str, Coupon] = {}
        self._user_coupons: Dict[str, List[str]] = {}
        self._user_coupon_map: Dict[str, UserCoupon] = {}
        self._points_accounts: Dict[str, PointsAccount] = {}
        self._points_transactions: Dict[str, List[str]] = {}
        self._transaction_map: Dict[str, PointsTransaction] = {}
    
    def create_coupon(
        self,
        name: str,
        description: str,
        discount_type: str,
        discount_value: Decimal,
        min_order_amount: Decimal,
        total_quantity: int,
        start_time: datetime,
        end_time: datetime,
        merchant_id: Optional[str] = None,
        category: Optional[str] = None
    ) -> Dict[str, Any]:
        if not name or len(name.strip()) == 0:
            return {
                'success': False,
                'message': '优惠券名称不能为空',
                'code': 'NAME_REQUIRED'
            }
        
        valid_types = [CouponType.FIXED, CouponType.PERCENT, CouponType.FREE_DELIVERY]
        if discount_type not in valid_types:
            return {
                'success': False,
                'message': '无效的优惠券类型',
                'code': 'INVALID_TYPE'
            }
        
        if discount_type == CouponType.FIXED and discount_value <= 0:
            return {
                'success': False,
                'message': '优惠券金额必须大于0',
                'code': 'INVALID_VALUE'
            }
        
        if discount_type == CouponType.PERCENT and (discount_value < 1 or discount_value > 9):
            return {
                'success': False,
                'message': '折扣比例必须在1-9之间',
                'code': 'INVALID_VALUE'
            }
        
        if total_quantity < 0:
            return {
                'success': False,
                'message': '发放数量不能为负数',
                'code': 'INVALID_QUANTITY'
            }
        
        if end_time <= start_time:
            return {
                'success': False,
                'message': '结束时间必须晚于开始时间',
                'code': 'INVALID_TIME_RANGE'
            }
        
        coupon_id = generate_id()
        
        coupon = Coupon(
            id=coupon_id,
            name=name,
            description=description,
            discount_type=discount_type,
            discount_value=discount_value,
            min_order_amount=min_order_amount,
            total_quantity=total_quantity,
            used_quantity=0,
            start_time=start_time,
            end_time=end_time,
            is_active=True,
            merchant_id=merchant_id,
            category=category
        )
        
        self._coupons[coupon_id] = coupon
        
        return {
            'success': True,
            'message': '优惠券创建成功',
            'data': self._coupon_to_dict(coupon)
        }
    
    def get_coupon(self, coupon_id: str) -> Dict[str, Any]:
        coupon = self._coupons.get(coupon_id)
        if not coupon:
            return {
                'success': False,
                'message': '优惠券不存在',
                'code': 'COUPON_NOT_FOUND'
            }
        
        return {
            'success': True,
            'data': self._coupon_to_dict(coupon)
        }
    
    def get_all_coupons(
        self,
        is_active: Optional[bool] = None,
        merchant_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 10
    ) -> Dict[str, Any]:
        coupons = list(self._coupons.values())
        
        if is_active is not None:
            coupons = [c for c in coupons if c.is_active == is_active]
        
        if merchant_id:
            coupons = [c for c in coupons if c.merchant_id == merchant_id or c.merchant_id is None]
        
        coupons.sort(key=lambda x: x.created_at if hasattr(x, 'created_at') else x.start_time, reverse=True)
        
        total = len(coupons)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = coupons[start:end]
        
        return {
            'success': True,
            'data': {
                'coupons': [self._coupon_to_dict(c) for c in paginated],
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def distribute_coupon(
        self,
        coupon_id: str,
        user_id: str
    ) -> Dict[str, Any]:
        coupon = self._coupons.get(coupon_id)
        if not coupon:
            return {
                'success': False,
                'message': '优惠券不存在',
                'code': 'COUPON_NOT_FOUND'
            }
        
        if not coupon.is_active:
            return {
                'success': False,
                'message': '优惠券已停用',
                'code': 'COUPON_INACTIVE'
            }
        
        now = datetime.now()
        if now < coupon.start_time:
            return {
                'success': False,
                'message': '优惠券还未开始发放',
                'code': 'COUPON_NOT_STARTED'
            }
        
        if now > coupon.end_time:
            return {
                'success': False,
                'message': '优惠券已过期',
                'code': 'COUPON_EXPIRED'
            }
        
        if coupon.used_quantity >= coupon.total_quantity:
            return {
                'success': False,
                'message': '优惠券已被领取完',
                'code': 'COUPON_SOLD_OUT'
            }
        
        user_coupons = self._user_coupons.get(user_id, [])
        for uc_id in user_coupons:
            uc = self._user_coupon_map.get(uc_id)
            if uc and uc.coupon_id == coupon_id and not uc.is_used:
                return {
                    'success': False,
                    'message': '您已领取过该优惠券',
                    'code': 'ALREADY_RECEIVED'
                }
        
        user_coupon_id = generate_id()
        user_coupon = UserCoupon(
            id=user_coupon_id,
            user_id=user_id,
            coupon_id=coupon_id,
            received_time=datetime.now()
        )
        
        self._user_coupon_map[user_coupon_id] = user_coupon
        
        if user_id not in self._user_coupons:
            self._user_coupons[user_id] = []
        self._user_coupons[user_id].append(user_coupon_id)
        
        return {
            'success': True,
            'message': '优惠券领取成功',
            'data': {
                'user_coupon_id': user_coupon_id,
                'coupon': self._coupon_to_dict(coupon)
            }
        }
    
    def use_coupon(
        self,
        user_coupon_id: str,
        user_id: str,
        order_id: str,
        order_amount: Decimal
    ) -> Dict[str, Any]:
        user_coupon = self._user_coupon_map.get(user_coupon_id)
        if not user_coupon:
            return {
                'success': False,
                'message': '优惠券不存在',
                'code': 'COUPON_NOT_FOUND'
            }
        
        if user_coupon.user_id != user_id:
            return {
                'success': False,
                'message': '无权限使用此优惠券',
                'code': 'PERMISSION_DENIED'
            }
        
        if user_coupon.is_used:
            return {
                'success': False,
                'message': '优惠券已使用',
                'code': 'COUPON_USED'
            }
        
        coupon = self._coupons.get(user_coupon.coupon_id)
        if not coupon:
            return {
                'success': False,
                'message': '优惠券不存在',
                'code': 'COUPON_NOT_FOUND'
            }
        
        now = datetime.now()
        if now < coupon.start_time or now > coupon.end_time:
            return {
                'success': False,
                'message': '优惠券不在有效期内',
                'code': 'COUPON_EXPIRED'
            }
        
        if order_amount < coupon.min_order_amount:
            return {
                'success': False,
                'message': f'订单金额需满{coupon.min_order_amount}元才能使用',
                'code': 'MIN_AMOUNT_NOT_MET'
            }
        
        discount_amount = self._calculate_discount(coupon, order_amount)
        
        user_coupon.is_used = True
        user_coupon.used_time = datetime.now()
        
        coupon.used_quantity += 1
        
        return {
            'success': True,
            'data': {
                'discount_amount': float(discount_amount),
                'coupon_name': coupon.name
            }
        }
    
    def _calculate_discount(self, coupon: Coupon, order_amount: Decimal) -> Decimal:
        if coupon.discount_type == CouponType.FIXED:
            return coupon.discount_value
        elif coupon.discount_type == CouponType.PERCENT:
            return order_amount * (1 - coupon.discount_value / 10)
        elif coupon.discount_type == CouponType.FREE_DELIVERY:
            return Decimal('0')
        return Decimal('0')
    
    def get_user_coupons(
        self,
        user_id: str,
        is_used: Optional[bool] = None,
        is_expired: Optional[bool] = None
    ) -> Dict[str, Any]:
        user_coupon_ids = self._user_coupons.get(user_id, [])
        
        coupons = []
        now = datetime.now()
        
        for uc_id in user_coupon_ids:
            uc = self._user_coupon_map.get(uc_id)
            if not uc:
                continue
            
            coupon = self._coupons.get(uc.coupon_id)
            if not coupon:
                continue
            
            is_expired_flag = now > coupon.end_time
            
            if is_used is not None and uc.is_used != is_used:
                continue
            
            if is_expired is not None and is_expired_flag != is_expired:
                continue
            
            coupons.append({
                'user_coupon_id': uc.id,
                'coupon': self._coupon_to_dict(coupon),
                'is_used': uc.is_used,
                'used_time': uc.used_time.isoformat() if uc.used_time else None,
                'received_time': uc.received_time.isoformat(),
                'is_expired': is_expired_flag
            })
        
        coupons.sort(key=lambda x: x['received_time'], reverse=True)
        
        return {
            'success': True,
            'data': coupons
        }
    
    def deactivate_coupon(self, coupon_id: str, admin_id: str) -> Dict[str, Any]:
        coupon = self._coupons.get(coupon_id)
        if not coupon:
            return {
                'success': False,
                'message': '优惠券不存在',
                'code': 'COUPON_NOT_FOUND'
            }
        
        coupon.is_active = False
        
        return {
            'success': True,
            'message': '优惠券已停用',
            'data': self._coupon_to_dict(coupon)
        }
    
    def get_or_create_points_account(self, user_id: str) -> PointsAccount:
        account = self._points_accounts.get(user_id)
        if not account:
            account_id = generate_id()
            account = PointsAccount(
                id=account_id,
                user_id=user_id,
                balance=0,
                total_earned=0,
                total_spent=0,
                updated_at=datetime.now()
            )
            self._points_accounts[user_id] = account
        
        return account
    
    def add_points(
        self,
        user_id: str,
        amount: int,
        reason: str,
        reference_id: Optional[str] = None
    ) -> Dict[str, Any]:
        if amount <= 0:
            return {
                'success': False,
                'message': '积分数量必须大于0',
                'code': 'INVALID_AMOUNT'
            }
        
        account = self.get_or_create_points_account(user_id)
        
        account.balance += amount
        account.total_earned += amount
        account.updated_at = datetime.now()
        
        transaction_id = generate_id()
        transaction = PointsTransaction(
            id=transaction_id,
            user_id=user_id,
            amount=amount,
            transaction_type='earn',
            reference_id=reference_id,
            description=reason,
            created_at=datetime.now()
        )
        
        self._transaction_map[transaction_id] = transaction
        
        if user_id not in self._points_transactions:
            self._points_transactions[user_id] = []
        self._points_transactions[user_id].append(transaction_id)
        
        return {
            'success': True,
            'data': {
                'user_id': user_id,
                'points_added': amount,
                'new_balance': account.balance,
                'transaction_id': transaction_id
            }
        }
    
    def use_points(
        self,
        user_id: str,
        amount: int,
        reason: str,
        reference_id: Optional[str] = None
    ) -> Dict[str, Any]:
        if amount <= 0:
            return {
                'success': False,
                'message': '积分数量必须大于0',
                'code': 'INVALID_AMOUNT'
            }
        
        account = self.get_or_create_points_account(user_id)
        
        if account.balance < amount:
            return {
                'success': False,
                'message': '积分不足',
                'code': 'INSUFFICIENT_POINTS'
            }
        
        account.balance -= amount
        account.total_spent += amount
        account.updated_at = datetime.now()
        
        transaction_id = generate_id()
        transaction = PointsTransaction(
            id=transaction_id,
            user_id=user_id,
            amount=-amount,
            transaction_type='spend',
            reference_id=reference_id,
            description=reason,
            created_at=datetime.now()
        )
        
        self._transaction_map[transaction_id] = transaction
        
        if user_id not in self._points_transactions:
            self._points_transactions[user_id] = []
        self._points_transactions[user_id].append(transaction_id)
        
        return {
            'success': True,
            'data': {
                'user_id': user_id,
                'points_used': amount,
                'new_balance': account.balance,
                'transaction_id': transaction_id
            }
        }
    
    def get_points_balance(self, user_id: str) -> Dict[str, Any]:
        account = self.get_or_create_points_account(user_id)
        
        return {
            'success': True,
            'data': {
                'user_id': user_id,
                'balance': account.balance,
                'total_earned': account.total_earned,
                'total_spent': account.total_spent,
                'updated_at': account.updated_at.isoformat()
            }
        }
    
    def get_points_transactions(
        self,
        user_id: str,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        transaction_ids = self._points_transactions.get(user_id, [])
        
        transactions = []
        for tid in transaction_ids:
            t = self._transaction_map.get(tid)
            if t:
                transactions.append({
                    'id': t.id,
                    'amount': t.amount,
                    'transaction_type': t.transaction_type,
                    'description': t.description,
                    'reference_id': t.reference_id,
                    'created_at': t.created_at.isoformat()
                })
        
        transactions.sort(key=lambda x: x['created_at'], reverse=True)
        
        total = len(transactions)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = transactions[start:end]
        
        return {
            'success': True,
            'data': {
                'transactions': paginated,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def _coupon_to_dict(self, coupon: Coupon) -> Dict[str, Any]:
        now = datetime.now()
        is_available = (
            coupon.is_active and
            coupon.start_time <= now <= coupon.end_time and
            coupon.used_quantity < coupon.total_quantity
        )
        
        return {
            'id': coupon.id,
            'name': coupon.name,
            'description': coupon.description,
            'discount_type': coupon.discount_type,
            'discount_value': float(coupon.discount_value),
            'min_order_amount': float(coupon.min_order_amount),
            'total_quantity': coupon.total_quantity,
            'used_quantity': coupon.used_quantity,
            'remaining_quantity': coupon.total_quantity - coupon.used_quantity,
            'start_time': coupon.start_time.isoformat(),
            'end_time': coupon.end_time.isoformat(),
            'is_active': coupon.is_active,
            'merchant_id': coupon.merchant_id,
            'category': coupon.category,
            'is_available': is_available
        }
