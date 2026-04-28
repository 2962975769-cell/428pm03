"""
外卖点餐系统 - 主入口文件
整合所有模块，提供完整的系统演示
"""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, Any
import sys

from config.settings import config
from models import (
    UserRole, OrderStatus, PaymentStatus, MerchantStatus,
    DeliveryStatus, CouponType
)
from modules import (
    AuthService,
    RecommendationService,
    CartService,
    OrderService,
    PaymentService,
    ReviewService,
    DishService,
    MerchantOrderService,
    AnalyticsService,
    DispatchService,
    TrackingService,
    MerchantReviewService,
    MarketingService,
    NotificationService,
    MonitoringService
)

class FoodDeliverySystem:
    def __init__(self):
        self._init_services()
        self._init_sample_data()
        self._link_services()
    
    def _init_services(self):
        self.auth_service = AuthService()
        self.recommendation_service = RecommendationService()
        self.cart_service = CartService()
        self.order_service = OrderService()
        self.payment_service = PaymentService(self.order_service)
        self.review_service = ReviewService()
        
        self.dish_service = DishService()
        self.merchant_order_service = MerchantOrderService(self.order_service)
        self.analytics_service = AnalyticsService(self.order_service, self.dish_service, self.merchant_order_service)
        
        self.dispatch_service = DispatchService(self.order_service)
        self.tracking_service = TrackingService(self.dispatch_service)
        
        self.merchant_review_service = MerchantReviewService()
        self.marketing_service = MarketingService()
        self.notification_service = NotificationService()
        self.monitoring_service = MonitoringService(self.order_service, self.merchant_review_service, self.dispatch_service)
    
    def _link_services(self):
        self.merchant_order_service.link_order_service(self.order_service)
        self.analytics_service.link_services(self.order_service, self.dish_service, self.merchant_order_service)
        self.dispatch_service.link_order_service(self.order_service)
        self.tracking_service.link_dispatch_service(self.dispatch_service)
        self.payment_service = PaymentService(self.order_service)
        self.monitoring_service.link_services(self.order_service, self.merchant_review_service, self.dispatch_service)
    
    def _init_sample_data(self):
        print("正在初始化示例数据...")
        
        self._create_sample_users()
        self._create_sample_merchants()
        self._create_sample_dishes()
        self._create_sample_coupons()
        self._create_sample_delivery_persons()
        
        print("示例数据初始化完成！\n")
    
    def _create_sample_users(self):
        users = [
            {
                'username': '张三',
                'password': '123456',
                'phone': '13800138001',
                'email': 'zhangsan@example.com',
                'role': UserRole.CUSTOMER
            },
            {
                'username': '李四',
                'password': '123456',
                'phone': '13800138002',
                'email': 'lisi@example.com',
                'role': UserRole.CUSTOMER
            },
            {
                'username': '王经理',
                'password': '123456',
                'phone': '13900139001',
                'email': 'wang@merchant.com',
                'role': UserRole.MERCHANT
            },
            {
                'username': '李店长',
                'password': '123456',
                'phone': '13900139002',
                'email': 'li@merchant.com',
                'role': UserRole.MERCHANT
            },
            {
                'username': '赵骑手',
                'password': '123456',
                'phone': '13700137001',
                'email': 'zhao@delivery.com',
                'role': UserRole.DELIVERY
            },
            {
                'username': '钱骑手',
                'password': '123456',
                'phone': '13700137002',
                'email': 'qian@delivery.com',
                'role': UserRole.DELIVERY
            },
            {
                'username': '管理员',
                'password': 'admin123',
                'phone': '18800188001',
                'email': 'admin@system.com',
                'role': UserRole.ADMIN
            }
        ]
        
        for user_data in users:
            result = self.auth_service.register(
                username=user_data['username'],
                password=user_data['password'],
                phone=user_data['phone'],
                email=user_data['email'],
                role=user_data['role']
            )
            if result['success']:
                print(f"  - 创建用户: {user_data['username']} ({user_data['role'].value})")
        
        print()
    
    def _create_sample_merchants(self):
        merchants = [
            {
                'owner_id': 'merchant_1',
                'name': '川湘居',
                'description': '正宗川湘家常菜，麻辣鲜香，地道口味',
                'phone': '010-88880001',
                'address': '北京市朝阳区建国路88号',
                'longitude': 116.4074,
                'latitude': 39.9042,
                'category': '川菜',
                'min_order_amount': Decimal('20.00'),
                'delivery_fee': Decimal('3.00'),
                'opening_time': '09:00',
                'closing_time': '22:00',
                'business_license': 'LIC123456789001',
                'health_license': 'HL123456789001',
                'tags': ['川菜', '湘菜', '外卖'],
                'status': 'approved'
            },
            {
                'owner_id': 'merchant_2',
                'name': '日式拉面屋',
                'description': '正宗日式拉面，浓厚骨汤，手工制作',
                'phone': '010-88880002',
                'address': '北京市海淀区中关村大街100号',
                'longitude': 116.3055,
                'latitude': 39.9847,
                'category': '日料',
                'min_order_amount': Decimal('25.00'),
                'delivery_fee': Decimal('4.00'),
                'opening_time': '10:00',
                'closing_time': '21:30',
                'business_license': 'LIC123456789002',
                'health_license': 'HL123456789002',
                'tags': ['日料', '拉面', '寿司'],
                'status': 'approved'
            },
            {
                'owner_id': 'merchant_1',
                'name': '粤式茶餐厅',
                'description': '正宗粤式茶点，早茶下午茶首选',
                'phone': '010-88880003',
                'address': '北京市东城区王府井大街50号',
                'longitude': 116.4100,
                'latitude': 39.9150,
                'category': '粤菜',
                'min_order_amount': Decimal('30.00'),
                'delivery_fee': Decimal('5.00'),
                'opening_time': '07:00',
                'closing_time': '22:00',
                'business_license': 'LIC123456789003',
                'health_license': 'HL123456789003',
                'tags': ['粤菜', '茶点', '早茶'],
                'status': 'pending'
            }
        ]
        
        for i, merchant_data in enumerate(merchants):
            result = self.merchant_review_service.submit_merchant_application(
                owner_id=merchant_data['owner_id'],
                name=merchant_data['name'],
                description=merchant_data['description'],
                phone=merchant_data['phone'],
                address=merchant_data['address'],
                longitude=merchant_data['longitude'],
                latitude=merchant_data['latitude'],
                category=merchant_data['category'],
                min_order_amount=merchant_data['min_order_amount'],
                delivery_fee=merchant_data['delivery_fee'],
                opening_time=merchant_data['opening_time'],
                closing_time=merchant_data['closing_time'],
                business_license=merchant_data['business_license'],
                health_license=merchant_data['health_license'],
                tags=merchant_data['tags']
            )
            if result['success']:
                merchant = self.merchant_review_service._merchants[result['data']['id']]
                if merchant_data['status'] == 'approved':
                    self.merchant_review_service.approve_merchant(
                        merchant_id=merchant.id,
                        admin_id='admin_1',
                        comment='审核通过'
                    )
                print(f"  - 创建商家: {merchant_data['name']} ({merchant_data['category']})")
        
        print()
    
    def _create_sample_dishes(self):
        merchants = list(self.merchant_review_service._merchants.values())
        
        if len(merchants) >= 1:
            merchant1 = merchants[0]
            dishes1 = [
                {
                    'name': '麻婆豆腐',
                    'description': '经典川菜，麻辣鲜香，豆腐嫩滑',
                    'price': Decimal('28.00'),
                    'original_price': Decimal('35.00'),
                    'category': '热菜',
                    'tags': ['辣', '推荐'],
                    'is_recommended': True
                },
                {
                    'name': '宫保鸡丁',
                    'description': '花生香脆，鸡肉嫩滑，微辣开胃',
                    'price': Decimal('32.00'),
                    'category': '热菜',
                    'tags': ['辣', '经典'],
                    'is_recommended': True
                },
                {
                    'name': '水煮鱼',
                    'description': '鱼片嫩滑，麻辣鲜香，汤汁浓郁',
                    'price': Decimal('68.00'),
                    'original_price': Decimal('88.00'),
                    'category': '热菜',
                    'tags': ['辣', '招牌'],
                    'is_recommended': True
                },
                {
                    'name': '蛋炒饭',
                    'description': '粒粒分明，蛋香浓郁',
                    'price': Decimal('15.00'),
                    'category': '主食',
                    'tags': ['主食'],
                    'is_recommended': False
                },
                {
                    'name': '酸梅汤',
                    'description': '冰镇酸梅汤，解辣开胃',
                    'price': Decimal('8.00'),
                    'category': '饮料',
                    'tags': ['饮料'],
                    'is_recommended': False
                }
            ]
            
            for dish_data in dishes1:
                result = self.dish_service.create_dish(
                    merchant_id=merchant1.id,
                    name=dish_data['name'],
                    description=dish_data['description'],
                    price=dish_data['price'],
                    category=dish_data['category'],
                    original_price=dish_data.get('original_price'),
                    tags=dish_data.get('tags'),
                    is_recommended=dish_data.get('is_recommended', False)
                )
                if result['success']:
                    print(f"  - 创建菜品: {dish_data['name']} ({merchant1.name})")
        
        if len(merchants) >= 2:
            merchant2 = merchants[1]
            dishes2 = [
                {
                    'name': '豚骨拉面',
                    'description': '浓厚豚骨汤底，手工拉面',
                    'price': Decimal('38.00'),
                    'category': '拉面',
                    'tags': ['招牌', '推荐'],
                    'is_recommended': True
                },
                {
                    'name': '味噌拉面',
                    'description': '日式味噌汤底，风味独特',
                    'price': Decimal('35.00'),
                    'category': '拉面',
                    'tags': ['经典'],
                    'is_recommended': True
                },
                {
                    'name': '三文鱼刺身',
                    'description': '新鲜三文鱼，切片薄厚均匀',
                    'price': Decimal('58.00'),
                    'category': '刺身',
                    'tags': ['新鲜', '推荐'],
                    'is_recommended': True
                },
                {
                    'name': '日式煎饺',
                    'description': '外皮酥脆，馅料鲜美',
                    'price': Decimal('22.00'),
                    'category': '小吃',
                    'tags': ['小吃'],
                    'is_recommended': False
                }
            ]
            
            for dish_data in dishes2:
                result = self.dish_service.create_dish(
                    merchant_id=merchant2.id,
                    name=dish_data['name'],
                    description=dish_data['description'],
                    price=dish_data['price'],
                    category=dish_data['category'],
                    tags=dish_data.get('tags'),
                    is_recommended=dish_data.get('is_recommended', False)
                )
                if result['success']:
                    print(f"  - 创建菜品: {dish_data['name']} ({merchant2.name})")
        
        print()
    
    def _create_sample_coupons(self):
        coupons = [
            {
                'name': '新人专享券',
                'description': '新用户专享，满30减10',
                'discount_type': CouponType.FIXED,
                'discount_value': Decimal('10.00'),
                'min_order_amount': Decimal('30.00'),
                'total_quantity': 100,
                'start_time': datetime.now(),
                'end_time': datetime.now() + timedelta(days=30)
            },
            {
                'name': '满减优惠券',
                'description': '满50减15，全场通用',
                'discount_type': CouponType.FIXED,
                'discount_value': Decimal('15.00'),
                'min_order_amount': Decimal('50.00'),
                'total_quantity': 200,
                'start_time': datetime.now(),
                'end_time': datetime.now() + timedelta(days=15)
            },
            {
                'name': '折扣优惠券',
                'description': '全场8折，最高减免20元',
                'discount_type': CouponType.PERCENT,
                'discount_value': Decimal('8'),
                'min_order_amount': Decimal('20.00'),
                'total_quantity': 150,
                'start_time': datetime.now(),
                'end_time': datetime.now() + timedelta(days=7)
            }
        ]
        
        for coupon_data in coupons:
            result = self.marketing_service.create_coupon(
                name=coupon_data['name'],
                description=coupon_data['description'],
                discount_type=coupon_data['discount_type'],
                discount_value=coupon_data['discount_value'],
                min_order_amount=coupon_data['min_order_amount'],
                total_quantity=coupon_data['total_quantity'],
                start_time=coupon_data['start_time'],
                end_time=coupon_data['end_time']
            )
            if result['success']:
                print(f"  - 创建优惠券: {coupon_data['name']}")
        
        print()
    
    def _create_sample_delivery_persons(self):
        delivery_persons = [
            {
                'user_id': 'delivery_1',
                'name': '赵师傅',
                'phone': '13700137001',
                'id_card': '110101199001011234',
                'vehicle_type': '电动车',
                'vehicle_no': '京A12345'
            },
            {
                'user_id': 'delivery_2',
                'name': '钱师傅',
                'phone': '13700137002',
                'id_card': '110101199002022345',
                'vehicle_type': '摩托车',
                'vehicle_no': '京B67890'
            }
        ]
        
        for dp_data in delivery_persons:
            result = self.dispatch_service.register_delivery_person(
                user_id=dp_data['user_id'],
                name=dp_data['name'],
                phone=dp_data['phone'],
                id_card=dp_data['id_card'],
                vehicle_type=dp_data['vehicle_type'],
                vehicle_no=dp_data['vehicle_no']
            )
            if result['success']:
                print(f"  - 创建配送员: {dp_data['name']}")
                self.dispatch_service.update_delivery_person_status(
                    delivery_id=result['data']['id'],
                    status=DeliveryStatus.AVAILABLE,
                    longitude=116.4074,
                    latitude=39.9042
                )
        
        print()
    
    def run_demo(self):
        print("=" * 60)
        print("        外卖点餐系统 - 完整功能演示")
        print("=" * 60)
        print()
        
        self._demo_user_registration_login()
        self._demo_smart_recommendation()
        self._demo_cart_and_order()
        self._demo_merchant_operations()
        self._demo_delivery_operations()
        self._demo_system_management()
        self._demo_data_analytics()
        
        print("\n" + "=" * 60)
        print("        演示结束 - 感谢使用外卖点餐系统")
        print("=" * 60)
    
    def _demo_user_registration_login(self):
        print("【1. 用户注册与登录演示】")
        print("-" * 40)
        
        print("\n1.1 用户登录测试")
        print("-" * 20)
        
        users = list(self.auth_service._users.values())
        if users:
            test_user = users[0]
            print(f"测试用户: {test_user.username}")
            print(f"手机号: {test_user.phone}")
            
            login_result = self.auth_service.login(
                phone=test_user.phone,
                password='123456'
            )
            
            if login_result['success']:
                print(f"登录成功！")
                print(f"用户ID: {login_result['data']['user']['id']}")
                print(f"Token: {login_result['data']['token'][:30]}...")
                
                self.current_user = test_user
                self.current_token = login_result['data']['token']
            else:
                print(f"登录失败: {login_result['message']}")
        
        print("\n1.2 查看用户信息")
        print("-" * 20)
        
        if hasattr(self, 'current_user'):
            info_result = self.auth_service.get_user_info(self.current_user.id)
            if info_result['success']:
                user_data = info_result['data']
                print(f"用户名: {user_data['username']}")
                print(f"手机号: {user_data['phone']}")
                print(f"邮箱: {user_data['email']}")
                print(f"角色: {user_data['role']}")
                print(f"注册时间: {user_data['created_at']}")
        
        print()
    
    def _demo_smart_recommendation(self):
        print("【2. 智能推荐演示】")
        print("-" * 40)
        
        merchants = self.merchant_review_service._merchants
        dishes = self.dish_service._dishes
        
        print("\n2.1 基于冷启动的推荐（新用户）")
        print("-" * 20)
        
        users = list(self.auth_service._users.values())
        if users:
            user = users[0]
            
            print(f"用户: {user.username}")
            print("推荐商家列表:")
            
            merchant_recs = self.recommendation_service.recommend_merchants(
                user_id=user.id,
                merchants={mid: m for mid, m in merchants.items() if m.status.value == 'approved'},
                max_recommendations=5
            )
            
            for i, rec in enumerate(merchant_recs, 1):
                print(f"  {i}. {rec['name']}")
                print(f"     分类: {rec['category']}")
                print(f"     评分: {rec['rating']} | 月售: {rec['monthly_sales']}单")
                print(f"     起送: ¥{rec['min_order_amount']} | 配送费: ¥{rec['delivery_fee']}")
                print(f"     推荐分数: {rec['recommendation_score']}")
                print()
        
        print("\n2.2 菜品推荐")
        print("-" * 20)
        
        if users and merchants and dishes:
            approved_merchants = {mid: m for mid, m in merchants.items() if m.status.value == 'approved'}
            
            dish_recs = self.recommendation_service.recommend_dishes(
                user_id=user.id,
                merchants=approved_merchants,
                dishes=dishes,
                max_recommendations=5
            )
            
            if dish_recs:
                print("推荐菜品列表:")
                for i, rec in enumerate(dish_recs, 1):
                    print(f"  {i}. {rec['name']}")
                    print(f"     商家: {rec['merchant_name']}")
                    print(f"     价格: ¥{rec['price']}")
                    if rec['original_price']:
                        print(f"     原价: ¥{rec['original_price']} (省¥{rec['original_price'] - rec['price']})")
                    print(f"     销量: {rec['sales_count']}份 | 评分: {rec['rating']}")
                    print(f"     预测评分: {rec['predicted_rating']}")
                    print()
            else:
                print("（新用户冷启动，暂无个性化推荐）")
        
        print()
    
    def _demo_cart_and_order(self):
        print("【3. 购物车与订单管理演示】")
        print("-" * 40)
        
        users = list(self.auth_service._users.values())
        merchants = list(self.merchant_review_service._merchants.values())
        dishes = list(self.dish_service._dishes.values())
        
        if not users or not merchants or not dishes:
            print("数据不足，跳过演示")
            return
        
        user = users[0]
        merchant = merchants[0]
        dish1 = dishes[0] if len(dishes) > 0 else None
        dish2 = dishes[1] if len(dishes) > 1 else None
        
        print("\n3.1 添加商品到购物车")
        print("-" * 20)
        
        if dish1:
            result = self.cart_service.add_item(
                user_id=user.id,
                merchant_id=merchant.id,
                dish_id=dish1.id,
                dish_name=dish1.name,
                price=dish1.price,
                quantity=2
            )
            
            if result['success']:
                print(f"已添加: {dish1.name} x 2")
                print(f"当前购物车: {result['data']['item_count']}件商品, 总计¥{result['data']['total_amount']}")
        
        if dish2:
            result = self.cart_service.add_item(
                user_id=user.id,
                merchant_id=merchant.id,
                dish_id=dish2.id,
                dish_name=dish2.name,
                price=dish2.price,
                quantity=1
            )
            
            if result['success']:
                print(f"已添加: {dish2.name} x 1")
                print(f"当前购物车: {result['data']['item_count']}件商品, 总计¥{result['data']['total_amount']}")
        
        print("\n3.2 查看购物车")
        print("-" * 20)
        
        cart_result = self.cart_service.get_cart(user.id)
        if cart_result['success'] and cart_result['data']:
            cart = cart_result['data']
            print(f"购物车ID: {cart['cart_id']}")
            print(f"商家ID: {cart['merchant_id']}")
            print(f"商品列表:")
            for item in cart['items']:
                print(f"  - {item['dish_name']}: ¥{item['price']} x {item['quantity']} = ¥{item['price'] * item['quantity']}")
            print(f"商品总数: {cart['item_count']}件")
            print(f"商品总价: ¥{cart['total_amount']}")
        
        print("\n3.3 创建订单")
        print("-" * 20)
        
        if cart_result['success'] and cart_result['data']:
            cart = cart_result['data']
            
            goods_amount = Decimal(str(cart['total_amount']))
            delivery_fee = merchant.delivery_fee if goods_amount < merchant.min_order_amount else Decimal('0')
            package_fee = Decimal('2.00')
            total_before_discount = goods_amount + delivery_fee + package_fee
            discount_amount = Decimal('0')
            actual_amount = total_before_discount - discount_amount
            
            order_result = self.order_service.create_order(
                user_id=user.id,
                merchant_id=merchant.id,
                address_id='addr_001',
                items=cart['items'],
                total_amount=goods_amount,
                discount_amount=discount_amount,
                delivery_fee=delivery_fee,
                package_fee=package_fee,
                actual_amount=actual_amount,
                remark='少放辣，谢谢！'
            )
            
            if order_result['success']:
                order = order_result['data']
                self.current_order_id = order['id']
                self.current_order_no = order['order_no']
                
                print(f"订单创建成功！")
                print(f"订单号: {order['order_no']}")
                print(f"订单ID: {order['id']}")
                print(f"商品金额: ¥{order['total_amount']}")
                print(f"配送费: ¥{order['delivery_fee']}")
                print(f"包装费: ¥{order['package_fee']}")
                print(f"优惠金额: ¥{order['discount_amount']}")
                print(f"实付金额: ¥{order['actual_amount']}")
                print(f"订单状态: {order['status_display']}")
                
                self.merchant_order_service.record_merchant_order(merchant.id, order['id'])
        
        print("\n3.4 支付订单")
        print("-" * 20)
        
        if hasattr(self, 'current_order_id'):
            order_result = self.order_service.get_order(self.current_order_id)
            if order_result['success']:
                order = order_result['data']
                
                payment_result = self.payment_service.create_payment(
                    order_id=self.current_order_id,
                    payment_method='alipay',
                    amount=Decimal(str(order['actual_amount']))
                )
                
                if payment_result['success']:
                    print(f"支付订单创建成功！")
                    print(f"交易ID: {payment_result['data']['transaction_id']}")
                    print(f"支付方式: {payment_result['data']['payment_method']}")
                    print(f"支付金额: ¥{payment_result['data']['amount']}")
                    print(f"支付状态: {payment_result['data']['status']}")
                    
                    self.payment_service.process_payment_callback(
                        transaction_id=payment_result['data']['transaction_id'],
                        payment_method='alipay',
                        success=True,
                        third_party_transaction_id='ALI' + payment_result['data']['transaction_id']
                    )
                    
                    print(f"\n支付成功！订单状态已更新")
                    
                    updated_order = self.order_service.get_order(self.current_order_id)
                    if updated_order['success']:
                        print(f"订单状态: {updated_order['data']['status_display']}")
        
        print("\n3.5 订单时间线")
        print("-" * 20)
        
        if hasattr(self, 'current_order_id'):
            timeline_result = self.order_service.get_order_timeline(self.current_order_id)
            if timeline_result['success']:
                timeline = timeline_result['data']
                print(f"订单号: {timeline['order_no']}")
                print(f"当前状态: {timeline['current_status_display']}")
                print("\n时间线:")
                for event in timeline['timeline']:
                    print(f"  [{event['time']}] {event['status_display']}: {event['description']}")
        
        print()
    
    def _demo_merchant_operations(self):
        print("【4. 商家端操作演示】")
        print("-" * 40)
        
        merchants = list(self.merchant_review_service._merchants.values())
        
        if not merchants:
            print("数据不足，跳过演示")
            return
        
        merchant = merchants[0]
        
        print("\n4.1 商家订单处理")
        print("-" * 20)
        
        print(f"商家: {merchant.name}")
        print(f"状态: {'营业中' if merchant.is_open() else '休息中'}")
        
        orders_result = self.merchant_order_service.get_merchant_orders(merchant.id)
        if orders_result['success']:
            orders = orders_result['data']['orders']
            print(f"订单总数: {orders_result['data']['total']}")
            print(f"待处理: {orders_result['data']['stats'].get('pending_orders', 0)}")
            print(f"备餐中: {orders_result['data']['stats'].get('preparing_orders', 0)}")
            
            if orders:
                print("\n订单列表:")
                for order in orders[:3]:
                    print(f"  订单号: {order['order_no']}")
                    print(f"  状态: {order['status_display']}")
                    print(f"  金额: ¥{order['actual_amount']}")
                    print(f"  时间: {order['created_at']}")
                    print()
        
        print("\n4.2 商家接单操作")
        print("-" * 20)
        
        if hasattr(self, 'current_order_id'):
            confirm_result = self.merchant_order_service.confirm_order(
                merchant_id=merchant.id,
                order_id=self.current_order_id
            )
            
            if confirm_result['success']:
                print(f"商家已接单！")
                print(f"订单状态: {confirm_result['data']['status_display']}")
                
                prepare_result = self.merchant_order_service.start_preparing(
                    merchant_id=merchant.id,
                    order_id=self.current_order_id
                )
                
                if prepare_result['success']:
                    print(f"开始备餐！")
                    print(f"订单状态: {prepare_result['data']['status_display']}")
                    
                    ready_result = self.merchant_order_service.ready_for_pickup(
                        merchant_id=merchant.id,
                        order_id=self.current_order_id
                    )
                    
                    if ready_result['success']:
                        print(f"备餐完成，等待骑手取餐！")
                        print(f"订单状态: {ready_result['data']['status_display']}")
        
        print("\n4.3 菜品管理")
        print("-" * 20)
        
        dishes_result = self.dish_service.get_merchant_dishes(merchant.id)
        if dishes_result['success']:
            dishes = dishes_result['data']['dishes']
            categories = dishes_result['data']['categories']
            
            print(f"菜品总数: {dishes_result['data']['total']}")
            print(f"菜品分类: {[c['name'] for c in categories]}")
            
            if dishes:
                print("\n菜品列表:")
                for dish in dishes[:5]:
                    status = "上架" if dish['is_available'] else "下架"
                    recommended = "推荐" if dish['is_recommended'] else ""
                    print(f"  {dish['name']}: ¥{dish['price']} [{status}] {recommended}")
                    print(f"  销量: {dish['sales_count']} | 评分: {dish['rating']}")
                    print()
        
        print()
    
    def _demo_delivery_operations(self):
        print("【5. 配送端操作演示】")
        print("-" * 40)
        
        delivery_persons = list(self.dispatch_service._delivery_persons.values())
        
        if not delivery_persons:
            print("数据不足，跳过演示")
            return
        
        delivery_person = delivery_persons[0]
        
        print("\n5.1 配送员状态")
        print("-" * 20)
        
        print(f"配送员: {delivery_person.name}")
        print(f"手机号: {delivery_person.phone}")
        print(f"车辆类型: {delivery_person.vehicle_type}")
        print(f"车牌号: {delivery_person.vehicle_no}")
        print(f"当前状态: {delivery_person.status.value}")
        print(f"完成订单: {delivery_person.completed_orders}单")
        print(f"评分: {delivery_person.rating}")
        print(f"当前位置: 经度{delivery_person.current_longitude}, 纬度{delivery_person.current_latitude}")
        
        print("\n5.2 智能派单演示")
        print("-" * 20)
        
        if hasattr(self, 'current_order_id'):
            self.dispatch_service.add_pending_order(self.current_order_id)
            
            dispatch_result = self.dispatch_service.dispatch_pending_orders()
            
            if dispatch_result['success']:
                print(f"派单结果:")
                print(f"  已派单: {dispatch_result['data']['dispatched_count']}单")
                print(f"  失败: {dispatch_result['data']['failed_count']}单")
                print(f"  待派单: {dispatch_result['data']['remaining_pending']}单")
                
                task_id = self.dispatch_service._order_task_map.get(self.current_order_id)
                if task_id:
                    task_result = self.dispatch_service.get_task_detail(task_id)
                    if task_result['success']:
                        task = task_result['data']
                        print(f"\n配送任务详情:")
                        print(f"  任务ID: {task['id']}")
                        print(f"  订单ID: {task['order_id']}")
                        print(f"  配送员ID: {task['delivery_person_id']}")
                        print(f"  任务状态: {task['status']}")
                        print(f"  预计距离: {task['estimated_distance']}公里")
                        print(f"  预计时长: {task['estimated_duration']}分钟")
        
        print("\n5.3 配送员取餐与配送")
        print("-" * 20)
        
        task_id = self.dispatch_service._order_task_map.get(self.current_order_id) if hasattr(self, 'current_order_id') else None
        
        if task_id:
            pickup_result = self.dispatch_service.pickup_order(
                task_id=task_id,
                delivery_id=delivery_person.id
            )
            
            if pickup_result['success']:
                print(f"骑手已取餐！")
                print(f"任务状态: {pickup_result['data']['status']}")
                
                self.tracking_service.update_location(
                    delivery_id=delivery_person.id,
                    longitude=116.4100,
                    latitude=39.9100,
                    speed=5.5,
                    bearing=90.0
                )
                
                print(f"\n位置已更新")
                
                complete_result = self.dispatch_service.complete_delivery(
                    task_id=task_id,
                    delivery_id=delivery_person.id
                )
                
                if complete_result['success']:
                    print(f"\n配送完成！")
                    print(f"任务状态: {complete_result['data']['status']}")
        
        print("\n5.4 实时轨迹跟踪")
        print("-" * 20)
        
        if task_id:
            track_result = self.tracking_service.get_task_track(task_id)
            if track_result['success']:
                track = track_result['data']
                print(f"任务ID: {track['task_id']}")
                print(f"轨迹点数: {track['total_points']}")
                print(f"简化后: {track['simplified_points']}")
                
                if track['track']:
                    print(f"\n轨迹采样:")
                    for point in track['track'][:3]:
                        print(f"  时间: {point['timestamp']}")
                        print(f"  位置: 经度{point['longitude']}, 纬度{point['latitude']}")
                        print()
                
                if track['eta']:
                    print(f"预计到达时间 (ETA):")
                    print(f"  距离: {track['eta']['distance_km']}公里")
                    print(f"  预计时间: {track['eta']['eta_minutes']}分钟")
                    print(f"  目标类型: {track['eta']['target_type']}")
        
        print()
    
    def _demo_system_management(self):
        print("【6. 系统管理演示】")
        print("-" * 40)
        
        print("\n6.1 商家审核管理")
        print("-" * 20)
        
        pending_result = self.merchant_review_service.get_pending_reviews()
        if pending_result['success']:
            pending = pending_result['data']['merchants']
            print(f"待审核商家: {pending_result['data']['total']}家")
            
            if pending:
                merchant = pending[0]
                print(f"\n待审核商家详情:")
                print(f"  商家名称: {merchant['name']}")
                print(f"  联系电话: {merchant['phone']}")
                print(f"  经营地址: {merchant['address']}")
                print(f"  经营分类: {merchant['category']}")
                print(f"  申请时间: {merchant['created_at']}")
                
                print(f"\n审核操作:")
                print(f"  操作: 通过审核")
                
                approve_result = self.merchant_review_service.approve_merchant(
                    merchant_id=merchant['id'],
                    admin_id='admin_1',
                    comment='资质齐全，审核通过'
                )
                
                if approve_result['success']:
                    print(f"  结果: 审核通过")
                    print(f"  商家状态: {approve_result['data']['status']}")
        
        print("\n6.2 优惠券管理")
        print("-" * 20)
        
        coupons_result = self.marketing_service.get_all_coupons()
        if coupons_result['success']:
            coupons = coupons_result['data']['coupons']
            print(f"优惠券总数: {coupons_result['data']['total']}")
            
            if coupons:
                print("\n优惠券列表:")
                for coupon in coupons:
                    if coupon['discount_type'] == 'fixed':
                        discount_info = f"减¥{coupon['discount_value']}"
                    elif coupon['discount_type'] == 'percent':
                        discount_info = f"{coupon['discount_value']}折"
                    else:
                        discount_info = "免配送费"
                    
                    print(f"  名称: {coupon['name']}")
                    print(f"  优惠: 满¥{coupon['min_order_amount']} {discount_info}")
                    print(f"  发放: {coupon['used_quantity']}/{coupon['total_quantity']}")
                    print(f"  有效期: {coupon['start_time']} ~ {coupon['end_time']}")
                    print()
        
        print("\n6.3 消息通知系统")
        print("-" * 20)
        
        users = list(self.auth_service._users.values())
        if users:
            user = users[0]
            
            self.notification_service.send_system_notification(
                user_id=user.id,
                title='系统维护通知',
                content='系统将于今晚23:00-次日02:00进行维护，期间可能影响部分功能使用，请提前做好准备。'
            )
            
            self.notification_service.send_marketing_notification(
                user_id=user.id,
                title='新优惠券到账！',
                content='您有一张满50减15的优惠券即将过期，快来使用吧！'
            )
            
            notifications_result = self.notification_service.get_user_notifications(user.id)
            if notifications_result['success']:
                notifications = notifications_result['data']['notifications']
                print(f"用户通知:")
                print(f"  未读数量: {notifications_result['data']['unread_count']}")
                print(f"  通知总数: {notifications_result['data']['total']}")
                
                if notifications:
                    print(f"\n通知列表:")
                    for notif in notifications[:3]:
                        status = "已读" if notif['is_read'] else "未读"
                        print(f"  [{status}] {notif['title']}")
                        print(f"  内容: {notif['content'][:50]}...")
                        print(f"  时间: {notif['created_at']}")
                        print()
        
        print()
    
    def _demo_data_analytics(self):
        print("【7. 数据分析与监控演示】")
        print("-" * 40)
        
        merchants = list(self.merchant_review_service._merchants.values())
        
        print("\n7.1 实时数据监控")
        print("-" * 20)
        
        metrics_result = self.monitoring_service.get_realtime_metrics()
        if metrics_result['success']:
            metrics = metrics_result['data']
            print(f"数据时间: {metrics['timestamp']}")
            print()
            
            order_stats = metrics['orders']
            print(f"【订单数据】")
            print(f"  总订单数: {order_stats.get('total_orders', 0)}")
            print(f"  今日订单: {order_stats.get('today_orders', 0)}")
            print(f"  今日营收: ¥{order_stats.get('today_revenue', 0)}")
            print(f"  待支付: {order_stats.get('pending_payment', 0)} | 待接单: {order_stats.get('paid', 0)}")
            print(f"  备餐中: {order_stats.get('preparing', 0)} | 配送中: {order_stats.get('delivering', 0)}")
            print(f"  已完成: {order_stats.get('delivered', 0)} | 已取消: {order_stats.get('cancelled', 0)}")
            print()
            
            merchant_stats = metrics['merchants']
            print(f"【商家数据】")
            print(f"  商家总数: {merchant_stats.get('total_merchants', 0)}")
            print(f"  已通过: {merchant_stats.get('approved', 0)}")
            print(f"  待审核: {merchant_stats.get('pending_review', 0)}")
            print(f"  已暂停: {merchant_stats.get('suspended', 0)}")
            print()
            
            delivery_stats = metrics['delivery']
            print(f"【配送数据】")
            print(f"  配送员总数: {delivery_stats.get('total_delivery_persons', 0)}")
            print(f"  空闲: {delivery_stats.get('available', 0)} | 忙碌: {delivery_stats.get('busy', 0)}")
            print(f"  离线: {delivery_stats.get('offline', 0)}")
            print(f"  待派单: {delivery_stats.get('pending_dispatch', 0)}")
            print(f"  进行中任务: {delivery_stats.get('active_tasks', 0)}")
        
        print("\n7.2 系统健康状态")
        print("-" * 20)
        
        health_result = self.monitoring_service.get_system_health()
        if health_result['success']:
            health = health_result['data']
            print(f"系统状态: {health['status'].upper()}")
            print(f"最后检查: {health['last_check']}")
            print()
            
            if 'components' in health:
                print(f"组件状态:")
                for comp_name, comp_info in health['components'].items():
                    print(f"  {comp_name.upper()}: {comp_info['status'].upper()}")
                    if 'message' in comp_info:
                        print(f"    - {comp_info['message']}")
        
        print("\n7.3 商家数据分析")
        print("-" * 20)
        
        if merchants:
            merchant = merchants[0]
            
            today = datetime.now()
            start_date = today - timedelta(days=7)
            end_date = today
            
            sales_result = self.analytics_service.get_sales_overview(
                merchant_id=merchant.id,
                start_date=start_date,
                end_date=end_date
            )
            
            if sales_result['success']:
                sales = sales_result['data']
                print(f"商家: {merchant.name}")
                print(f"统计周期: {start_date.strftime('%Y-%m-%d')} ~ {end_date.strftime('%Y-%m-%d')}")
                print()
                print(f"【销售概览】")
                print(f"  总营收: ¥{sales['total_revenue']}")
                print(f"  总订单: {sales['total_orders']}单")
                print(f"  完成订单: {sales['completed_orders']}单")
                print(f"  取消订单: {sales['cancelled_orders']}单")
                print(f"  客单价: ¥{sales['avg_order_value']}")
                print(f"  完成率: {sales['completion_rate']}%")
                
                if sales['daily_trend']:
                    print(f"\n【每日趋势】")
                    print(f"{'日期':<12} {'营收':<10} {'订单数':<8}")
                    print("-" * 35)
                    for day in sales['daily_trend'][-7:]:
                        print(f"{day['date']:<12} ¥{day['revenue']:<9.2f} {day['orders']:<8}")
            
            print("\n【菜品销量排名】")
            
            ranking_result = self.analytics_service.get_dish_sales_ranking(
                merchant_id=merchant.id,
                start_date=start_date,
                end_date=end_date,
                top_n=5
            )
            
            if ranking_result['success']:
                ranking = ranking_result['data']['ranking']
                if ranking:
                    print(f"{'排名':<4} {'菜品名':<15} {'销量':<8} {'营收':<10} {'占比':<8}")
                    print("-" * 50)
                    for i, item in enumerate(ranking, 1):
                        print(f"{i:<4} {item['name']:<15} {item['quantity']:<8} ¥{item['revenue']:<9.2f} {item['proportion']:<6.2f}%")
                else:
                    print("（暂无销售数据）")
        
        print("\n7.4 告警管理")
        print("-" * 20)
        
        alerts_result = self.monitoring_service.get_alerts(is_resolved=False, limit=10)
        if alerts_result['success']:
            alerts = alerts_result['data']['alerts']
            total = alerts_result['data']['total']
            
            print(f"未解决告警: {total}条")
            
            if alerts:
                print("\n告警列表:")
                for alert in alerts[:5]:
                    level_map = {'warning': '警告', 'error': '错误', 'info': '信息'}
                    print(f"  [{level_map.get(alert['level'], alert['level'])}] {alert['message']}")
                    print(f"  分类: {alert['category']}")
                    print(f"  时间: {alert['created_at']}")
                    print()
            else:
                print("（系统运行正常，无告警）")
        
        print()

def main():
    print("欢迎使用外卖点餐系统！")
    print()
    
    system = FoodDeliverySystem()
    system.run_demo()
    
    return 0

if __name__ == '__main__':
    sys.exit(main())
