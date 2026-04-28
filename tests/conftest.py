"""
pytest fixtures和配置
"""

import pytest
import threading
from typing import Generator
from datetime import datetime, timedelta

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(scope="session")
def test_config():
    """测试配置fixture"""
    return {
        'test_timeout': 30,
        'max_concurrent_users': 100,
        'test_data_size': 1000
    }


@pytest.fixture(scope="function")
def auth_service():
    """认证服务fixture"""
    from modules.user.auth_service import AuthService
    
    service = AuthService()
    
    original_users = dict(service._users)
    original_username_map = dict(service._username_to_user)
    
    yield service
    
    service._users = original_users
    service._username_to_user = original_username_map


@pytest.fixture(scope="function")
def order_service():
    """订单服务fixture"""
    from modules.user.order_service import OrderService
    
    service = OrderService()
    
    original_orders = dict(service._orders)
    
    yield service
    
    service._orders = original_orders


@pytest.fixture(scope="function")
def payment_service():
    """支付服务fixture"""
    from modules.user.payment_service import PaymentService
    
    service = PaymentService()
    
    yield service


@pytest.fixture(scope="function")
def order_state_machine():
    """订单状态机fixture"""
    from modules.user.order_state_machine import OrderStateMachine
    
    machine = OrderStateMachine()
    
    yield machine


@pytest.fixture(scope="function")
def rw_lock():
    """读写锁fixture"""
    from core.concurrency_manager import RWLock
    
    return RWLock(timeout=5.0)


@pytest.fixture(scope="function")
def lru_cache():
    """LRU缓存fixture"""
    from core.concurrency_manager import LRUCache
    
    return LRUCache(max_size=100, ttl_seconds=60)


@pytest.fixture(scope="function")
def transaction_manager():
    """事务管理器fixture"""
    from core.concurrency_manager import TransactionManager
    
    manager = TransactionManager()
    
    yield manager


@pytest.fixture(scope="function")
def tracer():
    """追踪器fixture"""
    from core.tracing import Tracer
    
    tracer = Tracer()
    tracer.set_service_name("test_service")
    
    yield tracer


@pytest.fixture(scope="function")
def data_archiver():
    """数据归档器fixture"""
    from core.data_archiver import DataArchiver
    
    archiver = DataArchiver()
    
    yield archiver
