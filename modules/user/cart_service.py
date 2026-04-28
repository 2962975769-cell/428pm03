"""
用户端 - 购物车服务模块
实现购物车的添加、修改、删除、结算等功能
"""

from datetime import datetime
from typing import Dict, Any, Optional, List
from decimal import Decimal

from models import ShoppingCart, generate_id

class CartService:
    def __init__(self):
        self._carts: Dict[str, ShoppingCart] = {}
        self._user_cart_map: Dict[str, str] = {}
    
    def _get_or_create_cart(self, user_id: str, merchant_id: str) -> ShoppingCart:
        cart_id = self._user_cart_map.get(user_id)
        
        if cart_id:
            cart = self._carts.get(cart_id)
            if cart and cart.merchant_id == merchant_id:
                return cart
        
        cart_id = generate_id()
        cart = ShoppingCart(
            id=cart_id,
            user_id=user_id,
            merchant_id=merchant_id,
            items=[],
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        self._carts[cart_id] = cart
        self._user_cart_map[user_id] = cart_id
        
        return cart
    
    def add_item(
        self,
        user_id: str,
        merchant_id: str,
        dish_id: str,
        dish_name: str,
        price: Decimal,
        quantity: int = 1,
        specifications: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        if quantity <= 0:
            return {
                'success': False,
                'message': '数量必须大于0',
                'code': 'INVALID_QUANTITY'
            }
        
        cart = self._get_or_create_cart(user_id, merchant_id)
        
        spec_key = self._generate_spec_key(specifications)
        
        for item in cart.items:
            if item['dish_id'] == dish_id and item.get('spec_key') == spec_key:
                item['quantity'] += quantity
                cart.updated_at = datetime.now()
                return {
                    'success': True,
                    'message': '添加成功',
                    'data': self._get_cart_summary(cart)
                }
        
        new_item = {
            'id': generate_id(),
            'dish_id': dish_id,
            'dish_name': dish_name,
            'price': float(price),
            'quantity': quantity,
            'specifications': specifications or [],
            'spec_key': spec_key,
            'added_at': datetime.now().isoformat()
        }
        
        cart.items.append(new_item)
        cart.updated_at = datetime.now()
        
        return {
            'success': True,
            'message': '添加成功',
            'data': self._get_cart_summary(cart)
        }
    
    def _generate_spec_key(self, specifications: Optional[List[Dict[str, Any]]]) -> str:
        if not specifications:
            return ''
        
        sorted_specs = sorted(specifications, key=lambda x: x.get('name', ''))
        key_parts = []
        for spec in sorted_specs:
            key_parts.append(f"{spec.get('name', '')}:{spec.get('value', '')}")
        
        return '|'.join(key_parts)
    
    def update_item_quantity(
        self,
        user_id: str,
        item_id: str,
        quantity: int
    ) -> Dict[str, Any]:
        if quantity <= 0:
            return self.remove_item(user_id, item_id)
        
        cart_id = self._user_cart_map.get(user_id)
        if not cart_id:
            return {
                'success': False,
                'message': '购物车为空',
                'code': 'CART_EMPTY'
            }
        
        cart = self._carts.get(cart_id)
        if not cart:
            return {
                'success': False,
                'message': '购物车不存在',
                'code': 'CART_NOT_FOUND'
            }
        
        for item in cart.items:
            if item['id'] == item_id:
                item['quantity'] = quantity
                cart.updated_at = datetime.now()
                return {
                    'success': True,
                    'message': '更新成功',
                    'data': self._get_cart_summary(cart)
                }
        
        return {
            'success': False,
            'message': '商品不存在',
            'code': 'ITEM_NOT_FOUND'
        }
    
    def remove_item(self, user_id: str, item_id: str) -> Dict[str, Any]:
        cart_id = self._user_cart_map.get(user_id)
        if not cart_id:
            return {
                'success': False,
                'message': '购物车为空',
                'code': 'CART_EMPTY'
            }
        
        cart = self._carts.get(cart_id)
        if not cart:
            return {
                'success': False,
                'message': '购物车不存在',
                'code': 'CART_NOT_FOUND'
            }
        
        for i, item in enumerate(cart.items):
            if item['id'] == item_id:
                cart.items.pop(i)
                cart.updated_at = datetime.now()
                
                if not cart.items:
                    self.clear_cart(user_id)
                    return {
                        'success': True,
                        'message': '购物车已清空',
                        'data': None
                    }
                
                return {
                    'success': True,
                    'message': '移除成功',
                    'data': self._get_cart_summary(cart)
                }
        
        return {
            'success': False,
            'message': '商品不存在',
            'code': 'ITEM_NOT_FOUND'
        }
    
    def clear_cart(self, user_id: str) -> Dict[str, Any]:
        cart_id = self._user_cart_map.get(user_id)
        if cart_id:
            if cart_id in self._carts:
                del self._carts[cart_id]
            del self._user_cart_map[user_id]
        
        return {
            'success': True,
            'message': '购物车已清空'
        }
    
    def get_cart(self, user_id: str) -> Dict[str, Any]:
        cart_id = self._user_cart_map.get(user_id)
        if not cart_id or cart_id not in self._carts:
            return {
                'success': True,
                'data': None
            }
        
        cart = self._carts.get(cart_id)
        return {
            'success': True,
            'data': {
                'cart_id': cart.id,
                'user_id': cart.user_id,
                'merchant_id': cart.merchant_id,
                'items': cart.items,
                'total_amount': float(cart.get_total_amount()),
                'item_count': cart.get_item_count(),
                'updated_at': cart.updated_at.isoformat()
            }
        }
    
    def _get_cart_summary(self, cart: ShoppingCart) -> Dict[str, Any]:
        return {
            'cart_id': cart.id,
            'merchant_id': cart.merchant_id,
            'items': cart.items,
            'total_amount': float(cart.get_total_amount()),
            'item_count': cart.get_item_count(),
            'updated_at': cart.updated_at.isoformat()
        }
    
    def checkout_preview(
        self,
        user_id: str,
        merchant: Any,
        address: Any,
        coupons: List[Any] = None,
        points_balance: int = 0
    ) -> Dict[str, Any]:
        cart_result = self.get_cart(user_id)
        if not cart_result['success'] or not cart_result['data']:
            return {
                'success': False,
                'message': '购物车为空',
                'code': 'CART_EMPTY'
            }
        
        cart = cart_result['data']
        goods_amount = cart['total_amount']
        
        delivery_fee = float(merchant.delivery_fee)
        
        if goods_amount >= float(merchant.min_order_amount):
            delivery_fee = 0.0
        
        package_fee = 2.0
        
        total_before_discount = goods_amount + delivery_fee + package_fee
        
        discount_amount = 0.0
        applied_coupon = None
        points_discount = 0.0
        
        if coupons:
            for coupon in coupons:
                if total_before_discount >= float(coupon.min_order_amount):
                    if coupon.discount_type == 'fixed':
                        discount_amount = float(coupon.discount_value)
                    elif coupon.discount_type == 'percent':
                        discount_amount = total_before_discount * (1 - float(coupon.discount_value) / 10)
                        discount_amount = min(discount_amount, 20.0)
                    applied_coupon = coupon
                    break
        
        if points_balance > 0:
            points_discount = min(points_balance * 0.01, total_before_discount - discount_amount)
        
        actual_amount = total_before_discount - discount_amount - points_discount
        actual_amount = max(actual_amount, 0.01)
        
        return {
            'success': True,
            'data': {
                'goods_amount': goods_amount,
                'delivery_fee': delivery_fee,
                'package_fee': package_fee,
                'total_before_discount': total_before_discount,
                'discount_amount': discount_amount,
                'points_discount': points_discount,
                'actual_amount': actual_amount,
                'applied_coupon': {
                    'id': applied_coupon.id,
                    'name': applied_coupon.name,
                    'discount_value': float(applied_coupon.discount_value)
                } if applied_coupon else None,
                'items': cart['items'],
                'merchant': {
                    'id': merchant.id,
                    'name': merchant.name,
                    'logo': merchant.logo
                },
                'address': {
                    'id': address.id,
                    'recipient_name': address.recipient_name,
                    'recipient_phone': address.recipient_phone,
                    'full_address': address.get_full_address()
                } if address else None
            }
        }
