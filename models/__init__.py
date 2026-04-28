"""
外卖点餐系统数据模型模块
包含所有核心数据模型定义
"""

from datetime import datetime, timedelta
from enum import Enum
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
from decimal import Decimal
import uuid

class UserRole(Enum):
    CUSTOMER = "customer"
    MERCHANT = "merchant"
    DELIVERY = "delivery"
    ADMIN = "admin"

class OrderStatus(Enum):
    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    MERCHANT_CONFIRMED = "merchant_confirmed"
    PREPARING = "preparing"
    READY_FOR_PICKUP = "ready_for_pickup"
    PICKED_UP = "picked_up"
    DELIVERING = "delivering"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"

class PaymentStatus(Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"

class MerchantStatus(Enum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"
    CLOSED = "closed"

class DeliveryStatus(Enum):
    AVAILABLE = "available"
    BUSY = "busy"
    OFFLINE = "offline"
    ON_BREAK = "on_break"

@dataclass
class User:
    id: str
    username: str
    password_hash: str
    phone: str
    email: Optional[str]
    role: UserRole
    created_at: datetime
    updated_at: datetime
    is_active: bool = True
    avatar: Optional[str] = None
    address_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'username': self.username,
            'phone': self.phone,
            'email': self.email,
            'role': self.role.value,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'is_active': self.is_active,
            'avatar': self.avatar
        }

@dataclass
class Address:
    id: str
    user_id: str
    recipient_name: str
    recipient_phone: str
    province: str
    city: str
    district: str
    detail_address: str
    longitude: float
    latitude: float
    is_default: bool = False
    label: Optional[str] = None
    
    def get_full_address(self) -> str:
        return f"{self.province}{self.city}{self.district}{self.detail_address}"

@dataclass
class Merchant:
    id: str
    name: str
    description: str
    logo: Optional[str]
    phone: str
    address: str
    longitude: float
    latitude: float
    category: str
    rating: float
    review_count: int
    min_order_amount: Decimal
    delivery_fee: Decimal
    opening_time: str
    closing_time: str
    status: MerchantStatus
    created_at: datetime
    updated_at: datetime
    owner_id: str
    business_license: Optional[str] = None
    health_license: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    monthly_sales: int = 0
    
    def is_open(self) -> bool:
        current_time = datetime.now().time()
        opening = datetime.strptime(self.opening_time, "%H:%M").time()
        closing = datetime.strptime(self.closing_time, "%H:%M").time()
        
        if closing <= opening:
            return current_time >= opening or current_time < closing
        return opening <= current_time <= closing

@dataclass
class Dish:
    id: str
    merchant_id: str
    name: str
    description: str
    price: Decimal
    original_price: Optional[Decimal]
    image: Optional[str]
    category: str
    rating: float
    review_count: int
    sales_count: int
    is_available: bool
    is_recommended: bool
    created_at: datetime
    updated_at: datetime
    stock: int = -1
    tags: List[str] = field(default_factory=list)
    specifications: List[Dict[str, Any]] = field(default_factory=list)

@dataclass
class ShoppingCart:
    id: str
    user_id: str
    merchant_id: str
    items: List[Dict[str, Any]] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def get_total_amount(self) -> Decimal:
        total = Decimal('0')
        for item in self.items:
            total += Decimal(str(item['price'])) * item['quantity']
        return total
    
    def get_item_count(self) -> int:
        return sum(item['quantity'] for item in self.items)

@dataclass
class Order:
    id: str
    order_no: str
    user_id: str
    merchant_id: str
    delivery_id: Optional[str]
    address_id: str
    total_amount: Decimal
    discount_amount: Decimal
    delivery_fee: Decimal
    package_fee: Decimal
    actual_amount: Decimal
    status: OrderStatus
    payment_status: PaymentStatus
    payment_method: Optional[str]
    payment_time: Optional[datetime]
    estimated_delivery_time: Optional[datetime]
    actual_delivery_time: Optional[datetime]
    remark: Optional[str]
    created_at: datetime
    updated_at: datetime
    items: List[Dict[str, Any]] = field(default_factory=list)
    coupon_id: Optional[str] = None
    points_used: int = 0
    
    def get_status_display(self) -> str:
        status_messages = {
            OrderStatus.PENDING_PAYMENT: "待支付",
            OrderStatus.PAID: "已支付",
            OrderStatus.MERCHANT_CONFIRMED: "商家已接单",
            OrderStatus.PREPARING: "商家备餐中",
            OrderStatus.READY_FOR_PICKUP: "待骑手取餐",
            OrderStatus.PICKED_UP: "骑手已取餐",
            OrderStatus.DELIVERING: "配送中",
            OrderStatus.DELIVERED: "已送达",
            OrderStatus.CANCELLED: "已取消",
            OrderStatus.REFUNDED: "已退款"
        }
        return status_messages.get(self.status, "未知状态")

@dataclass
class Review:
    id: str
    order_id: str
    user_id: str
    merchant_id: str
    dish_id: Optional[str]
    rating: int
    content: str
    images: List[str] = field(default_factory=list)
    is_anonymous: bool = False
    reply: Optional[str] = None
    reply_time: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)

@dataclass
class DeliveryPerson:
    id: str
    user_id: str
    name: str
    phone: str
    id_card: str
    vehicle_type: str
    vehicle_no: str
    status: DeliveryStatus
    current_longitude: Optional[float] = None
    current_latitude: Optional[float] = None
    rating: float = 5.0
    completed_orders: int = 0
    total_income: Decimal = Decimal('0')
    created_at: datetime = field(default_factory=datetime.now)

@dataclass
class DeliveryTask:
    id: str
    order_id: str
    delivery_person_id: str
    merchant_longitude: float
    merchant_latitude: float
    customer_longitude: float
    customer_latitude: float
    status: str
    assigned_time: datetime
    picked_up_time: Optional[datetime] = None
    delivered_time: Optional[datetime] = None
    estimated_distance: float = 0.0
    estimated_duration: int = 0

@dataclass
class Coupon:
    id: str
    name: str
    description: str
    discount_type: str
    discount_value: Decimal
    min_order_amount: Decimal
    total_quantity: int
    used_quantity: int
    start_time: datetime
    end_time: datetime
    is_active: bool = True
    merchant_id: Optional[str] = None
    category: Optional[str] = None

@dataclass
class UserCoupon:
    id: str
    user_id: str
    coupon_id: str
    is_used: bool = False
    used_time: Optional[datetime] = None
    received_time: datetime = field(default_factory=datetime.now)

@dataclass
class PointsAccount:
    id: str
    user_id: str
    balance: int = 0
    total_earned: int = 0
    total_spent: int = 0
    updated_at: datetime = field(default_factory=datetime.now)

@dataclass
class PointsTransaction:
    id: str
    user_id: str
    amount: int
    transaction_type: str
    reference_id: Optional[str]
    description: str
    created_at: datetime = field(default_factory=datetime.now)

@dataclass
class Notification:
    id: str
    user_id: str
    title: str
    content: str
    notification_type: str
    is_read: bool = False
    read_time: Optional[datetime] = None
    reference_id: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)

@dataclass
class SystemLog:
    id: str
    admin_id: str
    action: str
    target_type: str
    target_id: str
    details: Dict[str, Any]
    ip_address: str
    created_at: datetime = field(default_factory=datetime.now)

def generate_id() -> str:
    return uuid.uuid4().hex

def generate_order_no() -> str:
    now = datetime.now()
    timestamp = now.strftime("%Y%m%d%H%M%S")
    random_part = ''.join([str(uuid.uuid4().int % 10) for _ in range(6)])
    return f"FD{timestamp}{random_part}"
