"""
用户端 - 认证服务模块
实现注册、登录、登出、密码管理等功能
"""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import jwt

from models import User, UserRole, generate_id
from config.settings import config

current_config = config['default']

class AuthService:
    def __init__(self):
        self._users: Dict[str, User] = {}
        self._tokens: Dict[str, str] = {}
        self._phone_to_user: Dict[str, str] = {}
        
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
    
    def _generate_token(self, user: User) -> str:
        payload = {
            'user_id': user.id,
            'username': user.username,
            'role': user.role.value,
            'exp': datetime.utcnow() + current_config.JWT_ACCESS_TOKEN_EXPIRES,
            'iat': datetime.utcnow()
        }
        token = jwt.encode(payload, current_config.SECRET_KEY, algorithm='HS256')
        self._tokens[token] = user.id
        return token
    
    def register(
        self,
        username: str,
        password: str,
        phone: str,
        email: Optional[str] = None,
        role: UserRole = UserRole.CUSTOMER
    ) -> Dict[str, Any]:
        if phone in self._phone_to_user:
            return {
                'success': False,
                'message': '该手机号已被注册',
                'code': 'PHONE_EXISTS'
            }
        
        for user in self._users.values():
            if user.username == username:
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
        
        token = self._generate_token(user)
        
        return {
            'success': True,
            'message': '注册成功',
            'data': {
                'user': user.to_dict(),
                'token': token
            }
        }
    
    def login(self, phone: str, password: str) -> Dict[str, Any]:
        user_id = self._phone_to_user.get(phone)
        if not user_id:
            return {
                'success': False,
                'message': '手机号或密码错误',
                'code': 'INVALID_CREDENTIALS'
            }
        
        user = self._users.get(user_id)
        if not user or not self._verify_password(password, user.password_hash):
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
            
            if token not in self._tokens or self._tokens[token] != user_id:
                return None
            
            return self._users.get(user_id)
        except jwt.ExpiredSignatureError:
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
        
        user.password_hash = self._hash_password(new_password)
        user.updated_at = datetime.now()
        
        return {
            'success': True,
            'message': '密码修改成功'
        }
    
    def reset_password(self, phone: str, new_password: str) -> Dict[str, Any]:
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
        
        return {
            'success': True,
            'message': '密码重置成功'
        }
    
    def get_user_info(self, user_id: str) -> Dict[str, Any]:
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
        user = self._users.get(user_id)
        if not user:
            return {
                'success': False,
                'message': '用户不存在',
                'code': 'USER_NOT_FOUND'
            }
        
        if username and username != user.username:
            for u in self._users.values():
                if u.username == username and u.id != user_id:
                    return {
                        'success': False,
                        'message': '该用户名已被使用',
                        'code': 'USERNAME_EXISTS'
                    }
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
