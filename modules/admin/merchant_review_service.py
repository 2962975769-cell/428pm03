"""
系统管理端 - 商家审核服务模块
实现商家入驻审核、资质验证、状态管理等功能
"""

from datetime import datetime
from typing import Dict, Any, Optional, List
from decimal import Decimal

from models import Merchant, MerchantStatus, generate_id

class MerchantReviewService:
    def __init__(self):
        self._merchants: Dict[str, Merchant] = {}
        self._owner_merchants: Dict[str, List[str]] = {}
        self._review_logs: Dict[str, List[Dict[str, Any]]] = {}
    
    def submit_merchant_application(
        self,
        owner_id: str,
        name: str,
        description: str,
        phone: str,
        address: str,
        longitude: float,
        latitude: float,
        category: str,
        min_order_amount: Decimal,
        delivery_fee: Decimal,
        opening_time: str,
        closing_time: str,
        business_license: str,
        health_license: str,
        logo: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        if not name or len(name.strip()) == 0:
            return {
                'success': False,
                'message': '商家名称不能为空',
                'code': 'NAME_REQUIRED'
            }
        
        if not phone or len(phone) != 11:
            return {
                'success': False,
                'message': '请输入有效的手机号',
                'code': 'INVALID_PHONE'
            }
        
        if not business_license:
            return {
                'success': False,
                'message': '请上传营业执照',
                'code': 'LICENSE_REQUIRED'
            }
        
        if not health_license:
            return {
                'success': False,
                'message': '请上传卫生许可证',
                'code': 'HEALTH_LICENSE_REQUIRED'
            }
        
        merchant_id = generate_id()
        
        merchant = Merchant(
            id=merchant_id,
            name=name,
            description=description,
            logo=logo,
            phone=phone,
            address=address,
            longitude=longitude,
            latitude=latitude,
            category=category,
            rating=5.0,
            review_count=0,
            min_order_amount=min_order_amount,
            delivery_fee=delivery_fee,
            opening_time=opening_time,
            closing_time=closing_time,
            status=MerchantStatus.PENDING_REVIEW,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            owner_id=owner_id,
            business_license=business_license,
            health_license=health_license,
            tags=tags or [],
            monthly_sales=0
        )
        
        self._merchants[merchant_id] = merchant
        
        if owner_id not in self._owner_merchants:
            self._owner_merchants[owner_id] = []
        self._owner_merchants[owner_id].append(merchant_id)
        
        return {
            'success': True,
            'message': '商家申请已提交，请等待审核',
            'data': self._merchant_to_dict(merchant)
        }
    
    def get_pending_reviews(self, page: int = 1, page_size: int = 10) -> Dict[str, Any]:
        pending_merchants = [
            m for m in self._merchants.values()
            if m.status == MerchantStatus.PENDING_REVIEW
        ]
        
        pending_merchants.sort(key=lambda x: x.created_at)
        
        total = len(pending_merchants)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = pending_merchants[start:end]
        
        return {
            'success': True,
            'data': {
                'merchants': [self._merchant_to_dict(m) for m in paginated],
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def get_merchant_detail(self, merchant_id: str) -> Dict[str, Any]:
        merchant = self._merchants.get(merchant_id)
        if not merchant:
            return {
                'success': False,
                'message': '商家不存在',
                'code': 'MERCHANT_NOT_FOUND'
            }
        
        return {
            'success': True,
            'data': self._merchant_to_dict(merchant, include_details=True)
        }
    
    def approve_merchant(
        self,
        merchant_id: str,
        admin_id: str,
        comment: Optional[str] = None
    ) -> Dict[str, Any]:
        merchant = self._merchants.get(merchant_id)
        if not merchant:
            return {
                'success': False,
                'message': '商家不存在',
                'code': 'MERCHANT_NOT_FOUND'
            }
        
        if merchant.status != MerchantStatus.PENDING_REVIEW:
            return {
                'success': False,
                'message': '该商家不在待审核状态',
                'code': 'INVALID_STATUS'
            }
        
        merchant.status = MerchantStatus.APPROVED
        merchant.updated_at = datetime.now()
        
        self._add_review_log(
            merchant_id=merchant_id,
            admin_id=admin_id,
            action='approve',
            comment=comment or '审核通过'
        )
        
        return {
            'success': True,
            'message': '商家审核通过',
            'data': self._merchant_to_dict(merchant)
        }
    
    def reject_merchant(
        self,
        merchant_id: str,
        admin_id: str,
        reason: str
    ) -> Dict[str, Any]:
        if not reason or len(reason.strip()) < 5:
            return {
                'success': False,
                'message': '请填写拒绝原因（至少5个字符）',
                'code': 'REASON_REQUIRED'
            }
        
        merchant = self._merchants.get(merchant_id)
        if not merchant:
            return {
                'success': False,
                'message': '商家不存在',
                'code': 'MERCHANT_NOT_FOUND'
            }
        
        if merchant.status != MerchantStatus.PENDING_REVIEW:
            return {
                'success': False,
                'message': '该商家不在待审核状态',
                'code': 'INVALID_STATUS'
            }
        
        merchant.status = MerchantStatus.REJECTED
        merchant.updated_at = datetime.now()
        
        self._add_review_log(
            merchant_id=merchant_id,
            admin_id=admin_id,
            action='reject',
            comment=f'拒绝原因：{reason}'
        )
        
        return {
            'success': True,
            'message': '商家审核拒绝',
            'data': self._merchant_to_dict(merchant)
        }
    
    def suspend_merchant(
        self,
        merchant_id: str,
        admin_id: str,
        reason: str
    ) -> Dict[str, Any]:
        if not reason or len(reason.strip()) < 5:
            return {
                'success': False,
                'message': '请填写暂停原因（至少5个字符）',
                'code': 'REASON_REQUIRED'
            }
        
        merchant = self._merchants.get(merchant_id)
        if not merchant:
            return {
                'success': False,
                'message': '商家不存在',
                'code': 'MERCHANT_NOT_FOUND'
            }
        
        if merchant.status != MerchantStatus.APPROVED:
            return {
                'success': False,
                'message': '只能暂停已通过审核的商家',
                'code': 'INVALID_STATUS'
            }
        
        merchant.status = MerchantStatus.SUSPENDED
        merchant.updated_at = datetime.now()
        
        self._add_review_log(
            merchant_id=merchant_id,
            admin_id=admin_id,
            action='suspend',
            comment=f'暂停原因：{reason}'
        )
        
        return {
            'success': True,
            'message': '商家已暂停营业',
            'data': self._merchant_to_dict(merchant)
        }
    
    def reinstate_merchant(
        self,
        merchant_id: str,
        admin_id: str
    ) -> Dict[str, Any]:
        merchant = self._merchants.get(merchant_id)
        if not merchant:
            return {
                'success': False,
                'message': '商家不存在',
                'code': 'MERCHANT_NOT_FOUND'
            }
        
        if merchant.status != MerchantStatus.SUSPENDED:
            return {
                'success': False,
                'message': '只能恢复已暂停的商家',
                'code': 'INVALID_STATUS'
            }
        
        merchant.status = MerchantStatus.APPROVED
        merchant.updated_at = datetime.now()
        
        self._add_review_log(
            merchant_id=merchant_id,
            admin_id=admin_id,
            action='reinstate',
            comment='恢复营业'
        )
        
        return {
            'success': True,
            'message': '商家已恢复营业',
            'data': self._merchant_to_dict(merchant)
        }
    
    def get_all_merchants(
        self,
        status: Optional[MerchantStatus] = None,
        page: int = 1,
        page_size: int = 10
    ) -> Dict[str, Any]:
        merchants = list(self._merchants.values())
        
        if status:
            merchants = [m for m in merchants if m.status == status]
        
        merchants.sort(key=lambda x: x.created_at, reverse=True)
        
        total = len(merchants)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = merchants[start:end]
        
        stats = self._get_merchant_stats()
        
        return {
            'success': True,
            'data': {
                'merchants': [self._merchant_to_dict(m) for m in paginated],
                'stats': stats,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def get_review_history(self, merchant_id: str) -> Dict[str, Any]:
        merchant = self._merchants.get(merchant_id)
        if not merchant:
            return {
                'success': False,
                'message': '商家不存在',
                'code': 'MERCHANT_NOT_FOUND'
            }
        
        logs = self._review_logs.get(merchant_id, [])
        logs.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return {
            'success': True,
            'data': {
                'merchant_id': merchant_id,
                'merchant_name': merchant.name,
                'review_logs': logs
            }
        }
    
    def _add_review_log(
        self,
        merchant_id: str,
        admin_id: str,
        action: str,
        comment: str
    ):
        if merchant_id not in self._review_logs:
            self._review_logs[merchant_id] = []
        
        self._review_logs[merchant_id].append({
            'admin_id': admin_id,
            'action': action,
            'comment': comment,
            'timestamp': datetime.now().isoformat()
        })
    
    def _get_merchant_stats(self) -> Dict[str, Any]:
        stats = {
            'total': 0,
            'pending_review': 0,
            'approved': 0,
            'rejected': 0,
            'suspended': 0,
            'closed': 0
        }
        
        for merchant in self._merchants.values():
            stats['total'] += 1
            if merchant.status == MerchantStatus.PENDING_REVIEW:
                stats['pending_review'] += 1
            elif merchant.status == MerchantStatus.APPROVED:
                stats['approved'] += 1
            elif merchant.status == MerchantStatus.REJECTED:
                stats['rejected'] += 1
            elif merchant.status == MerchantStatus.SUSPENDED:
                stats['suspended'] += 1
            elif merchant.status == MerchantStatus.CLOSED:
                stats['closed'] += 1
        
        return stats
    
    def _merchant_to_dict(
        self,
        merchant: Merchant,
        include_details: bool = False
    ) -> Dict[str, Any]:
        base = {
            'id': merchant.id,
            'name': merchant.name,
            'description': merchant.description,
            'logo': merchant.logo,
            'phone': merchant.phone,
            'address': merchant.address,
            'longitude': merchant.longitude,
            'latitude': merchant.latitude,
            'category': merchant.category,
            'rating': merchant.rating,
            'review_count': merchant.review_count,
            'min_order_amount': float(merchant.min_order_amount),
            'delivery_fee': float(merchant.delivery_fee),
            'opening_time': merchant.opening_time,
            'closing_time': merchant.closing_time,
            'status': merchant.status.value,
            'created_at': merchant.created_at.isoformat(),
            'updated_at': merchant.updated_at.isoformat(),
            'owner_id': merchant.owner_id,
            'tags': merchant.tags,
            'monthly_sales': merchant.monthly_sales,
            'is_open': merchant.is_open()
        }
        
        if include_details:
            base['business_license'] = merchant.business_license
            base['health_license'] = merchant.health_license
        
        return base
