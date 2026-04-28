"""
配送任务交接服务
实现配送任务的交接校验、交接记录、交接审计等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from enum import Enum
import threading
import secrets
from collections import defaultdict

from models import DeliveryTask, DeliveryStatus, Order, OrderStatus, generate_id

class HandoverType(Enum):
    MERCHANT_TO_DELIVERY = "merchant_to_delivery"
    DELIVERY_TO_DELIVERY = "delivery_to_delivery"
    DELIVERY_TO_CUSTOMER = "delivery_to_customer"

class HandoverStatus(Enum):
    PENDING = "pending"
    INITIATED = "initiated"
    VERIFIED = "verified"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"

class VerificationMethod(Enum):
    QR_CODE = "qr_code"
    VERIFICATION_CODE = "verification_code"
    NFC = "nfc"
    GPS = "gps"
    MANUAL = "manual"

@dataclass
class HandoverVerification:
    method: VerificationMethod
    value: str
    verified_at: Optional[datetime] = None
    verified_by: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class HandoverRecord:
    handover_id: str
    task_id: str
    order_id: str
    handover_type: HandoverType
    from_party_id: Optional[str]
    to_party_id: str
    from_party_type: str
    to_party_type: str
    status: HandoverStatus
    created_at: datetime
    initiated_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    failed_at: Optional[datetime] = None
    failure_reason: Optional[str] = None
    verifications: List[HandoverVerification] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class HandoverPolicy:
    handover_type: HandoverType
    required_verifications: List[VerificationMethod]
    optional_verifications: List[VerificationMethod]
    timeout_seconds: int = 300
    max_attempts: int = 3
    require_gps_proximity: bool = False
    gps_proximity_threshold_meters: float = 50.0

class DeliveryHandoverService:
    _instance: Optional['DeliveryHandoverService'] = None
    _lock: threading.Lock = threading.Lock()
    
    DEFAULT_POLICIES = {
        HandoverType.MERCHANT_TO_DELIVERY: HandoverPolicy(
            handover_type=HandoverType.MERCHANT_TO_DELIVERY,
            required_verifications=[VerificationMethod.QR_CODE, VerificationMethod.VERIFICATION_CODE],
            optional_verifications=[VerificationMethod.GPS],
            timeout_seconds=300,
            max_attempts=3,
            require_gps_proximity=False,
            gps_proximity_threshold_meters=100.0
        ),
        HandoverType.DELIVERY_TO_DELIVERY: HandoverPolicy(
            handover_type=HandoverType.DELIVERY_TO_DELIVERY,
            required_verifications=[VerificationMethod.QR_CODE, VerificationMethod.VERIFICATION_CODE],
            optional_verifications=[VerificationMethod.GPS, VerificationMethod.NFC],
            timeout_seconds=600,
            max_attempts=5,
            require_gps_proximity=True,
            gps_proximity_threshold_meters=50.0
        ),
        HandoverType.DELIVERY_TO_CUSTOMER: HandoverPolicy(
            handover_type=HandoverType.DELIVERY_TO_CUSTOMER,
            required_verifications=[VerificationMethod.VERIFICATION_CODE],
            optional_verifications=[VerificationMethod.QR_CODE, VerificationMethod.GPS],
            timeout_seconds=900,
            max_attempts=3,
            require_gps_proximity=False,
            gps_proximity_threshold_meters=200.0
        )
    }
    
    def __new__(cls) -> 'DeliveryHandoverService':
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
        self._handover_records: Dict[str, HandoverRecord] = {}
        self._task_handovers: Dict[str, List[str]] = defaultdict(list)
        self._order_handovers: Dict[str, List[str]] = defaultdict(list)
        
        self._verification_codes: Dict[str, Tuple[str, datetime, int]] = {}
        self._qr_codes: Dict[str, Tuple[str, datetime]] = {}
        
        self._dispatch_service = None
        self._tracking_service = None
        
        self._policies = dict(self.DEFAULT_POLICIES)
        
        self._initialized = True
    
    def link_services(self, dispatch_service: Any = None, tracking_service: Any = None):
        with self._lock:
            if dispatch_service:
                self._dispatch_service = dispatch_service
            if tracking_service:
                self._tracking_service = tracking_service
    
    def set_policy(self, policy: HandoverPolicy):
        with self._lock:
            self._policies[policy.handover_type] = policy
    
    def get_policy(self, handover_type: HandoverType) -> HandoverPolicy:
        with self._lock:
            return self._policies.get(handover_type, self.DEFAULT_POLICIES[handover_type])
    
    def initiate_handover(
        self,
        task_id: str,
        order_id: str,
        handover_type: HandoverType,
        from_party_id: Optional[str],
        to_party_id: str,
        from_party_type: str,
        to_party_type: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        with self._lock:
            policy = self.get_policy(handover_type)
            
            handover_id = generate_id()
            
            verification_code = self._generate_verification_code()
            qr_code_data = self._generate_qr_code_data(handover_id)
            
            self._verification_codes[handover_id] = (
                verification_code,
                datetime.now() + timedelta(seconds=policy.timeout_seconds),
                0
            )
            self._qr_codes[handover_id] = (
                qr_code_data,
                datetime.now() + timedelta(seconds=policy.timeout_seconds)
            )
            
            handover = HandoverRecord(
                handover_id=handover_id,
                task_id=task_id,
                order_id=order_id,
                handover_type=handover_type,
                from_party_id=from_party_id,
                to_party_id=to_party_id,
                from_party_type=from_party_type,
                to_party_type=to_party_type,
                status=HandoverStatus.INITIATED,
                created_at=datetime.now(),
                initiated_at=datetime.now(),
                metadata=metadata or {}
            )
            
            self._handover_records[handover_id] = handover
            self._task_handovers[task_id].append(handover_id)
            self._order_handovers[order_id].append(handover_id)
            
            return {
                'success': True,
                'message': '交接已发起',
                'data': {
                    'handover_id': handover_id,
                    'verification_code': verification_code,
                    'qr_code_data': qr_code_data,
                    'expires_at': (datetime.now() + timedelta(seconds=policy.timeout_seconds)).isoformat(),
                    'required_verifications': [m.value for m in policy.required_verifications],
                    'optional_verifications': [m.value for m in policy.optional_verifications]
                }
            }
    
    def _generate_verification_code(self, length: int = 6) -> str:
        return ''.join(secrets.choice('0123456789') for _ in range(length))
    
    def _generate_qr_code_data(self, handover_id: str) -> str:
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        random_part = secrets.token_hex(8)
        return f"HD:{handover_id}:{timestamp}:{random_part}"
    
    def verify_handover(
        self,
        handover_id: str,
        method: VerificationMethod,
        value: str,
        verifier_id: str,
        verifier_type: str,
        location: Optional[Dict[str, float]] = None
    ) -> Dict[str, Any]:
        with self._lock:
            handover = self._handover_records.get(handover_id)
            if not handover:
                return {
                    'success': False,
                    'message': '交接记录不存在',
                    'code': 'HANDOVER_NOT_FOUND'
                }
            
            if handover.status not in {HandoverStatus.INITIATED, HandoverStatus.VERIFIED}:
                return {
                    'success': False,
                    'message': f'交接状态{handover.status.value}无法进行验证',
                    'code': 'INVALID_HANDOVER_STATUS'
                }
            
            policy = self.get_policy(handover.handover_type)
            
            now = datetime.now()
            is_valid, error_msg = self._verify_value(
                handover_id, method, value, policy
            )
            
            if not is_valid:
                return {
                    'success': False,
                    'message': error_msg,
                    'code': 'VERIFICATION_FAILED'
                }
            
            if policy.require_gps_proximity and location:
                if not self._verify_gps_proximity(handover, location, policy):
                    return {
                        'success': False,
                        'message': '位置验证失败，请靠近交接点',
                        'code': 'GPS_VERIFICATION_FAILED'
                    }
            
            verification = HandoverVerification(
                method=method,
                value=value,
                verified_at=now,
                verified_by=f"{verifier_type}:{verifier_id}",
                metadata={'location': location} if location else {}
            )
            
            handover.verifications.append(verification)
            
            all_verified = self._check_all_required_verifications(handover, policy)
            if all_verified:
                handover.status = HandoverStatus.VERIFIED
                handover.verified_at = now
            
            return {
                'success': True,
                'message': '验证成功',
                'data': {
                    'handover_id': handover_id,
                    'verified_method': method.value,
                    'all_required_verified': all_verified,
                    'current_status': handover.status.value
                }
            }
    
    def _verify_value(
        self,
        handover_id: str,
        method: VerificationMethod,
        value: str,
        policy: HandoverPolicy
    ) -> Tuple[bool, Optional[str]]:
        now = datetime.now()
        
        if method == VerificationMethod.VERIFICATION_CODE:
            if handover_id not in self._verification_codes:
                return False, '验证码无效'
            
            expected_value, expires_at, attempts = self._verification_codes[handover_id]
            
            if now > expires_at:
                del self._verification_codes[handover_id]
                return False, '验证码已过期'
            
            if attempts >= policy.max_attempts:
                del self._verification_codes[handover_id]
                return False, '验证码尝试次数过多'
            
            if value != expected_value:
                self._verification_codes[handover_id] = (expected_value, expires_at, attempts + 1)
                return False, f'验证码错误，剩余尝试次数: {policy.max_attempts - attempts - 1}'
            
            return True, None
        
        elif method == VerificationMethod.QR_CODE:
            if handover_id not in self._qr_codes:
                return False, '二维码无效'
            
            expected_value, expires_at = self._qr_codes[handover_id]
            
            if now > expires_at:
                del self._qr_codes[handover_id]
                return False, '二维码已过期'
            
            if value != expected_value:
                return False, '二维码不匹配'
            
            return True, None
        
        elif method == VerificationMethod.GPS:
            return True, None
        
        elif method == VerificationMethod.MANUAL:
            return True, None
        
        else:
            return False, f'不支持的验证方式: {method.value}'
    
    def _verify_gps_proximity(
        self,
        handover: HandoverRecord,
        current_location: Dict[str, float],
        policy: HandoverPolicy
    ) -> bool:
        if 'target_latitude' in handover.metadata and 'target_longitude' in handover.metadata:
            target_lat = handover.metadata['target_latitude']
            target_lng = handover.metadata['target_longitude']
            
            distance = self._calculate_distance(
                current_location['latitude'], current_location['longitude'],
                target_lat, target_lng
            )
            
            return distance <= policy.gps_proximity_threshold_meters
        
        return True
    
    def _calculate_distance(
        self,
        lat1: float,
        lng1: float,
        lat2: float,
        lng2: float
    ) -> float:
        import math
        
        R = 6371000
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lng2 - lng1)
        
        a = (math.sin(delta_phi / 2) ** 2 +
             math.cos(phi1) * math.cos(phi2) *
             math.sin(delta_lambda / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        return R * c
    
    def _check_all_required_verifications(
        self,
        handover: HandoverRecord,
        policy: HandoverPolicy
    ) -> bool:
        verified_methods = {v.method for v in handover.verifications}
        
        for required in policy.required_verifications:
            if required not in verified_methods:
                return False
        
        return True
    
    def complete_handover(self, handover_id: str) -> Dict[str, Any]:
        with self._lock:
            handover = self._handover_records.get(handover_id)
            if not handover:
                return {
                    'success': False,
                    'message': '交接记录不存在',
                    'code': 'HANDOVER_NOT_FOUND'
                }
            
            policy = self.get_policy(handover.handover_type)
            
            if handover.status != HandoverStatus.VERIFIED:
                if not self._check_all_required_verifications(handover, policy):
                    return {
                        'success': False,
                        'message': '需要完成所有必要验证才能完成交接',
                        'code': 'VERIFICATION_INCOMPLETE'
                    }
            
            handover.status = HandoverStatus.COMPLETED
            handover.completed_at = datetime.now()
            
            if handover_id in self._verification_codes:
                del self._verification_codes[handover_id]
            if handover_id in self._qr_codes:
                del self._qr_codes[handover_id]
            
            return {
                'success': True,
                'message': '交接完成',
                'data': self._handover_to_dict(handover)
            }
    
    def cancel_handover(self, handover_id: str, reason: str) -> Dict[str, Any]:
        with self._lock:
            handover = self._handover_records.get(handover_id)
            if not handover:
                return {
                    'success': False,
                    'message': '交接记录不存在',
                    'code': 'HANDOVER_NOT_FOUND'
                }
            
            if handover.status in {HandoverStatus.COMPLETED, HandoverStatus.CANCELLED}:
                return {
                    'success': False,
                    'message': f'交接状态{handover.status.value}无法取消',
                    'code': 'INVALID_HANDOVER_STATUS'
                }
            
            handover.status = HandoverStatus.CANCELLED
            handover.cancelled_at = datetime.now()
            handover.metadata['cancellation_reason'] = reason
            
            if handover_id in self._verification_codes:
                del self._verification_codes[handover_id]
            if handover_id in self._qr_codes:
                del self._qr_codes[handover_id]
            
            return {
                'success': True,
                'message': '交接已取消',
                'data': self._handover_to_dict(handover)
            }
    
    def get_handover(self, handover_id: str) -> Dict[str, Any]:
        with self._lock:
            handover = self._handover_records.get(handover_id)
            if not handover:
                return {
                    'success': False,
                    'message': '交接记录不存在',
                    'code': 'HANDOVER_NOT_FOUND'
                }
            
            return {
                'success': True,
                'data': self._handover_to_dict(handover)
            }
    
    def get_task_handovers(self, task_id: str) -> Dict[str, Any]:
        with self._lock:
            handover_ids = self._task_handovers.get(task_id, [])
            handovers = [
                self._handover_records[hid] 
                for hid in handover_ids 
                if hid in self._handover_records
            ]
            
            return {
                'success': True,
                'data': {
                    'task_id': task_id,
                    'handovers': [self._handover_to_dict(h) for h in handovers],
                    'count': len(handovers)
                }
            }
    
    def get_order_handovers(self, order_id: str) -> Dict[str, Any]:
        with self._lock:
            handover_ids = self._order_handovers.get(order_id, [])
            handovers = [
                self._handover_records[hid] 
                for hid in handover_ids 
                if hid in self._handover_records
            ]
            
            return {
                'success': True,
                'data': {
                    'order_id': order_id,
                    'handovers': [self._handover_to_dict(h) for h in handovers],
                    'count': len(handovers)
                }
            }
    
    def _handover_to_dict(self, handover: HandoverRecord) -> Dict[str, Any]:
        return {
            'handover_id': handover.handover_id,
            'task_id': handover.task_id,
            'order_id': handover.order_id,
            'handover_type': handover.handover_type.value,
            'from_party_id': handover.from_party_id,
            'to_party_id': handover.to_party_id,
            'from_party_type': handover.from_party_type,
            'to_party_type': handover.to_party_type,
            'status': handover.status.value,
            'created_at': handover.created_at.isoformat(),
            'initiated_at': handover.initiated_at.isoformat() if handover.initiated_at else None,
            'verified_at': handover.verified_at.isoformat() if handover.verified_at else None,
            'completed_at': handover.completed_at.isoformat() if handover.completed_at else None,
            'cancelled_at': handover.cancelled_at.isoformat() if handover.cancelled_at else None,
            'verifications': [
                {
                    'method': v.method.value,
                    'verified_at': v.verified_at.isoformat() if v.verified_at else None,
                    'verified_by': v.verified_by
                }
                for v in handover.verifications
            ]
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        with self._lock:
            status_counts = defaultdict(int)
            type_counts = defaultdict(int)
            
            for handover in self._handover_records.values():
                status_counts[handover.status.value] += 1
                type_counts[handover.handover_type.value] += 1
            
            return {
                'success': True,
                'data': {
                    'total_handovers': len(self._handover_records),
                    'by_status': dict(status_counts),
                    'by_type': dict(type_counts),
                    'pending_verifications': sum(
                        1 for h in self._handover_records.values()
                        if h.status in {HandoverStatus.INITIATED, HandoverStatus.VERIFIED}
                    )
                }
            }

def get_delivery_handover_service() -> DeliveryHandoverService:
    return DeliveryHandoverService()
