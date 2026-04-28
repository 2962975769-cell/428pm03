"""
系统管理端 - 消息通知服务模块
实现站内信、推送通知、短信通知等功能
"""

from datetime import datetime
from typing import Dict, Any, Optional, List
from enum import Enum

from models import Notification, generate_id

class NotificationType(Enum):
    SYSTEM = "system"
    ORDER = "order"
    PAYMENT = "payment"
    DELIVERY = "delivery"
    MERCHANT = "merchant"
    MARKETING = "marketing"

class NotificationChannel(Enum):
    IN_APP = "in_app"
    PUSH = "push"
    SMS = "sms"
    EMAIL = "email"

class NotificationService:
    def __init__(self):
        self._notifications: Dict[str, Notification] = {}
        self._user_notifications: Dict[str, List[str]] = {}
        self._broadcast_notifications: List[str] = []
    
    def create_notification(
        self,
        user_id: str,
        title: str,
        content: str,
        notification_type: str,
        reference_id: Optional[str] = None,
        channels: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        if not title or len(title.strip()) == 0:
            return {
                'success': False,
                'message': '通知标题不能为空',
                'code': 'TITLE_REQUIRED'
            }
        
        if not content or len(content.strip()) == 0:
            return {
                'success': False,
                'message': '通知内容不能为空',
                'code': 'CONTENT_REQUIRED'
            }
        
        notification_id = generate_id()
        
        notification = Notification(
            id=notification_id,
            user_id=user_id,
            title=title,
            content=content,
            notification_type=notification_type,
            reference_id=reference_id,
            created_at=datetime.now()
        )
        
        self._notifications[notification_id] = notification
        
        if user_id not in self._user_notifications:
            self._user_notifications[user_id] = []
        self._user_notifications[user_id].append(notification_id)
        
        if channels:
            self._send_via_channels(notification, channels)
        
        return {
            'success': True,
            'message': '通知创建成功',
            'data': self._notification_to_dict(notification)
        }
    
    def create_broadcast(
        self,
        title: str,
        content: str,
        notification_type: str = NotificationType.SYSTEM.value,
        target_roles: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        if not title or len(title.strip()) == 0:
            return {
                'success': False,
                'message': '通知标题不能为空',
                'code': 'TITLE_REQUIRED'
            }
        
        notification_id = generate_id()
        
        notification = Notification(
            id=notification_id,
            user_id='broadcast',
            title=title,
            content=content,
            notification_type=notification_type,
            created_at=datetime.now()
        )
        
        self._notifications[notification_id] = notification
        self._broadcast_notifications.append(notification_id)
        
        return {
            'success': True,
            'message': '广播通知创建成功',
            'data': self._notification_to_dict(notification)
        }
    
    def get_user_notifications(
        self,
        user_id: str,
        is_read: Optional[bool] = None,
        notification_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        notification_ids = self._user_notifications.get(user_id, [])
        
        notifications = []
        for nid in notification_ids:
            n = self._notifications.get(nid)
            if n:
                if is_read is not None and n.is_read != is_read:
                    continue
                if notification_type and n.notification_type != notification_type:
                    continue
                notifications.append(n)
        
        notifications.sort(key=lambda x: x.created_at, reverse=True)
        
        unread_count = sum(1 for n in notifications if not n.is_read)
        
        total = len(notifications)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = notifications[start:end]
        
        return {
            'success': True,
            'data': {
                'notifications': [self._notification_to_dict(n) for n in paginated],
                'unread_count': unread_count,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def get_broadcast_notifications(
        self,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        notifications = []
        for nid in self._broadcast_notifications:
            n = self._notifications.get(nid)
            if n:
                notifications.append(n)
        
        notifications.sort(key=lambda x: x.created_at, reverse=True)
        
        total = len(notifications)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = notifications[start:end]
        
        return {
            'success': True,
            'data': {
                'notifications': [self._notification_to_dict(n) for n in paginated],
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def mark_as_read(self, notification_id: str, user_id: str) -> Dict[str, Any]:
        notification = self._notifications.get(notification_id)
        if not notification:
            return {
                'success': False,
                'message': '通知不存在',
                'code': 'NOTIFICATION_NOT_FOUND'
            }
        
        if notification.user_id != user_id and notification.user_id != 'broadcast':
            return {
                'success': False,
                'message': '无权限操作此通知',
                'code': 'PERMISSION_DENIED'
            }
        
        if notification.is_read:
            return {
                'success': True,
                'message': '通知已标记为已读',
                'data': self._notification_to_dict(notification)
            }
        
        notification.is_read = True
        notification.read_time = datetime.now()
        
        return {
            'success': True,
            'message': '通知已标记为已读',
            'data': self._notification_to_dict(notification)
        }
    
    def mark_all_as_read(self, user_id: str) -> Dict[str, Any]:
        notification_ids = self._user_notifications.get(user_id, [])
        
        marked_count = 0
        for nid in notification_ids:
            n = self._notifications.get(nid)
            if n and not n.is_read:
                n.is_read = True
                n.read_time = datetime.now()
                marked_count += 1
        
        return {
            'success': True,
            'message': f'已标记{marked_count}条通知为已读',
            'data': {
                'marked_count': marked_count
            }
        }
    
    def delete_notification(self, notification_id: str, user_id: str) -> Dict[str, Any]:
        notification = self._notifications.get(notification_id)
        if not notification:
            return {
                'success': False,
                'message': '通知不存在',
                'code': 'NOTIFICATION_NOT_FOUND'
            }
        
        if notification.user_id != user_id:
            return {
                'success': False,
                'message': '无权限删除此通知',
                'code': 'PERMISSION_DENIED'
            }
        
        if user_id in self._user_notifications:
            if notification_id in self._user_notifications[user_id]:
                self._user_notifications[user_id].remove(notification_id)
        
        del self._notifications[notification_id]
        
        return {
            'success': True,
            'message': '通知已删除'
        }
    
    def send_order_notification(
        self,
        user_id: str,
        order_id: str,
        order_status: str,
        is_merchant: bool = False
    ) -> Dict[str, Any]:
        status_titles = {
            'paid': '订单支付成功',
            'merchant_confirmed': '商家已接单',
            'preparing': '商家正在备餐',
            'ready_for_pickup': '订单已准备好',
            'picked_up': '骑手已取餐',
            'delivering': '骑手正在配送',
            'delivered': '订单已送达',
            'cancelled': '订单已取消'
        }
        
        status_contents = {
            'paid': f'您的订单{order_id}支付成功，等待商家接单',
            'merchant_confirmed': f'商家已接受您的订单{order_id}，正在准备中',
            'preparing': f'商家正在准备您的订单{order_id}',
            'ready_for_pickup': f'您的订单{order_id}已准备好，等待骑手取餐',
            'picked_up': f'骑手已取走您的订单{order_id}，正在配送',
            'delivering': f'骑手正在配送您的订单{order_id}，请耐心等待',
            'delivered': f'您的订单{order_id}已送达，祝您用餐愉快！',
            'cancelled': f'您的订单{order_id}已取消'
        }
        
        merchant_status_contents = {
            'paid': f'您有新的订单{order_id}，请及时处理',
            'cancelled': f'订单{order_id}已被用户取消'
        }
        
        title = status_titles.get(order_status, '订单状态更新')
        
        if is_merchant:
            content = merchant_status_contents.get(order_status, f'订单{order_id}状态有更新')
        else:
            content = status_contents.get(order_status, f'您的订单{order_id}状态有更新')
        
        return self.create_notification(
            user_id=user_id,
            title=title,
            content=content,
            notification_type=NotificationType.ORDER.value,
            reference_id=order_id,
            channels=[NotificationChannel.IN_APP.value, NotificationChannel.PUSH.value]
        )
    
    def send_payment_notification(
        self,
        user_id: str,
        order_id: str,
        amount: float,
        payment_status: str
    ) -> Dict[str, Any]:
        if payment_status == 'success':
            title = '支付成功'
            content = f'您的订单{order_id}支付成功，金额：¥{amount}'
        elif payment_status == 'failed':
            title = '支付失败'
            content = f'您的订单{order_id}支付失败，请重新支付'
        elif payment_status == 'refunded':
            title = '退款成功'
            content = f'您的订单{order_id}已退款，金额：¥{amount}'
        else:
            title = '支付状态更新'
            content = f'您的订单{order_id}支付状态有更新'
        
        return self.create_notification(
            user_id=user_id,
            title=title,
            content=content,
            notification_type=NotificationType.PAYMENT.value,
            reference_id=order_id,
            channels=[NotificationChannel.IN_APP.value]
        )
    
    def send_marketing_notification(
        self,
        user_id: str,
        title: str,
        content: str,
        coupon_id: Optional[str] = None
    ) -> Dict[str, Any]:
        return self.create_notification(
            user_id=user_id,
            title=title,
            content=content,
            notification_type=NotificationType.MARKETING.value,
            reference_id=coupon_id,
            channels=[NotificationChannel.IN_APP.value, NotificationChannel.PUSH.value]
        )
    
    def send_system_notification(
        self,
        user_id: str,
        title: str,
        content: str
    ) -> Dict[str, Any]:
        return self.create_notification(
            user_id=user_id,
            title=title,
            content=content,
            notification_type=NotificationType.SYSTEM.value,
            channels=[NotificationChannel.IN_APP.value, NotificationChannel.PUSH.value, NotificationChannel.SMS.value]
        )
    
    def _send_via_channels(
        self,
        notification: Notification,
        channels: List[str]
    ):
        for channel in channels:
            if channel == NotificationChannel.IN_APP.value:
                pass
            elif channel == NotificationChannel.PUSH.value:
                self._send_push_notification(notification)
            elif channel == NotificationChannel.SMS.value:
                self._send_sms_notification(notification)
            elif channel == NotificationChannel.EMAIL.value:
                self._send_email_notification(notification)
    
    def _send_push_notification(self, notification: Notification):
        print(f"[Push Notification] To: {notification.user_id}, Title: {notification.title}")
    
    def _send_sms_notification(self, notification: Notification):
        print(f"[SMS Notification] To: {notification.user_id}, Content: {notification.content[:50]}...")
    
    def _send_email_notification(self, notification: Notification):
        print(f"[Email Notification] To: {notification.user_id}, Subject: {notification.title}")
    
    def get_notification_stats(self) -> Dict[str, Any]:
        total = len(self._notifications)
        unread = sum(1 for n in self._notifications.values() if not n.is_read)
        
        type_counts = {}
        for n in self._notifications.values():
            t = n.notification_type
            if t not in type_counts:
                type_counts[t] = 0
            type_counts[t] += 1
        
        return {
            'success': True,
            'data': {
                'total_notifications': total,
                'unread_count': unread,
                'type_distribution': type_counts,
                'broadcast_count': len(self._broadcast_notifications)
            }
        }
    
    def _notification_to_dict(self, notification: Notification) -> Dict[str, Any]:
        return {
            'id': notification.id,
            'user_id': notification.user_id,
            'title': notification.title,
            'content': notification.content,
            'notification_type': notification.notification_type,
            'is_read': notification.is_read,
            'read_time': notification.read_time.isoformat() if notification.read_time else None,
            'reference_id': notification.reference_id,
            'created_at': notification.created_at.isoformat()
        }
