"""
外卖点餐系统配置文件
包含系统全局配置参数
"""

import os
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'food-delivery-secret-key-2024'
    
    DATABASE_CONFIG = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': 'password',
        'database': 'food_delivery',
        'charset': 'utf8mb4'
    }
    
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=2)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)
    
    PAYMENT_GATEWAYS = {
        'alipay': {
            'app_id': 'your_alipay_app_id',
            'app_private_key': 'your_private_key',
            'alipay_public_key': 'alipay_public_key'
        },
        'wechat': {
            'app_id': 'your_wechat_app_id',
            'mch_id': 'your_mch_id',
            'api_key': 'your_api_key'
        }
    }
    
    DELIVERY_CONFIG = {
        'max_delivery_distance_km': 5.0,
        'delivery_fee_per_km': 2.0,
        'base_delivery_fee': 3.0,
        'min_order_amount_for_free_delivery': 30.0,
        'estimated_delivery_time_min': 30,
        'estimated_delivery_time_max': 45
    }
    
    RECOMMENDATION_CONFIG = {
        'max_recommendations': 10,
        'collaborative_filtering_k': 5,
        'cold_start_threshold': 5
    }
    
    NOTIFICATION_CONFIG = {
        'sms_provider': 'aliyun',
        'email_provider': 'smtp',
        'push_provider': 'jpush'
    }
    
    MARKETING_CONFIG = {
        'coupon_expiry_days': 30,
        'max_coupons_per_user': 10,
        'points_per_yuan': 10
    }

class DevelopmentConfig(Config):
    DEBUG = True
    DATABASE_CONFIG = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': '',
        'database': 'food_delivery_dev',
        'charset': 'utf8mb4'
    }

class TestingConfig(Config):
    TESTING = True
    DATABASE_CONFIG = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': '',
        'database': 'food_delivery_test',
        'charset': 'utf8mb4'
    }

class ProductionConfig(Config):
    DEBUG = False

config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
