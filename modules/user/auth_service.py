"""
用户端 - 认证服务模块
实现注册、登录、登出、密码管理等功能
安全增强：验证码机制、用户名索引、登录失败锁定
"""

import hashlib
import secrets
import re
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Set, Tuple
from dataclasses import dataclass, field
import threading
import jwt

from models import User, UserRole, generate_id
from config.settings import config

current_config = config['default']

@dataclass
class VerificationCode:
    code: str
    phone: str
    purpose: str
    created_at: datetime
    expires_at: datetime
    attempt_count: int = 0
    max_attempts: int = 5

@dataclass
class LoginAttempt:
    phone: str
    failed_count: int = 0
    lock_until: Optional[datetime] = None
    last_attempt: Optional[datetime] = None

class AuthService:
    _instance: Optional['AuthService'] = None
    _lock: threading.Lock = threading.Lock()
    
    def __new__(cls) -> 'AuthService':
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
        
        self._users: Dict[str, User] = {}
        self._tokens: Dict[str, str] = {}
        
        self._phone_to_user: Dict[str, str] = {}
        self._username_to_user: Dict[str, str] = {}
        
        self._verification_codes: Dict[str, VerificationCode] = {}
        self._login_attempts: Dict[str, LoginAttempt] = {}
        
        self._password_policy = {
            'min_length': 8,
            'require_uppercase': True,
            'require_lowercase': True,
            'require_digit': True,
            'require_special': False
        }
        
        self._initialized = True
    
    def _hash_password(self, password: str, salt: str = None) -> str:
        if salt is None:
            salt = secrets.token_hex(16)
        password_hash = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt.encode('utf-8'),
            100000
        )
        return f"{salt}${password_hash.hex()}"
    
    def _verify_password(self, password: str, password_hash: str) -> bool:
        salt, stored_hash = password_hash.split('$')
        computed_hash = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt.encode('utf-8'),
            100000
        ).hex()
        return secrets.compare_digest(stored_hash, computed_hash)
    
    def _validate_password(self, password: str) -> Tuple[bool, Optional[str]]:
        if len(password) < self._password_policy['min_length']:
            return False, f"密码长度至少需要{self._password_policy['min_length']}个字符"
        
        if self._password_policy['require_uppercase'] and not re.search(r'[A-Z]', password):
            return False, "密码需要包含至少一个大写字母"
        
        if self._password_policy['require_lowercase'] and not re.search(r'[a-z]', password):
            return False, "密码需要包含至少一个小写字母"
        
        if self._password_policy['require_digit'] and not re.search(r'\d', password):
            return False, "密码需要包含至少一个数字"
        
        if self._password_policy['require_special'] and not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            return False, "密码需要包含至少一个特殊字符"
        
        common_passwords = {
            'password', '12345678', 'qwertyui', 'asdfghjk',
            'password123', 'admin123', 'root123', 'test123'
        }
        if password.lower() in common_passwords:
            return False, "请使用更强的密码，避免使用常见密码"
        
        return True, None
    
    def _validate_phone(self, phone: str) -> bool:
        if not phone or len(phone) != 11:
            return False
        if not phone.startswith(('13', '14', '15', '17', '18', '19')):
            return False
        return phone.isdigit()
    
    def _generate_token(self, user: User) -> str:
        payload = {
            'user_id': user.id,
            'username': user.username,
            'role': user.role.value,
            'exp': datetime.utcnow() + current_config.JWT_ACCESS_TOKEN_EXPIRES,
            'iat': datetime.utcnow(),
            'jti': secrets.token_hex(16)
        }
        token = jwt.encode(payload, current_config.SECRET_KEY, algorithm='HS256')
        with self._lock:
            self._tokens[token] = user.id
        return token
    
    def _check_login_locked(self, phone: str) -> Tuple[bool, Optional[str]]:
        with self._lock:
            attempt = self._login_attempts.get(phone)
            if not attempt:
                return False, None
            
            if attempt.lock_until and datetime.now() < attempt.lock_until:
                remaining = (attempt.lock_until - datetime.now()).total_seconds()
                return True, f"账户已被临时锁定，请在{int(remaining)}秒后重试"
        
        return False, None
    
    def _record_login_failure(self, phone: str):
        with self._lock:
            if phone not in self._login_attempts:
                self._login_attempts[phone] = LoginAttempt(phone=phone)
            
            attempt = self._login_attempts[phone]
            attempt.failed_count += 1
            attempt.last_attempt = datetime.now()
            
            if attempt.failed_count >= 5:
                lock_duration = min(attempt.failed_count * 60, 3600)
                attempt.lock_until = datetime.now() + timedelta(seconds=lock_duration)
    
    def _clear_login_attempts(self, phone: str):
        with self._lock:
            if phone in self._login_attempts:
                self._login_attempts[phone].failed_count = 0
                self._login_attempts[phone].lock_until = None
    
    def _generate_verification_code(self) -> str:
        return ''.join([str(secrets.randbelow(10)) for _ in range(6)])
    
    def send_verification_code(
        self,
        phone: str,
        purpose: str,
        expires_in_seconds: int = 300
    ) -> Dict[str, Any]:
        if not self._validate_phone(phone):
            return {
                'success': False,
                'message': '请输入有效的手机号',
                'code': 'INVALID_PHONE'
            }
        
        valid_purposes = ['register', 'reset_password', 'login_2fa']
        if purpose not in valid_purposes:
            return {
                'success': False,
                'message': '无效的验证码用途',
                'code': 'INVALID_PURPOSE'
            }
        
        code = self._generate_verification_code()
        now = datetime.now()
        expires_at = now + timedelta(seconds=expires_in_seconds)
        
        verification_code = VerificationCode(
            code=code,
            phone=phone,
            purpose=purpose,
            created_at=now,
            expires_at=expires_at
        )
        
        cache_key = f"{phone}:{purpose}"
        with self._lock:
            self._verification_codes[cache_key] = verification_code
        
        print(f"[短信模拟] 向 {phone} 发送验证码: {code} (用途: {purpose})")
        
        return {
            'success': True,
            'message': '验证码已发送',
            'data': {
                'phone': phone,
                'purpose': purpose,
                'expires_at': expires_at.isoformat()
            }
        }
    
    def _verify_code(
        self,
        phone: str,
        code: str,
        purpose: str
    ) -> Tuple[bool, Optional[str]]:
        cache_key = f"{phone}:{purpose}"
        
        with self._lock:
            verification = self._verification_codes.get(cache_key)
            
            if not verification:
                return False, "验证码不存在或已过期"
            
            if datetime.now() > verification.expires_at:
                del self._verification_codes[cache_key]
                return False, "验证码已过期"
            
            verification.attempt_count += 1
            
            if verification.attempt_count > verification.max_attempts:
                del self._verification_codes[cache_key]
                return False, "验证次数过多，请重新获取验证码"
            
            if not secrets.compare_digest(verification.code, code):
                return False, "验证码错误"
            
            del self._verification_codes[cache_key]
        
        return True, None
    
    def register(
        self,
        username: str,
        password: str,
        phone: str,
        verification_code: Optional[str] = None,
        email: Optional[str] = None,
        role: UserRole = UserRole.CUSTOMER
    ) -> Dict[str, Any]:
        if not self._validate_phone(phone):
            return {
                'success': False,
                'message': '请输入有效的手机号',
                'code': 'INVALID_PHONE'
            }
        
        is_valid, error_msg = self._validate_password(password)
        if not is_valid:
            return {
                'success': False,
                'message': error_msg,
                'code': 'INVALID_PASSWORD'
            }
        
        if verification_code:
            is_verified, verify_msg = self._verify_code(phone, verification_code, 'register')
            if not is_verified:
                return {
                    'success': False,
                    'message': verify_msg,
                    'code': 'VERIFICATION_FAILED'
                }
        
        with self._lock:
            if phone in self._phone_to_user:
                return {
                    'success': False,
                    'message': '该手机号已被注册',
                    'code': 'PHONE_EXISTS'
                }
            
            if username in self._username_to_user:
                return {
                    'success': False,
                    'message': '该用户名已被使用',
                    'code': 'USERNAME_EXISTS'
                }
            
            user_id = generate_id()
            password_hash = self._hash_password(password)
            
            user = User(
                id=user_id,
                username=username,
                password_hash=password_hash,
                phone=phone,
                email=email,
                role=role,
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            
            self._users[user_id] = user
            self._phone_to_user[phone] = user_id
            self._username_to_user[username] = user_id
        
        token = self._generate_token(user)
        
        return {
            'success': True,
            'message': '注册成功',
            'data': {
                'user': user.to_dict(),
                'token': token
            }
        }
    
    def login(
        self,
        phone: str,
        password: str,
        verification_code_2fa: Optional[str] = None
    ) -> Dict[str, Any]:
        if not self._validate_phone(phone):
            return {
                'success': False,
                'message': '请输入有效的手机号',
                'code': 'INVALID_PHONE'
            }
        
        is_locked, lock_msg = self._check_login_locked(phone)
        if is_locked:
            return {
                'success': False,
                'message': lock_msg,
                'code': 'ACCOUNT_LOCKED'
            }
        
        with self._lock:
            user_id = self._phone_to_user.get(phone)
            if not user_id:
                self._record_login_failure(phone)
                return {
                    'success': False,
                    'message': '手机号或密码错误',
                    'code': 'INVALID_CREDENTIALS'
                }
            
            user = self._users.get(user_id)
            if not user or not self._verify_password(password, user.password_hash):
                self._record_login_failure(phone)
                return {
                    'success': False,
                    'message': '手机号或密码错误',
                    'code': 'INVALID_CREDENTIALS'
                }
        
        if not user.is_active:
            return {
                'success': False,
                'message': '账户已被禁用',
                'code': 'ACCOUNT_DISABLED'
            }
        
        if verification_code_2fa:
            is_verified, verify_msg = self._verify_code(phone, verification_code_2fa, 'login_2fa')
            if not is_verified:
                return {
                    'success': False,
                    'message': verify_msg,
                    'code': '2FA_FAILED'
                }
        
        self._clear_login_attempts(phone)
        token = self._generate_token(user)
        
        return {
            'success': True,
            'message': '登录成功',
            'data': {
                'user': user.to_dict(),
                'token': token
            }
        }
    
    def logout(self, token: str) -> Dict[str, Any]:
        with self._lock:
            if token in self._tokens:
                del self._tokens[token]
                return {
                    'success': True,
                    'message': '登出成功'
                }
        
        return {
            'success': False,
            'message': '无效的令牌',
            'code': 'INVALID_TOKEN'
        }
    
    def verify_token(self, token: str) -> Optional[User]:
        try:
            payload = jwt.decode(token, current_config.SECRET_KEY, algorithms=['HS256'])
            user_id = payload.get('user_id')
            
            with self._lock:
                if token not in self._tokens or self._tokens[token] != user_id:
                    return None
                
                return self._users.get(user_id)
        except jwt.ExpiredSignatureError:
            with self._lock:
                if token in self._tokens:
                    del self._tokens[token]
            return None
        except jwt.InvalidTokenError:
            return None
    
    def change_password(
        self,
        user_id: str,
        old_password: str,
        new_password: str
    ) -> Dict[str, Any]:
        with self._lock:
            user = self._users.get(user_id)
            if not user:
                return {
                    'success': False,
                    'message': '用户不存在',
                    'code': 'USER_NOT_FOUND'
                }
            
            if not self._verify_password(old_password, user.password_hash):
                return {
                    'success': False,
                    'message': '原密码错误',
                    'code': 'INVALID_PASSWORD'
                }
            
            is_valid, error_msg = self._validate_password(new_password)
            if not is_valid:
                return {
                    'success': False,
                    'message': error_msg,
                    'code': 'INVALID_PASSWORD'
                }
            
            user.password_hash = self._hash_password(new_password)
            user.updated_at = datetime.now()
        
        return {
            'success': True,
            'message': '密码修改成功'
        }
    
    def reset_password(
        self,
        phone: str,
        verification_code: str,
        new_password: str
    ) -> Dict[str, Any]:
        if not self._validate_phone(phone):
            return {
                'success': False,
                'message': '请输入有效的手机号',
                'code': 'INVALID_PHONE'
            }
        
        is_verified, verify_msg = self._verify_code(phone, verification_code, 'reset_password')
        if not is_verified:
            return {
                'success': False,
                'message': verify_msg,
                'code': 'VERIFICATION_FAILED'
            }
        
        is_valid, error_msg = self._validate_password(new_password)
        if not is_valid:
            return {
                'success': False,
                'message': error_msg,
                'code': 'INVALID_PASSWORD'
            }
        
        with self._lock:
            user_id = self._phone_to_user.get(phone)
            if not user_id:
                return {
                    'success': False,
                    'message': '手机号未注册',
                    'code': 'PHONE_NOT_FOUND'
                }
            
            user = self._users.get(user_id)
            if not user:
                return {
                    'success': False,
                    'message': '用户不存在',
                    'code': 'USER_NOT_FOUND'
                }
            
            user.password_hash = self._hash_password(new_password)
            user.updated_at = datetime.now()
            
            self._clear_login_attempts(phone)
        
        return {
            'success': True,
            'message': '密码重置成功'
        }
    
    def get_user_info(self, user_id: str) -> Dict[str, Any]:
        with self._lock:
            user = self._users.get(user_id)
            if not user:
                return {
                    'success': False,
                    'message': '用户不存在',
                    'code': 'USER_NOT_FOUND'
                }
            
            return {
                'success': True,
                'data': user.to_dict()
            }
    
    def update_user_info(
        self,
        user_id: str,
        username: Optional[str] = None,
        email: Optional[str] = None,
        avatar: Optional[str] = None
    ) -> Dict[str, Any]:
        with self._lock:
            user = self._users.get(user_id)
            if not user:
                return {
                    'success': False,
                    'message': '用户不存在',
                    'code': 'USER_NOT_FOUND'
                }
            
            if username and username != user.username:
                if username in self._username_to_user:
                    existing_user_id = self._username_to_user[username]
                    if existing_user_id != user_id:
                        return {
                            'success': False,
                            'message': '该用户名已被使用',
                            'code': 'USERNAME_EXISTS'
                        }
                
                del self._username_to_user[user.username]
                self._username_to_user[username] = user_id
                user.username = username
            
            if email is not None:
                user.email = email
            
            if avatar is not None:
                user.avatar = avatar
            
            user.updated_at = datetime.now()
        
        return {
            'success': True,
            'message': '信息更新成功',
            'data': user.to_dict()
        }
    
    def get_login_status(self, phone: str) -> Dict[str, Any]:
        with self._lock:
            attempt = self._login_attempts.get(phone)
            if not attempt:
                return {
                    'success': True,
                    'data': {
                        'failed_count': 0,
                        'is_locked': False
                    }
                }
            
            is_locked = attempt.lock_until is not None and datetime.now() < attempt.lock_until
            lock_remaining = 0
            if attempt.lock_until:
                remaining = (attempt.lock_until - datetime.now()).total_seconds()
                lock_remaining = max(0, int(remaining))
            
            return {
                'success': True,
                'data': {
                    'failed_count': attempt.failed_count,
                    'is_locked': is_locked,
                    'lock_remaining_seconds': lock_remaining
                }
            }
