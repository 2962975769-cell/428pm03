"""
支付密钥管理服务
实现支付密钥的动态管理、加密存储、密钥轮换等功能
"""

import os
import base64
import json
import secrets
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum
import threading
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend

try:
    from cryptography.fernet import Fernet
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False
    Fernet = None

from config.security import get_security_config, is_production, mask_sensitive_data

class KeyStatus(Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ROTATED = "rotated"
    REVOKED = "revoked"

class PaymentGateway(Enum):
    ALIPAY = "alipay"
    WECHAT = "wechat"
    UNIONPAY = "unionpay"

@dataclass
class PaymentKey:
    key_id: str
    gateway: PaymentGateway
    encrypted_value: str
    key_version: int
    status: KeyStatus
    created_at: datetime
    activated_at: Optional[datetime] = None
    rotated_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

class PaymentKeyManager:
    _instance: Optional['PaymentKeyManager'] = None
    _lock: threading.Lock = threading.Lock()
    
    def __new__(cls) -> 'PaymentKeyManager':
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
        self._keys: Dict[str, PaymentKey] = {}
        self._active_keys: Dict[PaymentGateway, str] = {}
        self._key_versions: Dict[PaymentGateway, int] = defaultdict(int)
        
        self._crypto_key: Optional[bytes] = None
        self._fernet: Optional[Fernet] = None
        
        self._key_rotation_days: int = 90
        self._key_warning_days: int = 7
        
        self._initialized = True
        self._init_crypto()
    
    def _init_crypto(self):
        if not CRYPTO_AVAILABLE:
            print("[Security Warning] cryptography library not installed. Payment keys will not be encrypted.")
            return
        
        security_config = get_security_config()
        master_key = security_config.PAYMENT_GATEWAY_ENCRYPTION_KEY
        
        salt = os.urandom(16)
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
            backend=default_backend()
        )
        
        key_material = kdf.derive(master_key.encode())
        self._crypto_key = base64.urlsafe_b64encode(key_material)
        self._fernet = Fernet(self._crypto_key)
    
    def _encrypt(self, plaintext: str) -> str:
        if not self._fernet or not CRYPTO_AVAILABLE:
            return plaintext
        
        encrypted = self._fernet.encrypt(plaintext.encode())
        return base64.b64encode(encrypted).decode()
    
    def _decrypt(self, encrypted_text: str) -> str:
        if not self._fernet or not CRYPTO_AVAILABLE:
            return encrypted_text
        
        encrypted = base64.b64decode(encrypted_text.encode())
        decrypted = self._fernet.decrypt(encrypted)
        return decrypted.decode()
    
    def _generate_key_id(self) -> str:
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        random_part = secrets.token_hex(8).upper()
        return f"PK{timestamp}{random_part}"
    
    def store_key(
        self,
        gateway: PaymentGateway,
        key_value: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        with self._lock:
            self._key_versions[gateway] += 1
            
            key_id = self._generate_key_id()
            encrypted_value = self._encrypt(key_value)
            
            payment_key = PaymentKey(
                key_id=key_id,
                gateway=gateway,
                encrypted_value=encrypted_value,
                key_version=self._key_versions[gateway],
                status=KeyStatus.INACTIVE,
                created_at=datetime.now(),
                metadata=metadata or {}
            )
            
            self._keys[key_id] = payment_key
            
            return {
                'success': True,
                'data': {
                    'key_id': key_id,
                    'gateway': gateway.value,
                    'version': payment_key.key_version,
                    'status': payment_key.status.value,
                    'created_at': payment_key.created_at.isoformat()
                }
            }
    
    def activate_key(self, key_id: str) -> Dict[str, Any]:
        with self._lock:
            key = self._keys.get(key_id)
            if not key:
                return {
                    'success': False,
                    'message': '密钥不存在',
                    'code': 'KEY_NOT_FOUND'
                }
            
            if key.status == KeyStatus.ACTIVE:
                return {
                    'success': True,
                    'message': '密钥已经是激活状态',
                    'data': {
                        'key_id': key_id,
                        'status': key.status.value
                    }
                }
            
            if key.status == KeyStatus.REVOKED:
                return {
                    'success': False,
                    'message': '已撤销的密钥无法激活',
                    'code': 'KEY_REVOKED'
                }
            
            old_active_key_id = self._active_keys.get(key.gateway)
            
            if old_active_key_id:
                old_key = self._keys.get(old_active_key_id)
                if old_key:
                    old_key.status = KeyStatus.ROTATED
                    old_key.rotated_at = datetime.now()
            
            key.status = KeyStatus.ACTIVE
            key.activated_at = datetime.now()
            self._active_keys[key.gateway] = key_id
            
            return {
                'success': True,
                'message': '密钥激活成功',
                'data': {
                    'key_id': key_id,
                    'gateway': key.gateway.value,
                    'status': key.status.value,
                    'activated_at': key.activated_at.isoformat()
                }
            }
    
    def get_active_key(self, gateway: PaymentGateway) -> Dict[str, Any]:
        with self._lock:
            key_id = self._active_keys.get(gateway)
            if not key_id:
                return {
                    'success': False,
                    'message': '没有激活的密钥',
                    'code': 'NO_ACTIVE_KEY'
                }
            
            key = self._keys.get(key_id)
            if not key:
                return {
                    'success': False,
                    'message': '密钥不存在',
                    'code': 'KEY_NOT_FOUND'
                }
            
            if key.status != KeyStatus.ACTIVE:
                return {
                    'success': False,
                    'message': '密钥不是激活状态',
                    'code': 'KEY_NOT_ACTIVE'
                }
            
            days_since_activation = 0
            if key.activated_at:
                days_since_activation = (datetime.now() - key.activated_at).days
            
            needs_rotation = days_since_activation >= self._key_rotation_days
            warning_rotation = days_since_rotation >= (self._key_rotation_days - self._key_warning_days)
            
            return {
                'success': True,
                'data': {
                    'key_id': key.key_id,
                    'gateway': key.gateway.value,
                    'version': key.key_version,
                    'status': key.status.value,
                    'created_at': key.created_at.isoformat(),
                    'activated_at': key.activated_at.isoformat() if key.activated_at else None,
                    'days_active': days_since_activation,
                    'needs_rotation': needs_rotation,
                    'warning_rotation': warning_rotation
                }
            }
    
    def get_key_value(self, gateway: PaymentGateway) -> Dict[str, Any]:
        result = self.get_active_key(gateway)
        if not result['success']:
            return result
        
        key_id = result['data']['key_id']
        
        with self._lock:
            key = self._keys.get(key_id)
            if not key:
                return {
                    'success': False,
                    'message': '密钥不存在',
                    'code': 'KEY_NOT_FOUND'
                }
            
            try:
                plaintext_value = self._decrypt(key.encrypted_value)
            except Exception as e:
                return {
                    'success': False,
                    'message': f'密钥解密失败: {str(e)}',
                    'code': 'DECRYPTION_FAILED'
                }
            
            return {
                'success': True,
                'data': {
                    'key_id': key.key_id,
                    'gateway': key.gateway.value,
                    'key_value': plaintext_value,
                    'version': key.key_version
                }
            }
    
    def revoke_key(self, key_id: str, reason: str) -> Dict[str, Any]:
        with self._lock:
            key = self._keys.get(key_id)
            if not key:
                return {
                    'success': False,
                    'message': '密钥不存在',
                    'code': 'KEY_NOT_FOUND'
                }
            
            if key.status == KeyStatus.REVOKED:
                return {
                    'success': True,
                    'message': '密钥已经被撤销',
                    'data': {
                        'key_id': key_id,
                        'status': key.status.value
                    }
                }
            
            if key.status == KeyStatus.ACTIVE:
                return {
                    'success': False,
                    'message': '无法撤销激活状态的密钥，请先旋转密钥',
                    'code': 'CANNOT_REVOKE_ACTIVE'
                }
            
            key.status = KeyStatus.REVOKED
            key.revoked_at = datetime.now()
            key.metadata['revocation_reason'] = reason
            
            return {
                'success': True,
                'message': '密钥已撤销',
                'data': {
                    'key_id': key_id,
                    'gateway': key.gateway.value,
                    'status': key.status.value,
                    'revoked_at': key.revoked_at.isoformat(),
                    'revocation_reason': reason
                }
            }
    
    def rotate_key(
        self,
        gateway: PaymentGateway,
        new_key_value: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        old_key_result = self.get_active_key(gateway)
        
        store_result = self.store_key(gateway, new_key_value, metadata)
        if not store_result['success']:
            return store_result
        
        new_key_id = store_result['data']['key_id']
        
        activate_result = self.activate_key(new_key_id)
        if not activate_result['success']:
            return activate_result
        
        return {
            'success': True,
            'message': '密钥轮换成功',
            'data': {
                'old_key_id': old_key_result['data'].get('key_id') if old_key_result['success'] else None,
                'new_key_id': new_key_id,
                'gateway': gateway.value,
                'status': 'rotated'
            }
        }
    
    def list_keys(
        self,
        gateway: Optional[PaymentGateway] = None,
        status: Optional[KeyStatus] = None
    ) -> Dict[str, Any]:
        with self._lock:
            keys = list(self._keys.values())
            
            if gateway:
                keys = [k for k in keys if k.gateway == gateway]
            
            if status:
                keys = [k for k in keys if k.status == status]
            
            keys.sort(key=lambda x: x.created_at, reverse=True)
            
            return {
                'success': True,
                'data': {
                    'keys': [
                        {
                            'key_id': k.key_id,
                            'gateway': k.gateway.value,
                            'version': k.key_version,
                            'status': k.status.value,
                            'created_at': k.created_at.isoformat(),
                            'activated_at': k.activated_at.isoformat() if k.activated_at else None,
                            'rotated_at': k.rotated_at.isoformat() if k.rotated_at else None,
                            'revoked_at': k.revoked_at.isoformat() if k.revoked_at else None
                        }
                        for k in keys
                    ],
                    'total': len(keys)
                }
            }
    
    def get_rotation_status(self) -> Dict[str, Any]:
        with self._lock:
            status = {}
            
            for gateway in PaymentGateway:
                key_id = self._active_keys.get(gateway)
                if key_id:
                    key = self._keys.get(key_id)
                    if key and key.activated_at:
                        days_active = (datetime.now() - key.activated_at).days
                        status[gateway.value] = {
                            'key_id': key_id,
                            'version': key.key_version,
                            'days_active': days_active,
                            'rotation_due_in_days': max(0, self._key_rotation_days - days_active),
                            'needs_rotation': days_active >= self._key_rotation_days,
                            'warning': days_active >= (self._key_rotation_days - self._key_warning_days)
                        }
                    else:
                        status[gateway.value] = {
                            'key_id': key_id,
                            'status': 'active_but_no_activation_date'
                        }
                else:
                    status[gateway.value] = {
                        'status': 'no_active_key'
                    }
            
            return {
                'success': True,
                'data': {
                    'rotation_policy_days': self._key_rotation_days,
                    'warning_days': self._key_warning_days,
                    'gateways': status
                }
            }
    
    def validate_keys(self) -> Tuple[bool, List[str]]:
        issues = []
        
        for gateway in PaymentGateway:
            result = self.get_active_key(gateway)
            if not result['success']:
                if is_production():
                    issues.append(f"{gateway.value}: 没有激活的支付密钥")
            else:
                if result['data'].get('needs_rotation'):
                    issues.append(f"{gateway.value}: 密钥需要轮换")
                elif result['data'].get('warning_rotation'):
                    issues.append(f"{gateway.value}: 密钥即将到期，建议轮换")
        
        return len(issues) == 0, issues

def get_payment_key_manager() -> PaymentKeyManager:
    return PaymentKeyManager()
