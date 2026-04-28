"""
配置模块
"""

from .settings import config, Config, DevelopmentConfig, TestingConfig, ProductionConfig
from .security import (
    SecurityConfig,
    SecurityLevel,
    get_security_config,
    get_security_level,
    set_security_level,
    is_production,
    is_development,
    validate_password,
    sanitize_input,
    mask_sensitive_data,
    mask_phone,
    mask_email
)

__all__ = [
    'config',
    'Config',
    'DevelopmentConfig',
    'TestingConfig',
    'ProductionConfig',
    'SecurityConfig',
    'SecurityLevel',
    'get_security_config',
    'get_security_level',
    'set_security_level',
    'is_production',
    'is_development',
    'validate_password',
    'sanitize_input',
    'mask_sensitive_data',
    'mask_phone',
    'mask_email'
]
