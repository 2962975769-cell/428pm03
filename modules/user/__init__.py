"""
用户端模块
包含注册登录、智能推荐、商家菜品展示、购物车与订单管理、多支付方式、评价系统等功能
"""

from .auth_service import AuthService
from .recommendation_service import RecommendationService
from .cart_service import CartService
from .order_service import OrderService
from .payment_service import PaymentService, PaymentMethod
from .review_service import ReviewService

__all__ = [
    'AuthService',
    'RecommendationService',
    'CartService',
    'OrderService',
    'PaymentService',
    'PaymentMethod',
    'ReviewService'
]
