"""
安全渗透测试
测试认证、授权、数据保护等安全功能
"""

import pytest
import threading
import time
from datetime import datetime, timedelta
from typing import List, Dict
import secrets
import string

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestAuthenticationSecurity:
    """认证安全测试"""
    
    def test_password_reset_requires_verification(self, auth_service):
        """测试密码重置需要验证码"""
        result = auth_service.register(
            username="testuser_security",
            password="Test@12345",
            phone="13800138000",
            role="USER"
        )
        
        assert result['success']
        
        result_without_code = auth_service.reset_password(
            phone="13800138000",
            verification_code="",
            new_password="NewPassword@123"
        )
        
        assert not result_without_code['success']
        assert 'VERIFICATION_CODE' in result_without_code.get('code', '')
    
    def test_login_brute_force_protection(self, auth_service):
        """测试登录暴力破解防护"""
        result = auth_service.register(
            username="brute_test_user",
            password="Test@12345",
            phone="13800138001",
            role="USER"
        )
        assert result['success']
        
        for i in range(5):
            result = auth_service.login(
                username="brute_test_user",
                password=f"wrong_password_{i}"
            )
        
        locked_result = auth_service.login(
            username="brute_test_user",
            password="Test@12345"
        )
        
        assert locked_result.get('code') == 'ACCOUNT_LOCKED' or not locked_result.get('success')
    
    def test_password_policy_enforcement(self, auth_service):
        """测试密码策略强制执行"""
        weak_passwords = [
            ("12345678", "纯数字"),
            ("abcdefgh", "纯小写字母"),
            ("ABCDEFGH", "纯大写字母"),
            ("short", "太短"),
            ("aaaaa123", "重复字符过多"),
            ("password123", "常见密码"),
        ]
        
        for password, reason in weak_passwords:
            result = auth_service.register(
                username=f"test_{secrets.token_hex(4)}",
                password=password,
                phone=f"138{secrets.token_hex(4)[:8]}",
                role="USER"
            )
            
            assert not result.get('success'), f"密码'{password}' ({reason})应该被拒绝"
    
    def test_strong_password_accepted(self, auth_service):
        """测试强密码被接受"""
        strong_passwords = [
            "MySecurePass123!",
            "Another$tr0ngPass",
            "C0mpl3x_P@ssw0rd",
        ]
        
        for password in strong_passwords:
            result = auth_service.register(
                username=f"strong_{secrets.token_hex(4)}",
                password=password,
                phone=f"139{secrets.token_hex(4)[:8]}",
                role="USER"
            )
            
            assert result.get('success'), f"强密码'{password}'应该被接受"
    
    def test_session_token_security(self, auth_service):
        """测试会话令牌安全性"""
        result = auth_service.register(
            username="session_test",
            password="Test@12345",
            phone="13800138002",
            role="USER"
        )
        assert result['success']
        
        login_result = auth_service.login(
            username="session_test",
            password="Test@12345"
        )
        
        assert login_result['success']
        
        token = login_result['data'].get('token')
        assert token is not None
        assert len(token) > 20
    
    def test_verification_code_generation(self, auth_service):
        """测试验证码生成"""
        result = auth_service.send_verification_code(
            phone="13800138003",
            purpose="REGISTER"
        )
        
        assert result['success']
        assert 'verification_code' in result['data']
        
        code = result['data']['verification_code']
        assert len(code) == 6
        assert code.isdigit()


class TestDataProtection:
    """数据保护测试"""
    
    def test_password_hashing(self, auth_service):
        """测试密码哈希"""
        password = "MySecurePassword123!"
        
        result = auth_service.register(
            username="hash_test",
            password=password,
            phone="13800138004",
            role="USER"
        )
        assert result['success']
        
        with auth_service._lock:
            user = auth_service._users.get(result['data']['user_id'])
        
        assert user is not None
        assert user.password_hash != password
        assert user.salt is not None
    
    def test_sensitive_data_masking(self):
        """测试敏感数据掩码"""
        from config.security import mask_phone, mask_email, mask_sensitive_data
        
        phone = "13812345678"
        masked_phone = mask_phone(phone)
        assert masked_phone == "138****5678"
        assert '5678' not in masked_phone[:-4]
        assert '138' in masked_phone
        
        email = "testuser@example.com"
        masked_email = mask_email(email)
        assert '@example.com' in masked_email
        assert 'testuser' not in masked_email
        
        credit_card = "4111111111111111"
        masked_card = mask_sensitive_data(credit_card)
        assert masked_card.count('*') == len(credit_card) - 7


class TestInputValidation:
    """输入验证测试"""
    
    def test_input_sanitization(self):
        """测试输入清理"""
        from config.security import sanitize_input
        
        malicious_inputs = [
            ("<script>alert('xss')</script>", "XSS注入"),
            ("'; DROP TABLE users;--", "SQL注入"),
            ("\" OR \"1\"=\"1", "SQL注入"),
            ("<img src=x onerror=alert(1)>", "XSS注入"),
        ]
        
        for input_str, attack_type in malicious_inputs:
            sanitized = sanitize_input(input_str)
            
            assert '<script>' not in sanitized
            assert 'DROP TABLE' not in sanitized.upper()
            assert '<img' not in sanitized
    
    def test_email_validation(self):
        """测试邮箱验证"""
        from core.assertions import Assert, Guard
        
        valid_emails = [
            "test@example.com",
            "user.name+tag@domain.co.uk",
            "user123@sub.domain.org",
        ]
        
        for email in valid_emails:
            assert Guard.valid_email(email), f"{email}应该是有效的"
            try:
                Assert.valid_email(email)
            except Exception as e:
                pytest.fail(f"{email}验证失败: {e}")
        
        invalid_emails = [
            "not_an_email",
            "missing@domain",
            "@no_user.com",
            "user@.com",
            "user@domain.",
        ]
        
        for email in invalid_emails:
            assert not Guard.valid_email(email), f"{email}应该是无效的"
    
    def test_phone_validation(self):
        """测试手机号验证"""
        from core.assertions import Guard
        
        valid_phones = [
            "13812345678",
            "13987654321",
            "15011112222",
        ]
        
        for phone in valid_phones:
            assert Guard.valid_phone(phone), f"{phone}应该是有效的"
        
        invalid_phones = [
            "12345678901",
            "1381234567",
            "138123456789",
            "abcdefghijk",
            "",
        ]
        
        for phone in invalid_phones:
            assert not Guard.valid_phone(phone), f"{phone}应该是无效的"


class TestAuthorization:
    """授权测试"""
    
    def test_order_status_transition_permissions(self, order_state_machine):
        """测试订单状态转换权限"""
        from models import OrderStatus
        
        transitions = [
            (OrderStatus.PENDING_PAYMENT, OrderStatus.PAID, 'user', True),
            (OrderStatus.PENDING_PAYMENT, OrderStatus.PAID, 'merchant', False),
            (OrderStatus.PAID, OrderStatus.MERCHANT_CONFIRMED, 'merchant', True),
            (OrderStatus.PAID, OrderStatus.MERCHANT_CONFIRMED, 'user', False),
            (OrderStatus.READY_FOR_PICKUP, OrderStatus.PICKED_UP, 'delivery', True),
            (OrderStatus.READY_FOR_PICKUP, OrderStatus.PICKED_UP, 'user', False),
        ]
        
        for from_status, to_status, actor, should_allow in transitions:
            can_do, _ = order_state_machine.can_transition(
                from_status, to_status, actor
            )
            
            if should_allow:
                assert can_do, f"角色{actor}应该可以从{from_status}转换到{to_status}"
            else:
                assert not can_do, f"角色{actor}不应该可以从{from_status}转换到{to_status}"


class TestRateLimiting:
    """速率限制测试"""
    
    def test_login_rate_limit(self, auth_service):
        """测试登录速率限制"""
        from config.security import SecurityConstants
        
        result = auth_service.register(
            username="rate_test",
            password="Test@12345",
            phone="13800138005",
            role="USER"
        )
        assert result['success']
        
        max_attempts = 5
        for i in range(max_attempts):
            auth_service.login(username="rate_test", password="wrong")
        
        result = auth_service.login(username="rate_test", password="Test@12345")
        
        assert not result.get('success')
        assert result.get('code') in ['ACCOUNT_LOCKED', 'TOO_MANY_ATTEMPTS'] or not result.get('success')
