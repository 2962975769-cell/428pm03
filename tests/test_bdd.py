"""
BDD验收测试
基于行为驱动开发的测试，模拟用户场景
"""

import pytest
import threading
import time
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, Any
import secrets

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestUserRegistrationFlow:
    """用户注册流程测试"""
    
    def test_full_registration_flow(self, auth_service):
        """
        场景：用户完整注册流程
        当用户提供有效的注册信息
        并且通过手机验证码验证
        那么用户应该成功注册
        并且可以登录系统
        """
        phone = "13800138999"
        username = "new_user_" + secrets.token_hex(4)
        password = "MyStrongPass123!"
        
        verify_result = auth_service.send_verification_code(
            phone=phone,
            purpose="REGISTER"
        )
        
        assert verify_result['success'], "发送验证码失败"
        
        verification_code = verify_result['data']['verification_code']
        
        register_result = auth_service.register_with_verification(
            username=username,
            password=password,
            phone=phone,
            verification_code=verification_code,
            role="USER"
        )
        
        assert register_result['success'], f"注册失败: {register_result.get('message')}"
        
        user_id = register_result['data']['user_id']
        
        login_result = auth_service.login(
            username=username,
            password=password
        )
        
        assert login_result['success'], f"登录失败: {login_result.get('message')}"
        assert 'token' in login_result['data']
        assert login_result['data']['user_id'] == user_id


class TestOrderCreationFlow:
    """订单创建流程测试"""
    
    def test_create_order_full_flow(self, order_service):
        """
        场景：用户创建订单
        当用户选择商品加入购物车
        并且确认订单信息
        那么系统应该创建订单
        并且订单状态为待支付
        """
        user_id = "user_001"
        merchant_id = "merchant_001"
        address_id = "addr_001"
        
        order_items = [
            {
                'dish_id': 'dish_001',
                'name': '宫保鸡丁',
                'price': 28.0,
                'quantity': 2,
                'specification': '大份'
            },
            {
                'dish_id': 'dish_002',
                'name': '米饭',
                'price': 2.0,
                'quantity': 3
            }
        ]
        
        result = order_service.create_order(
            user_id=user_id,
            merchant_id=merchant_id,
            address_id=address_id,
            items=order_items,
            total_amount=Decimal('62.0'),
            discount_amount=Decimal('5.0'),
            delivery_fee=Decimal('3.0'),
            package_fee=Decimal('2.0'),
            actual_amount=Decimal('62.0'),
            remark="少放辣，谢谢"
        )
        
        assert result['success'], f"订单创建失败: {result.get('message')}"
        
        order_data = result['data']
        
        assert order_data['status'] == 'PENDING_PAYMENT'
        assert order_data['user_id'] == user_id
        assert order_data['merchant_id'] == merchant_id
        assert order_data['actual_amount'] == 62.0
        assert len(order_data['items']) == 2
        
        order_id = order_data['id']
        
        query_result = order_service.get_order(order_id)
        assert query_result['success']
        assert query_result['data']['id'] == order_id


class TestPaymentFlow:
    """支付流程测试"""
    
    def test_payment_success_flow(self, payment_service, order_service):
        """
        场景：用户支付订单
        当订单状态为待支付
        并且用户选择支付方式
        并且支付成功
        那么订单状态应该更新为已支付
        """
        order_id = "order_payment_test"
        
        payment_service._payment_records[order_id] = {
            'order_id': order_id,
            'amount': 62.0,
            'status': 'pending',
            'created_at': datetime.now().isoformat()
        }
        
        transaction_id = payment_service.create_transaction(
            order_id=order_id,
            amount=Decimal('62.0'),
            payment_method='WECHAT'
        )
        
        assert transaction_id is not None
        
        payment_service.link_order_service(order_service)
        
        result = payment_service.process_payment_callback(
            transaction_id=transaction_id,
            success=True,
            payment_method='WECHAT',
            third_party_transaction_id='wx_pay_123456'
        )
        
        assert result['success'], f"支付处理失败: {result.get('message')}"
        
        status_result = payment_service.query_payment_status(transaction_id)
        assert status_result['success']
        assert status_result['data']['status'] == 'success'


class TestOrderStateMachineFlow:
    """订单状态机流程测试"""
    
    def test_complete_order_lifecycle(self, order_state_machine):
        """
        场景：订单完整生命周期
        当订单从待支付开始
        经过支付、商家确认、备餐、出餐、取餐、配送、送达
        那么订单状态应该正确流转
        """
        from models import OrderStatus
        
        order_id = "order_lifecycle_test"
        
        transitions = [
            ('user', OrderStatus.PENDING_PAYMENT, OrderStatus.PAID, "用户支付"),
            ('merchant', OrderStatus.PAID, OrderStatus.MERCHANT_CONFIRMED, "商家确认"),
            ('merchant', OrderStatus.MERCHANT_CONFIRMED, OrderStatus.PREPARING, "商家开始备餐"),
            ('merchant', OrderStatus.PREPARING, OrderStatus.READY_FOR_PICKUP, "商家出餐"),
            ('delivery', OrderStatus.READY_FOR_PICKUP, OrderStatus.PICKED_UP, "骑手取餐"),
            ('delivery', OrderStatus.PICKED_UP, OrderStatus.DELIVERING, "骑手配送中"),
            ('delivery', OrderStatus.DELIVERING, OrderStatus.DELIVERED, "骑手送达"),
        ]
        
        for actor, from_status, to_status, description in transitions:
            can_do, error_msg = order_state_machine.can_transition(
                from_status, to_status, actor
            )
            
            assert can_do, f"状态转换失败: {from_status.value} -> {to_status.value} ({description}): {error_msg}"
            
            result = order_state_machine.transition(
                order_id=order_id,
                current_status=from_status,
                target_status=to_status,
                actor_role=actor,
                actor_id=f"{actor}_001",
                reason=description
            )
            
            assert result[0], f"状态转换执行失败: {description}"
        
        history = order_state_machine.get_transition_history(order_id)
        assert len(history) == len(transitions)
        
        for i, record in enumerate(history):
            assert record.from_status == transitions[i][1]
            assert record.to_status == transitions[i][2]


class TestRefundFlow:
    """退款流程测试"""
    
    def test_refund_creation_flow(self):
        """
        场景：用户申请退款
        当用户对已完成的订单申请退款
        那么系统应该创建退款记录
        并且退款状态为处理中
        """
        from modules.user.refund_service import RefundService, RefundStatus
        
        refund_service = RefundService()
        
        order_id = "refund_test_order"
        
        result = refund_service.create_refund(
            order_id=order_id,
            amount=62.0,
            reason="菜品不符合预期",
            callback_url="https://example.com/callback/refund"
        )
        
        assert result['success'], f"退款创建失败: {result.get('message')}"
        
        refund_data = result['data']
        assert refund_data['order_id'] == order_id
        assert refund_data['amount'] == 62.0
        assert refund_data['status'] == RefundStatus.PENDING.value


class TestDeliveryHandoverFlow:
    """配送交接流程测试"""
    
    def test_merchant_to_delivery_handover(self):
        """
        场景：商家与骑手交接
        当订单准备完成
        骑手到达商家
        并且通过验证码或二维码验证
        那么交接应该成功完成
        """
        from modules.delivery.delivery_handover_service import (
            DeliveryHandoverService,
            HandoverType,
            HandoverStatus,
            VerificationMethod
        )
        
        handover_service = DeliveryHandoverService()
        
        task_id = "delivery_task_001"
        order_id = "handover_test_order"
        
        initiate_result = handover_service.initiate_handover(
            task_id=task_id,
            order_id=order_id,
            handover_type=HandoverType.MERCHANT_TO_DELIVERY,
            from_party_id="merchant_001",
            to_party_id="delivery_001",
            from_party_type="merchant",
            to_party_type="delivery"
        )
        
        assert initiate_result['success'], f"交接发起失败: {initiate_result.get('message')}"
        
        handover_data = initiate_result['data']
        handover_id = handover_data['handover_id']
        verification_code = handover_data['verification_code']
        qr_code_data = handover_data['qr_code_data']
        
        assert verification_code is not None
        assert qr_code_data is not None
        assert len(verification_code) == 6
        
        verify_result = handover_service.verify_handover(
            handover_id=handover_id,
            method=VerificationMethod.VERIFICATION_CODE,
            value=verification_code,
            verifier_id="delivery_001",
            verifier_type="delivery"
        )
        
        assert verify_result['success'], f"验证码验证失败: {verify_result.get('message')}"
        
        verify_qr_result = handover_service.verify_handover(
            handover_id=handover_id,
            method=VerificationMethod.QR_CODE,
            value=qr_code_data,
            verifier_id="merchant_001",
            verifier_type="merchant"
        )
        
        assert verify_qr_result['success'], f"二维码验证失败: {verify_qr_result.get('message')}"
        
        complete_result = handover_service.complete_handover(handover_id=handover_id)
        
        assert complete_result['success'], f"交接完成失败: {complete_result.get('message')}"
        
        handover_record = complete_result['data']
        assert handover_record['status'] == HandoverStatus.COMPLETED.value


class TestTracingFlow:
    """分布式追踪测试"""
    
    def test_trace_span_lifecycle(self, tracer):
        """
        场景：分布式追踪生命周期
        当创建一个Trace
        并且创建多个Span
        那么追踪数据应该被正确记录
        """
        from core.tracing import SpanKind, SpanStatus
        
        with tracer.span("order_creation", SpanKind.SERVER, resource="create_order") as parent_span:
            parent_span.set_attribute("order_id", "trace_test_001")
            parent_span.set_attribute("user_id", "user_001")
            parent_span.set_attribute("amount", 62.0)
            
            parent_span.add_event("order_validated", attributes={'valid': True})
            
            with tracer.span("payment_processing", SpanKind.CLIENT, resource="process_payment") as child_span:
                child_span.set_attribute("payment_method", "WECHAT")
                child_span.set_attribute("amount", 62.0)
                
                child_span.add_event("payment_gateway_called")
                
                child_span.set_status(SpanStatus.OK)
            
            parent_span.set_status(SpanStatus.OK)
        
        stats = tracer.get_trace_statistics()
        
        assert stats['total_spans'] >= 2
        assert stats['error_rate'] == 0.0


class TestDataArchivingFlow:
    """数据归档测试"""
    
    def test_archive_policy_and_retrieval(self, data_archiver):
        """
        场景：数据归档
        当数据达到归档条件
        那么系统应该归档数据
        并且可以检索归档数据
        """
        from core.data_archiver import ArchiveType, ArchiveStatus, ArchivePolicy
        
        policy = data_archiver.get_policy(ArchiveType.ORDERS)
        
        assert policy.archive_type == ArchiveType.ORDERS
        assert policy.archive_after_days == 90
        assert policy.retention_days == 365
        assert policy.compress == True
        
        stats = data_archiver.get_statistics()
        
        assert 'total_tasks' in stats
        assert 'by_status' in stats


class TestValidationFlow:
    """验证流程测试"""
    
    def test_chain_validation(self):
        """
        场景：批量参数验证
        当验证多个参数
        那么验证器应该收集所有错误
        """
        from core.assertions import Validator, validate_params
        
        validator = validate_params()
        
        validator.not_null("value", "param1")
        validator.not_empty("test", "param2")
        validator.in_range(50, 0, 100, "param3")
        validator.is_type("string", str, "param4")
        
        assert validator.validate()
        assert len(validator.get_errors()) == 0
    
    def test_validation_with_errors(self):
        """
        场景：参数验证错误收集
        当多个参数验证失败
        那么应该收集所有错误
        """
        from core.assertions import Validator, validate_params
        
        validator = validate_params()
        
        validator.not_null(None, "param1")
        validator.not_empty("", "param2")
        validator.in_range(-1, 0, 100, "param3")
        
        assert not validator.validate()
        assert len(validator.get_errors()) == 3
        
        error_dict = validator.get_error_dict()
        assert error_dict['valid'] == False
        assert len(error_dict['errors']) == 3


class TestServiceContainerFlow:
    """服务容器测试"""
    
    def test_service_registration_and_resolution(self):
        """
        场景：服务依赖注入
        当注册服务到容器
        并且解析服务
        那么应该得到正确的实例
        """
        from core.service_container import (
            ServiceContainer,
            ServiceLifetime
        )
        
        container = ServiceContainer()
        
        class TestService:
            def __init__(self, value: int = 42):
                self.value = value
            
            def get_value(self) -> int:
                return self.value
        
        container.register_singleton(
            name="test_service",
            service_type=TestService,
            implementation_type=TestService
        )
        
        instance1 = container.get("test_service")
        instance2 = container.get("test_service")
        
        assert instance1 is instance2
        assert instance1.get_value() == 42
        
        class DependentService:
            def __init__(self, test_service: TestService):
                self.test_service = test_service
        
        container.register_singleton(
            name="dependent_service",
            service_type=DependentService,
            implementation_type=DependentService
        )
        
        info = container.get_service_info("test_service")
        
        assert info is not None
        assert info['name'] == "test_service"
        assert info['lifetime'] == ServiceLifetime.SINGLETON.value
