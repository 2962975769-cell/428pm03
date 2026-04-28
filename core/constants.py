"""
常量定义模块
消除硬编码，统一管理系统常量
"""

from enum import Enum
from typing import Dict, Any, List, Tuple
from dataclasses import dataclass

class OrderStatusTransition:
    """订单状态转换规则"""
    VALID_TRANSITIONS = {
        'PENDING_PAYMENT': {'PAID', 'CANCELLED'},
        'PAID': {'MERCHANT_CONFIRMED', 'CANCELLED', 'REFUND_PROCESSING'},
        'MERCHANT_CONFIRMED': {'PREPARING', 'CANCELLED'},
        'PREPARING': {'READY_FOR_PICKUP', 'CANCELLED'},
        'READY_FOR_PICKUP': {'PICKED_UP', 'CANCELLED'},
        'PICKED_UP': {'DELIVERING'},
        'DELIVERING': {'DELIVERED'},
        'DELIVERED': {'REFUND_PROCESSING'},
        'REFUND_PROCESSING': {'REFUNDED', 'PAID'},
        'CANCELLED': set(),
        'REFUNDED': set()
    }
    
    PERMITTED_ACTORS = {
        'PENDING_PAYMENT': {'user', 'system'},
        'PAID': {'merchant', 'user', 'system'},
        'MERCHANT_CONFIRMED': {'merchant', 'system'},
        'PREPARING': {'merchant', 'system'},
        'READY_FOR_PICKUP': {'delivery', 'system'},
        'PICKED_UP': {'delivery', 'system'},
        'DELIVERING': {'delivery', 'user', 'system'},
        'DELIVERED': {'user', 'system'},
        'REFUND_PROCESSING': {'system', 'merchant'},
    }

class PaymentConstants:
    """支付相关常量"""
    PAYMENT_METHODS = ['ALIPAY', 'WECHAT', 'UNIONPAY', 'POINTS']
    PAYMENT_METHOD_NAMES = {
        'ALIPAY': '支付宝',
        'WECHAT': '微信支付',
        'UNIONPAY': '银联支付',
        'POINTS': '积分支付'
    }
    
    PAYMENT_STATUSES = ['PENDING', 'PROCESSING', 'SUCCESS', 'FAILED', 'REFUNDED', 'EXPIRED']
    
    TRANSACTION_ID_PREFIX = 'TXN'
    REFUND_TRANSACTION_ID_PREFIX = 'REF'
    
    PAYMENT_TIMEOUT_SECONDS = 900
    REFUND_TIMEOUT_SECONDS = 86400
    
    MAX_PAYMENT_ATTEMPTS = 3
    MAX_REFUND_ATTEMPTS = 5
    
    POINTS_EXCHANGE_RATE = 100
    MIN_POINTS_AMOUNT = 100

class DeliveryConstants:
    """配送相关常量"""
    DELIVERY_STATUSES = ['OFFLINE', 'ONLINE', 'AVAILABLE', 'BUSY', 'REST']
    DELIVERY_STATUS_NAMES = {
        'OFFLINE': '离线',
        'ONLINE': '在线',
        'AVAILABLE': '空闲',
        'BUSY': '忙碌',
        'REST': '休息中'
    }
    
    TASK_STATUSES = ['PENDING', 'ASSIGNED', 'ACCEPTED', 'PICKED_UP', 'DELIVERING', 'DELIVERED', 'CANCELLED']
    
    ESTIMATED_DELIVERY_MINUTES = 45
    MAX_DELIVERY_DISTANCE_KM = 5.0
    
    DISPATCH_TIMEOUT_MINUTES = 30
    
    MAX_CONCURRENT_TASKS = 5
    
    TRACKING_INTERVAL_SECONDS = 30
    TRAJECTORY_SIMPLIFICATION_TOLERANCE = 0.0001
    
    HANDOVER_VERIFICATION_CODE_LENGTH = 6
    HANDOVER_TIMEOUT_SECONDS = 300

class UserConstants:
    """用户相关常量"""
    USER_ROLES = ['USER', 'MERCHANT', 'DELIVERY', 'ADMIN']
    USER_ROLE_NAMES = {
        'USER': '普通用户',
        'MERCHANT': '商家',
        'DELIVERY': '配送员',
        'ADMIN': '管理员'
    }
    
    USERNAME_MIN_LENGTH = 2
    USERNAME_MAX_LENGTH = 20
    
    PASSWORD_MIN_LENGTH = 8
    PASSWORD_MAX_LENGTH = 128
    
    PHONE_LENGTH = 11
    
    EMAIL_MAX_LENGTH = 255
    
    NICKNAME_MAX_LENGTH = 50
    
    AVATAR_MAX_SIZE_BYTES = 5 * 1024 * 1024
    
    LOGIN_MAX_ATTEMPTS = 5
    LOGIN_LOCK_MINUTES = 30
    
    SESSION_MAX_AGE_SECONDS = 86400
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS = 7

class MerchantConstants:
    """商家相关常量"""
    MERCHANT_STATUSES = ['PENDING_REVIEW', 'ACTIVE', 'SUSPENDED', 'REJECTED', 'CLOSED']
    MERCHANT_STATUS_NAMES = {
        'PENDING_REVIEW': '待审核',
        'ACTIVE': '正常营业',
        'SUSPENDED': '已暂停',
        'REJECTED': '已拒绝',
        'CLOSED': '已关闭'
    }
    
    MERCHANT_NAME_MAX_LENGTH = 100
    MERCHANT_DESCRIPTION_MAX_LENGTH = 1000
    
    DISH_NAME_MAX_LENGTH = 50
    DISH_DESCRIPTION_MAX_LENGTH = 500
    
    MIN_DELIVERY_FEE_THRESHOLD = 20.0
    
    BUSINESS_HOURS_FORMAT = '%H:%M'
    
    RATING_SCALE = 5.0

class ReviewConstants:
    """评价相关常量"""
    RATING_MIN = 1
    RATING_MAX = 5
    
    REVIEW_CONTENT_MIN_LENGTH = 5
    REVIEW_CONTENT_MAX_LENGTH = 500
    
    REVIEW_IMAGE_MAX_COUNT = 9
    
    MERCHANT_REPLY_MAX_LENGTH = 300
    
    REVIEW_EDITABLE_DAYS = 7

class MarketingConstants:
    """营销相关常量"""
    COUPON_TYPES = ['DISCOUNT', 'CASH', 'FREESHIPPING']
    COUPON_TYPE_NAMES = {
        'DISCOUNT': '折扣券',
        'CASH': '代金券',
        'FREESHIPPING': '免运费券'
    }
    
    COUPON_STATUSES = ['ACTIVE', 'INACTIVE', 'EXPIRED', 'USED_UP']
    
    MIN_COUPON_AMOUNT = 1.0
    MAX_COUPON_DISCOUNT_RATE = 0.9
    
    POINTS_PER_YUAN = 10
    POINTS_EXPIRE_DAYS = 365

class NotificationConstants:
    """通知相关常量"""
    NOTIFICATION_TYPES = ['SYSTEM', 'ORDER', 'PAYMENT', 'MARKETING', 'REVIEW']
    NOTIFICATION_TYPE_NAMES = {
        'SYSTEM': '系统通知',
        'ORDER': '订单通知',
        'PAYMENT': '支付通知',
        'MARKETING': '营销通知',
        'REVIEW': '评价通知'
    }
    
    NOTIFICATION_CHANNELS = ['IN_APP', 'PUSH', 'SMS', 'EMAIL']
    
    SMS_TEMPLATES = {
        'VERIFICATION_CODE': '【外卖平台】您的验证码是：{code}，有效期{expires}分钟',
        'ORDER_CREATED': '【外卖平台】您的订单{order_no}已创建成功，请尽快支付',
        'ORDER_PAID': '【外卖平台】您的订单{order_no}支付成功',
        'ORDER_DELIVERED': '【外卖平台】您的订单{order_no}已送达，请确认收货',
        'REFUND_SUCCESS': '【外卖平台】您的订单{order_no}退款成功，退款金额{amount}元'
    }

class MonitoringConstants:
    """监控相关常量"""
    METRIC_TYPES = ['COUNTER', 'GAUGE', 'TIMER', 'HISTOGRAM']
    
    ALERT_LEVELS = ['INFO', 'WARNING', 'ERROR', 'CRITICAL']
    ALERT_LEVEL_NAMES = {
        'INFO': '信息',
        'WARNING': '警告',
        'ERROR': '错误',
        'CRITICAL': '严重'
    }
    
    HEALTH_CHECK_INTERVAL_SECONDS = 60
    METRIC_RETENTION_DAYS = 30
    ALERT_RETENTION_DAYS = 90
    
    DEFAULT_THRESHOLDS = {
        'CPU_USAGE_WARNING': 70.0,
        'CPU_USAGE_CRITICAL': 90.0,
        'MEMORY_USAGE_WARNING': 75.0,
        'MEMORY_USAGE_CRITICAL': 90.0,
        'DISK_USAGE_WARNING': 80.0,
        'DISK_USAGE_CRITICAL': 95.0,
        'RESPONSE_TIME_WARNING_MS': 500,
        'RESPONSE_TIME_CRITICAL_MS': 2000,
        'ERROR_RATE_WARNING': 0.05,
        'ERROR_RATE_CRITICAL': 0.1
    }

class SecurityConstants:
    """安全相关常量"""
    JWT_ALGORITHM = 'HS256'
    
    PBKDF2_ITERATIONS = 100000
    SALT_LENGTH = 16
    
    VERIFICATION_CODE_LENGTH = 6
    VERIFICATION_CODE_EXPIRE_SECONDS = 300
    VERIFICATION_CODE_MAX_ATTEMPTS = 5
    
    CSRF_TOKEN_LENGTH = 32
    
    RATE_LIMIT_REQUESTS_PER_MINUTE = 60
    RATE_LIMIT_LOGIN_REQUESTS_PER_MINUTE = 5
    
    PASSWORD_HISTORY_COUNT = 5
    PASSWORD_EXPIRE_DAYS = 90
    
    SESSION_IDLE_TIMEOUT_SECONDS = 1800

class APIConstants:
    """API相关常量"""
    API_VERSION = 'v1'
    
    PAGE_SIZE_DEFAULT = 10
    PAGE_SIZE_MAX = 100
    
    RESPONSE_CODES = {
        'SUCCESS': 200,
        'BAD_REQUEST': 400,
        'UNAUTHORIZED': 401,
        'FORBIDDEN': 403,
        'NOT_FOUND': 404,
        'CONFLICT': 409,
        'INTERNAL_ERROR': 500,
        'SERVICE_UNAVAILABLE': 503
    }
    
    ERROR_CODES = {
        'SUCCESS': 'SUCCESS',
        'VALIDATION_ERROR': 'VALIDATION_ERROR',
        'AUTHENTICATION_FAILED': 'AUTHENTICATION_FAILED',
        'PERMISSION_DENIED': 'PERMISSION_DENIED',
        'RESOURCE_NOT_FOUND': 'RESOURCE_NOT_FOUND',
        'DUPLICATE_ENTRY': 'DUPLICATE_ENTRY',
        'INSUFFICIENT_BALANCE': 'INSUFFICIENT_BALANCE',
        'INVALID_ORDER_STATUS': 'INVALID_ORDER_STATUS',
        'PAYMENT_FAILED': 'PAYMENT_FAILED',
        'INTERNAL_ERROR': 'INTERNAL_ERROR'
    }

class CommonConstants:
    """通用常量"""
    DATETIME_FORMAT = '%Y-%m-%d %H:%M:%S'
    DATE_FORMAT = '%Y-%m-%d'
    TIME_FORMAT = '%H:%M:%S'
    
    DECIMAL_PRECISION = 2
    
    DEFAULT_PAGE = 1
    DEFAULT_PAGE_SIZE = 10
    
    MAX_STRING_MAX_LENGTH = 255
    MAX_TEXT_LENGTH = 65535
    
    TRUE_VALUES = {'true', '1', 'yes', 'on', '是'}
    FALSE_VALUES = {'false', '0', 'no', 'off', '否'}
    
    HTTP_METHODS = {'GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS', 'HEAD'}
    
    MIME_TYPES = {
        'json': 'application/json',
        'html': 'text/html',
        'xml': 'application/xml',
        'text': 'text/plain',
        'jpeg': 'image/jpeg',
        'png': 'image/png',
        'gif': 'image/gif',
        'pdf': 'application/pdf',
        'csv': 'text/csv'
    }

@dataclass(frozen=True)
class SystemLimits:
    """系统限制配置"""
    max_order_items: int = 50
    max_cart_items: int = 100
    max_addresses_per_user: int = 10
    max_coupons_per_user: int = 50
    max_notifications_per_user: int = 500
    max_search_history: int = 20
    max_review_images: int = 9

SYSTEM_LIMITS = SystemLimits()

def get_constant_by_path(path: str, default: Any = None) -> Any:
    """
    通过路径获取常量
    例如: get_constant_by_path('Payment.PAYMENT_METHODS')
    """
    parts = path.split('.')
    if len(parts) < 2:
        return default
    
    module_name = parts[0]
    constant_name = parts[1]
    
    modules = {
        'OrderStatusTransition': OrderStatusTransition,
        'Payment': PaymentConstants,
        'Delivery': DeliveryConstants,
        'User': UserConstants,
        'Merchant': MerchantConstants,
        'Review': ReviewConstants,
        'Marketing': MarketingConstants,
        'Notification': NotificationConstants,
        'Monitoring': MonitoringConstants,
        'Security': SecurityConstants,
        'API': APIConstants,
        'Common': CommonConstants
    }
    
    module = modules.get(module_name)
    if not module:
        return default
    
    return getattr(module, constant_name, default)
