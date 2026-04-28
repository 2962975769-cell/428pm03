"""
安全配置模块
管理敏感信息、加密密钥、安全策略等
"""

import os
import secrets
from typing import Dict, Any, Optional
from datetime import timedelta
from dataclasses import dataclass, field
from enum import Enum

class SecurityLevel(Enum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"

@dataclass
class SecurityConfig:
    security_level: SecurityLevel
    
    SECRET_KEY: str = field(init=False)
    JWT_SECRET_KEY: str = field(init=False)
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRES: timedelta = field(init=False)
    JWT_REFRESH_TOKEN_EXPIRES: timedelta = field(init=False)
    
    PASSWORD_MIN_LENGTH: int = 8
    PASSWORD_REQUIRE_UPPERCASE: bool = True
    PASSWORD_REQUIRE_LOWERCASE: bool = True
    PASSWORD_REQUIRE_DIGIT: bool = True
    PASSWORD_REQUIRE_SPECIAL: bool = False
    PASSWORD_MAX_ATTEMPTS: int = 5
    PASSWORD_LOCK_DURATION_SECONDS: int = 300
    
    VERIFICATION_CODE_LENGTH: int = 6
    VERIFICATION_CODE_EXPIRES_SECONDS: int = 300
    VERIFICATION_CODE_MAX_ATTEMPTS: int = 5
    
    SESSION_MAX_AGE_SECONDS: int = 86400
    SESSION_COOKIE_SECURE: bool = field(init=False)
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    
    CSRF_ENABLED: bool = field(init=False)
    CSRF_TOKEN_LENGTH: int = 32
    
    RATE_LIMIT_ENABLED: bool = field(init=False)
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 60
    RATE_LIMIT_LOGIN_REQUESTS_PER_MINUTE: int = 5
    
    ENCRYPTION_KEY: str = field(init=False)
    HASH_ALGORITHM: str = "SHA256"
    PBKDF2_ITERATIONS: int = 100000
    
    DATABASE_ENCRYPTION_ENABLED: bool = field(init=False)
    DATABASE_ENCRYPTION_KEY: str = field(init=False)
    
    PAYMENT_GATEWAY_ENCRYPTION_KEY: str = field(init=False)
    
    def __post_init__(self):
        self.SECRET_KEY = self._get_env_or_generate(
            'SECRET_KEY',
            'FOOD_DELIVERY_SECRET_KEY',
            required=self.security_level == SecurityLevel.PRODUCTION
        )
        
        self.JWT_SECRET_KEY = self._get_env_or_generate(
            'JWT_SECRET_KEY',
            'FOOD_DELIVERY_JWT_SECRET',
            required=self.security_level == SecurityLevel.PRODUCTION
        )
        
        if self.security_level == SecurityLevel.PRODUCTION:
            self.JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=30)
            self.JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)
        else:
            self.JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=2)
            self.JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=14)
        
        self.SESSION_COOKIE_SECURE = self.security_level == SecurityLevel.PRODUCTION
        
        self.CSRF_ENABLED = self.security_level == SecurityLevel.PRODUCTION
        
        self.RATE_LIMIT_ENABLED = self.security_level == SecurityLevel.PRODUCTION
        
        self.ENCRYPTION_KEY = self._get_env_or_generate(
            'ENCRYPTION_KEY',
            'FOOD_DELIVERY_ENCRYPTION',
            required=self.security_level == SecurityLevel.PRODUCTION
        )
        
        self.DATABASE_ENCRYPTION_ENABLED = self.security_level == SecurityLevel.PRODUCTION
        
        self.DATABASE_ENCRYPTION_KEY = self._get_env_or_generate(
            'DATABASE_ENCRYPTION_KEY',
            'FOOD_DELIVERY_DB_ENCRYPTION',
            required=self.security_level == SecurityLevel.PRODUCTION
        )
        
        self.PAYMENT_GATEWAY_ENCRYPTION_KEY = self._get_env_or_generate(
            'PAYMENT_ENCRYPTION_KEY',
            'FOOD_DELIVERY_PAYMENT_ENCRYPTION',
            required=self.security_level == SecurityLevel.PRODUCTION
        )
    
    def _get_env_or_generate(
        self,
        env_var: str,
        fallback_prefix: str,
        required: bool = False
    ) -> str:
        value = os.environ.get(env_var)
        
        if value:
            return value
        
        if required:
            raise ValueError(
                f"Environment variable {env_var} is required in {self.security_level.value} environment"
            )
        
        generated = f"{fallback_prefix}_{secrets.token_hex(32)}"
        print(f"[Security Warning] Generated temporary {env_var} for {self.security_level.value} environment")
        print(f"[Security Warning] This should NOT be used in production!")
        
        return generated
    
    def get_password_policy(self) -> Dict[str, Any]:
        return {
            'min_length': self.PASSWORD_MIN_LENGTH,
            'require_uppercase': self.PASSWORD_REQUIRE_UPPERCASE,
            'require_lowercase': self.PASSWORD_REQUIRE_LOWERCASE,
            'require_digit': self.PASSWORD_REQUIRE_DIGIT,
            'require_special': self.PASSWORD_REQUIRE_SPECIAL,
            'max_attempts': self.PASSWORD_MAX_ATTEMPTS,
            'lock_duration_seconds': self.PASSWORD_LOCK_DURATION_SECONDS
        }
    
    def get_verification_policy(self) -> Dict[str, Any]:
        return {
            'code_length': self.VERIFICATION_CODE_LENGTH,
            'expires_seconds': self.VERIFICATION_CODE_EXPIRES_SECONDS,
            'max_attempts': self.VERIFICATION_CODE_MAX_ATTEMPTS
        }
    
    def get_session_config(self) -> Dict[str, Any]:
        return {
            'max_age_seconds': self.SESSION_MAX_AGE_SECONDS,
            'cookie_secure': self.SESSION_COOKIE_SECURE,
            'cookie_httponly': self.SESSION_COOKIE_HTTPONLY,
            'cookie_samesite': self.SESSION_COOKIE_SAMESITE,
            'csrf_enabled': self.CSRF_ENABLED
        }
    
    def get_rate_limit_config(self) -> Dict[str, Any]:
        return {
            'enabled': self.RATE_LIMIT_ENABLED,
            'requests_per_minute': self.RATE_LIMIT_REQUESTS_PER_MINUTE,
            'login_requests_per_minute': self.RATE_LIMIT_LOGIN_REQUESTS_PER_MINUTE
        }
    
    def validate_production_security(self) -> Tuple[bool, List[str]]:
        if self.security_level != SecurityLevel.PRODUCTION:
            return True, []
        
        issues = []
        
        env_vars_to_check = [
            ('SECRET_KEY', 'FOOD_DELIVERY_SECRET_KEY'),
            ('JWT_SECRET_KEY', 'FOOD_DELIVERY_JWT_SECRET'),
            ('ENCRYPTION_KEY', 'FOOD_DELIVERY_ENCRYPTION'),
            ('DATABASE_ENCRYPTION_KEY', 'FOOD_DELIVERY_DB_ENCRYPTION'),
            ('PAYMENT_ENCRYPTION_KEY', 'FOOD_DELIVERY_PAYMENT_ENCRYPTION'),
        ]
        
        for env_var, fallback_prefix in env_vars_to_check:
            value = os.environ.get(env_var)
            if not value or value.startswith(fallback_prefix):
                issues.append(f"{env_var} is using default/insecure value")
        
        return len(issues) == 0, issues

_current_security_level: Optional[SecurityLevel] = None
_security_config: Optional[SecurityConfig] = None
_config_lock: threading.Lock = threading.Lock()

import threading

def get_security_level() -> SecurityLevel:
    global _current_security_level
    
    if _current_security_level is None:
        env_level = os.environ.get('SECURITY_LEVEL', 'development').lower()
        
        if env_level == 'production':
            _current_security_level = SecurityLevel.PRODUCTION
        elif env_level == 'staging':
            _current_security_level = SecurityLevel.STAGING
        else:
            _current_security_level = SecurityLevel.DEVELOPMENT
    
    return _current_security_level

def get_security_config() -> SecurityConfig:
    global _security_config
    
    if _security_config is None:
        with _config_lock:
            if _security_config is None:
                _security_config = SecurityConfig(security_level=get_security_level())
    
    return _security_config

def set_security_level(level: SecurityLevel):
    global _current_security_level, _security_config
    
    with _config_lock:
        _current_security_level = level
        _security_config = SecurityConfig(security_level=level)

def get_encryption_key() -> str:
    return get_security_config().ENCRYPTION_KEY

def get_jwt_secret() -> str:
    return get_security_config().JWT_SECRET_KEY

def is_production() -> bool:
    return get_security_level() == SecurityLevel.PRODUCTION

def is_development() -> bool:
    return get_security_level() == SecurityLevel.DEVELOPMENT

def validate_password(password: str) -> Tuple[bool, Optional[str]]:
    config = get_security_config()
    
    if len(password) < config.PASSWORD_MIN_LENGTH:
        return False, f"密码长度至少需要{config.PASSWORD_MIN_LENGTH}个字符"
    
    if config.PASSWORD_REQUIRE_UPPERCASE and not any(c.isupper() for c in password):
        return False, "密码需要包含至少一个大写字母"
    
    if config.PASSWORD_REQUIRE_LOWERCASE and not any(c.islower() for c in password):
        return False, "密码需要包含至少一个小写字母"
    
    if config.PASSWORD_REQUIRE_DIGIT and not any(c.isdigit() for c in password):
        return False, "密码需要包含至少一个数字"
    
    if config.PASSWORD_REQUIRE_SPECIAL:
        special_chars = "!@#$%^&*(),.?\":{}|<>"
        if not any(c in special_chars for c in password):
            return False, "密码需要包含至少一个特殊字符"
    
    common_passwords = {
        'password', 'password123', '12345678', 'qwertyui',
        'asdfghjk', 'admin123', 'root123', 'test123',
        'welcome', 'monkey', 'dragon', 'master',
        'letmein', 'login', 'princess', 'sunshine',
        'qwerty123', 'password1', 'iloveyou', '123456789'
    }
    
    if password.lower() in common_passwords:
        return False, "请使用更强的密码，避免使用常见密码"
    
    return True, None

def sanitize_input(input_str: str, max_length: int = 255) -> str:
    if not input_str:
        return ""
    
    sanitized = str(input_str).strip()
    sanitized = sanitized[:max_length]
    
    dangerous_chars = ['<', '>', '"', "'", ';', '--', '/*', '*/']
    for char in dangerous_chars:
        sanitized = sanitized.replace(char, '')
    
    return sanitized

def mask_sensitive_data(data: str, show_start: int = 3, show_end: int = 4) -> str:
    if not data or len(data) <= show_start + show_end:
        return '*' * len(data) if data else ''
    
    return data[:show_start] + '*' * (len(data) - show_start - show_end) + data[-show_end:]

def mask_phone(phone: str) -> str:
    if not phone or len(phone) != 11:
        return mask_sensitive_data(phone, 0, 0)
    
    return phone[:3] + '****' + phone[7:]

def mask_email(email: str) -> str:
    if not email or '@' not in email:
        return mask_sensitive_data(email, 0, 0)
    
    parts = email.split('@')
    username = parts[0]
    domain = parts[1]
    
    if len(username) <= 2:
        masked_username = '*' * len(username)
    else:
        masked_username = username[0] + '*' * (len(username) - 2) + username[-1]
    
    return f"{masked_username}@{domain}"
