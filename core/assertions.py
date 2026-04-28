"""
防御性断言服务
提供防御性编程断言、参数验证、状态检查等功能
"""

from datetime import datetime, timedelta
from typing import (
    Dict, Any, Optional, List, Callable, TypeVar, Generic,
    Union, Type, get_args, get_origin
)
from dataclasses import dataclass, field
from enum import Enum
import threading
import uuid
from decimal import Decimal
from collections.abc import Iterable, Mapping, Sequence
from abc import ABC, abstractmethod

T = TypeVar('T')
K = TypeVar('K')
V = TypeVar('V')

class AssertionError(Exception):
    """断言错误基础类"""
    def __init__(self, message: str, code: str = "ASSERTION_ERROR", context: Optional[Dict[str, Any]] = None):
        self.message = message
        self.code = code
        self.context = context or {}
        super().__init__(self.message)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'code': self.code,
            'message': self.message,
            'context': self.context
        }

class NotNullError(AssertionError):
    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(message, "NOT_NULL_ERROR", context)

class InvalidArgumentError(AssertionError):
    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(message, "INVALID_ARGUMENT", context)

class OutOfRangeError(AssertionError):
    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(message, "OUT_OF_RANGE", context)

class InvalidStateError(AssertionError):
    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(message, "INVALID_STATE", context)

class TypeMismatchError(AssertionError):
    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(message, "TYPE_MISMATCH", context)

class CollectionNotEmptyError(AssertionError):
    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(message, "COLLECTION_NOT_EMPTY", context)

class CollectionEmptyError(AssertionError):
    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(message, "COLLECTION_EMPTY", context)

class Assert:
    """防御性断言工具类"""
    
    @staticmethod
    def not_null(
        value: Optional[T],
        param_name: str = "value",
        message: Optional[str] = None
    ) -> T:
        if value is None:
            msg = message or f"{param_name} cannot be null"
            raise NotNullError(msg, {'param_name': param_name})
        return value
    
    @staticmethod
    def not_empty(
        value: Optional[Union[str, Sequence, Mapping, set]],
        param_name: str = "value",
        message: Optional[str] = None
    ) -> Union[str, Sequence, Mapping, set]:
        Assert.not_null(value, param_name, message)
        
        if isinstance(value, str):
            if not value.strip():
                msg = message or f"{param_name} cannot be empty or whitespace"
                raise CollectionEmptyError(msg, {'param_name': param_name})
        elif isinstance(value, (Sequence, Mapping, set)):
            if len(value) == 0:
                msg = message or f"{param_name} cannot be empty"
                raise CollectionEmptyError(msg, {'param_name': param_name})
        
        return value
    
    @staticmethod
    def is_true(
        condition: bool,
        message: str = "Condition is false",
        context: Optional[Dict[str, Any]] = None
    ):
        if not condition:
            raise InvalidArgumentError(message, context)
    
    @staticmethod
    def is_false(
        condition: bool,
        message: str = "Condition is true",
        context: Optional[Dict[str, Any]] = None
    ):
        if condition:
            raise InvalidArgumentError(message, context)
    
    @staticmethod
    def is_type(
        value: Any,
        expected_type: Type[T],
        param_name: str = "value",
        message: Optional[str] = None
    ) -> T:
        Assert.not_null(value, param_name)
        
        if not isinstance(value, expected_type):
            msg = message or f"{param_name} must be of type {expected_type.__name__}, got {type(value).__name__}"
            raise TypeMismatchError(msg, {
                'param_name': param_name,
                'expected_type': expected_type.__name__,
                'actual_type': type(value).__name__
            })
        
        return value
    
    @staticmethod
    def is_instance(
        value: Any,
        expected_type: Type[T],
        param_name: str = "value",
        message: Optional[str] = None
    ) -> T:
        return Assert.is_type(value, expected_type, param_name, message)
    
    @staticmethod
    def in_range(
        value: Union[int, float, Decimal],
        min_value: Optional[Union[int, float, Decimal]] = None,
        max_value: Optional[Union[int, float, Decimal]] = None,
        param_name: str = "value",
        message: Optional[str] = None
    ) -> Union[int, float, Decimal]:
        Assert.not_null(value, param_name)
        
        if min_value is not None and value < min_value:
            msg = message or f"{param_name} ({value}) is less than minimum ({min_value})"
            raise OutOfRangeError(msg, {
                'param_name': param_name,
                'value': value,
                'min_value': min_value,
                'max_value': max_value
            })
        
        if max_value is not None and value > max_value:
            msg = message or f"{param_name} ({value}) is greater than maximum ({max_value})"
            raise OutOfRangeError(msg, {
                'param_name': param_name,
                'value': value,
                'min_value': min_value,
                'max_value': max_value
            })
        
        return value
    
    @staticmethod
    def positive(
        value: Union[int, float, Decimal],
        param_name: str = "value",
        message: Optional[str] = None
    ) -> Union[int, float, Decimal]:
        return Assert.in_range(value, min_value=0, param_name=param_name, message=message)
    
    @staticmethod
    def strictly_positive(
        value: Union[int, float, Decimal],
        param_name: str = "value",
        message: Optional[str] = None
    ) -> Union[int, float, Decimal]:
        Assert.not_null(value, param_name)
        
        if value <= 0:
            msg = message or f"{param_name} must be strictly positive, got {value}"
            raise OutOfRangeError(msg, {
                'param_name': param_name,
                'value': value
            })
        
        return value
    
    @staticmethod
    def in_enum(
        value: Any,
        enum_type: Type[Enum],
        param_name: str = "value",
        message: Optional[str] = None
    ) -> Enum:
        Assert.not_null(value, param_name)
        
        try:
            if isinstance(value, enum_type):
                return value
            return enum_type(value)
        except (ValueError, TypeError):
            valid_values = [e.value for e in enum_type]
            msg = message or f"{param_name} ({value}) is not a valid {enum_type.__name__}. Valid values: {valid_values}"
            raise InvalidArgumentError(msg, {
                'param_name': param_name,
                'value': value,
                'enum_type': enum_type.__name__,
                'valid_values': valid_values
            })
    
    @staticmethod
    def has_length(
        value: Union[str, Sequence],
        min_length: Optional[int] = None,
        max_length: Optional[int] = None,
        param_name: str = "value",
        message: Optional[str] = None
    ) -> Union[str, Sequence]:
        Assert.not_null(value, param_name)
        
        length = len(value)
        
        if min_length is not None and length < min_length:
            msg = message or f"{param_name} length ({length}) is less than minimum ({min_length})"
            raise OutOfRangeError(msg, {
                'param_name': param_name,
                'length': length,
                'min_length': min_length,
                'max_length': max_length
            })
        
        if max_length is not None and length > max_length:
            msg = message or f"{param_name} length ({length}) is greater than maximum ({max_length})"
            raise OutOfRangeError(msg, {
                'param_name': param_name,
                'length': length,
                'min_length': min_length,
                'max_length': max_length
            })
        
        return value
    
    @staticmethod
    def contains(
        collection: Union[Sequence, Mapping, set],
        item: Any,
        message: str = "Item not found in collection",
        context: Optional[Dict[str, Any]] = None
    ):
        Assert.not_null(collection)
        
        if isinstance(collection, Mapping):
            if item not in collection:
                raise InvalidArgumentError(message, context or {'item': item})
        else:
            if item not in collection:
                raise InvalidArgumentError(message, context or {'item': item})
    
    @staticmethod
    def not_contains(
        collection: Union[Sequence, Mapping, set],
        item: Any,
        message: str = "Item already exists in collection",
        context: Optional[Dict[str, Any]] = None
    ):
        Assert.not_null(collection)
        
        if isinstance(collection, Mapping):
            if item in collection:
                raise InvalidArgumentError(message, context or {'item': item})
        else:
            if item in collection:
                raise InvalidArgumentError(message, context or {'item': item})
    
    @staticmethod
    def state(
        condition: bool,
        message: str = "Invalid state",
        context: Optional[Dict[str, Any]] = None
    ):
        if not condition:
            raise InvalidStateError(message, context)
    
    @staticmethod
    def not_null_state(
        value: Optional[T],
        message: str = "Value is null in invalid state"
    ) -> T:
        if value is None:
            raise InvalidStateError(message)
        return value
    
    @staticmethod
    def valid_email(
        email: str,
        param_name: str = "email",
        message: Optional[str] = None
    ) -> str:
        Assert.not_empty(email, param_name)
        
        import re
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        
        if not re.match(email_pattern, email):
            msg = message or f"{param_name} is not a valid email address"
            raise InvalidArgumentError(msg, {'email': email, 'param_name': param_name})
        
        return email
    
    @staticmethod
    def valid_phone(
        phone: str,
        param_name: str = "phone",
        message: Optional[str] = None,
        country_code: str = "CN"
    ) -> str:
        Assert.not_empty(phone, param_name)
        
        phone = phone.strip().replace('-', '').replace(' ', '')
        
        if country_code == "CN":
            import re
            if not re.match(r'^1[3-9]\d{9}$', phone):
                msg = message or f"{param_name} is not a valid Chinese phone number"
                raise InvalidArgumentError(msg, {'phone': phone, 'param_name': param_name})
        
        return phone
    
    @staticmethod
    def valid_uuid(
        uuid_str: str,
        param_name: str = "uuid",
        message: Optional[str] = None
    ) -> str:
        Assert.not_empty(uuid_str, param_name)
        
        try:
            uuid.UUID(uuid_str)
            return uuid_str
        except ValueError:
            msg = message or f"{param_name} is not a valid UUID"
            raise InvalidArgumentError(msg, {'uuid': uuid_str, 'param_name': param_name})
    
    @staticmethod
    def valid_url(
        url: str,
        param_name: str = "url",
        message: Optional[str] = None
    ) -> str:
        Assert.not_empty(url, param_name)
        
        import re
        url_pattern = r'^https?://[^\s/$.?#].[^\s]*$'
        
        if not re.match(url_pattern, url):
            msg = message or f"{param_name} is not a valid URL"
            raise InvalidArgumentError(msg, {'url': url, 'param_name': param_name})
        
        return url
    
    @staticmethod
    def valid_decimal(
        value: Any,
        param_name: str = "value",
        message: Optional[str] = None
    ) -> Decimal:
        Assert.not_null(value, param_name)
        
        if isinstance(value, Decimal):
            return value
        
        try:
            return Decimal(str(value))
        except (ValueError, TypeError):
            msg = message or f"{param_name} cannot be converted to decimal"
            raise TypeMismatchError(msg, {
                'param_name': param_name,
                'value': str(value),
                'actual_type': type(value).__name__
            })
    
    @staticmethod
    def valid_datetime(
        value: Any,
        param_name: str = "value",
        message: Optional[str] = None
    ) -> datetime:
        Assert.not_null(value, param_name)
        
        if isinstance(value, datetime):
            return value
        
        try:
            if isinstance(value, str):
                import dateutil.parser
                return dateutil.parser.parse(value)
        except (ValueError, ImportError):
            pass
        
        msg = message or f"{param_name} cannot be converted to datetime"
        raise TypeMismatchError(msg, {
            'param_name': param_name,
            'value': str(value),
            'actual_type': type(value).__name__
        })

class Guard:
    """守卫函数工具类 - 返回布尔值而不是抛出异常"""
    
    @staticmethod
    def not_null(value: Any) -> bool:
        return value is not None
    
    @staticmethod
    def not_empty(value: Optional[Union[str, Sequence, Mapping, set]]) -> bool:
        if value is None:
            return False
        if isinstance(value, str):
            return len(value.strip()) > 0
        return len(value) > 0
    
    @staticmethod
    def is_type(value: Any, expected_type: Type) -> bool:
        if value is None:
            return False
        return isinstance(value, expected_type)
    
    @staticmethod
    def in_range(
        value: Union[int, float, Decimal],
        min_value: Optional[Union[int, float, Decimal]] = None,
        max_value: Optional[Union[int, float, Decimal]] = None
    ) -> bool:
        if value is None:
            return False
        if min_value is not None and value < min_value:
            return False
        if max_value is not None and value > max_value:
            return False
        return True
    
    @staticmethod
    def positive(value: Union[int, float, Decimal]) -> bool:
        return Guard.in_range(value, min_value=0)
    
    @staticmethod
    def strictly_positive(value: Union[int, float, Decimal]) -> bool:
        return value is not None and value > 0
    
    @staticmethod
    def in_enum(value: Any, enum_type: Type[Enum]) -> bool:
        if value is None:
            return False
        try:
            if isinstance(value, enum_type):
                return True
            enum_type(value)
            return True
        except (ValueError, TypeError):
            return False
    
    @staticmethod
    def has_length(
        value: Union[str, Sequence],
        min_length: Optional[int] = None,
        max_length: Optional[int] = None
    ) -> bool:
        if value is None:
            return False
        length = len(value)
        if min_length is not None and length < min_length:
            return False
        if max_length is not None and length > max_length:
            return False
        return True
    
    @staticmethod
    def valid_email(email: str) -> bool:
        if not Guard.not_empty(email):
            return False
        import re
        return bool(re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email))
    
    @staticmethod
    def valid_phone(phone: str, country_code: str = "CN") -> bool:
        if not Guard.not_empty(phone):
            return False
        
        phone = phone.strip().replace('-', '').replace(' ', '')
        
        if country_code == "CN":
            import re
            return bool(re.match(r'^1[3-9]\d{9}$', phone))
        
        return True
    
    @staticmethod
    def valid_uuid(uuid_str: str) -> bool:
        if not Guard.not_empty(uuid_str):
            return False
        try:
            uuid.UUID(uuid_str)
            return True
        except ValueError:
            return False

class Validator:
    """验证器 - 支持链式验证和批量验证"""
    
    def __init__(self):
        self._errors: List[AssertionError] = []
    
    def not_null(
        self,
        value: Any,
        param_name: str,
        message: Optional[str] = None
    ) -> 'Validator':
        try:
            Assert.not_null(value, param_name, message)
        except AssertionError as e:
            self._errors.append(e)
        return self
    
    def not_empty(
        self,
        value: Any,
        param_name: str,
        message: Optional[str] = None
    ) -> 'Validator':
        try:
            Assert.not_empty(value, param_name, message)
        except AssertionError as e:
            self._errors.append(e)
        return self
    
    def in_range(
        self,
        value: Any,
        min_value: Optional[Any] = None,
        max_value: Optional[Any] = None,
        param_name: str = "value",
        message: Optional[str] = None
    ) -> 'Validator':
        try:
            Assert.in_range(value, min_value, max_value, param_name, message)
        except AssertionError as e:
            self._errors.append(e)
        return self
    
    def is_type(
        self,
        value: Any,
        expected_type: Type,
        param_name: str = "value",
        message: Optional[str] = None
    ) -> 'Validator':
        try:
            Assert.is_type(value, expected_type, param_name, message)
        except AssertionError as e:
            self._errors.append(e)
        return self
    
    def custom(
        self,
        condition: bool,
        message: str,
        code: str = "CUSTOM_VALIDATION"
    ) -> 'Validator':
        if not condition:
            self._errors.append(AssertionError(message, code))
        return self
    
    def validate(self) -> bool:
        return len(self._errors) == 0
    
    def get_errors(self) -> List[AssertionError]:
        return list(self._errors)
    
    def get_error_messages(self) -> List[str]:
        return [str(e) for e in self._errors]
    
    def get_error_dict(self) -> Dict[str, Any]:
        return {
            'valid': len(self._errors) == 0,
            'errors': [e.to_dict() for e in self._errors]
        }
    
    def raise_if_invalid(self):
        if self._errors:
            if len(self._errors) == 1:
                raise self._errors[0]
            else:
                raise InvalidArgumentError(
                    f"Multiple validation errors: {', '.join(str(e) for e in self._errors)}",
                    {'errors': [e.to_dict() for e in self._errors]}
                )

def validate_params(**kwargs) -> Validator:
    """创建一个验证器并支持链式调用"""
    return Validator()
