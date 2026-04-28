"""
商家端 - 数据分析服务模块
实现销售数据、用户行为、菜品分析等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from decimal import Decimal
from collections import defaultdict

from models import Order, OrderStatus, Dish

class AnalyticsService:
    def __init__(
        self,
        order_service: Any = None,
        dish_service: Any = None,
        merchant_order_service: Any = None
    ):
        self._order_service = order_service
        self._dish_service = dish_service
        self._merchant_order_service = merchant_order_service
        self._order_dish_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    
    def link_services(
        self,
        order_service: Any,
        dish_service: Any,
        merchant_order_service: Any
    ):
        self._order_service = order_service
        self._dish_service = dish_service
        self._merchant_order_service = merchant_order_service
    
    def record_order_dishes(self, order_id: str, items: List[Dict[str, Any]]):
        for item in items:
            dish_id = item.get('dish_id')
            if dish_id:
                quantity = item.get('quantity', 1)
                self._order_dish_stats[order_id][dish_id] += quantity
    
    def get_sales_overview(
        self,
        merchant_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        if not self._order_service or not self._merchant_order_service:
            return {
                'success': False,
                'message': '服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        order_ids = self._merchant_order_service._merchant_orders.get(merchant_id, [])
        
        total_revenue = Decimal('0')
        total_orders = 0
        completed_orders = 0
        cancelled_orders = 0
        daily_stats = defaultdict(lambda: {'revenue': Decimal('0'), 'orders': 0})
        
        for order_id in order_ids:
            order_result = self._order_service.get_order(order_id)
            if not order_result['success']:
                continue
            
            order_data = order_result['data']
            order_created_at = datetime.fromisoformat(order_data['created_at'])
            
            if order_created_at < start_date or order_created_at > end_date:
                continue
            
            total_orders += 1
            
            date_key = order_created_at.strftime('%Y-%m-%d')
            daily_stats[date_key]['orders'] += 1
            
            if order_data['status'] == OrderStatus.DELIVERED.value:
                completed_orders += 1
                revenue = Decimal(str(order_data['actual_amount']))
                total_revenue += revenue
                daily_stats[date_key]['revenue'] += revenue
            elif order_data['status'] == OrderStatus.CANCELLED.value:
                cancelled_orders += 1
        
        avg_order_value = float(total_revenue / completed_orders) if completed_orders > 0 else 0
        completion_rate = (completed_orders / total_orders * 100) if total_orders > 0 else 0
        
        daily_trend = []
        current_date = start_date
        while current_date <= end_date:
            date_key = current_date.strftime('%Y-%m-%d')
            daily_trend.append({
                'date': date_key,
                'revenue': float(daily_stats[date_key]['revenue']),
                'orders': daily_stats[date_key]['orders']
            })
            current_date += timedelta(days=1)
        
        return {
            'success': True,
            'data': {
                'total_revenue': float(total_revenue),
                'total_orders': total_orders,
                'completed_orders': completed_orders,
                'cancelled_orders': cancelled_orders,
                'avg_order_value': round(avg_order_value, 2),
                'completion_rate': round(completion_rate, 2),
                'daily_trend': daily_trend
            }
        }
    
    def get_dish_sales_ranking(
        self,
        merchant_id: str,
        start_date: datetime,
        end_date: datetime,
        top_n: int = 10
    ) -> Dict[str, Any]:
        if not self._order_service or not self._dish_service:
            return {
                'success': False,
                'message': '服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        dish_sales = defaultdict(lambda: {'quantity': 0, 'revenue': Decimal('0')})
        
        for order_id, dishes in self._order_dish_stats.items():
            order_result = self._order_service.get_order(order_id)
            if not order_result['success']:
                continue
            
            order_data = order_result['data']
            if order_data['merchant_id'] != merchant_id:
                continue
            
            order_created_at = datetime.fromisoformat(order_data['created_at'])
            if order_created_at < start_date or order_created_at > end_date:
                continue
            
            if order_data['status'] != OrderStatus.DELIVERED.value:
                continue
            
            for dish_id, quantity in dishes.items():
                dish_result = self._dish_service.get_dish(dish_id)
                if dish_result['success']:
                    dish_data = dish_result['data']
                    price = Decimal(str(dish_data['price']))
                    revenue = price * quantity
                    
                    dish_sales[dish_id]['quantity'] += quantity
                    dish_sales[dish_id]['revenue'] += revenue
                    dish_sales[dish_id]['name'] = dish_data['name']
                    dish_sales[dish_id]['category'] = dish_data['category']
        
        ranking = sorted(
            dish_sales.values(),
            key=lambda x: x['quantity'],
            reverse=True
        )[:top_n]
        
        total_quantity = sum(item['quantity'] for item in ranking)
        
        for item in ranking:
            item['revenue'] = float(item['revenue'])
            item['proportion'] = round(item['quantity'] / total_quantity * 100, 2) if total_quantity > 0 else 0
        
        return {
            'success': True,
            'data': {
                'ranking': ranking,
                'total_quantity': total_quantity
            }
        }
    
    def get_category_analysis(
        self,
        merchant_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        if not self._order_service or not self._dish_service:
            return {
                'success': False,
                'message': '服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        category_stats = defaultdict(lambda: {'quantity': 0, 'revenue': Decimal('0'), 'orders': 0})
        
        for order_id, dishes in self._order_dish_stats.items():
            order_result = self._order_service.get_order(order_id)
            if not order_result['success']:
                continue
            
            order_data = order_result['data']
            if order_data['merchant_id'] != merchant_id:
                continue
            
            order_created_at = datetime.fromisoformat(order_data['created_at'])
            if order_created_at < start_date or order_created_at > end_date:
                continue
            
            if order_data['status'] != OrderStatus.DELIVERED.value:
                continue
            
            for dish_id, quantity in dishes.items():
                dish_result = self._dish_service.get_dish(dish_id)
                if dish_result['success']:
                    dish_data = dish_result['data']
                    category = dish_data['category']
                    price = Decimal(str(dish_data['price']))
                    revenue = price * quantity
                    
                    category_stats[category]['quantity'] += quantity
                    category_stats[category]['revenue'] += revenue
                    category_stats[category]['orders'] += 1
        
        total_quantity = sum(stat['quantity'] for stat in category_stats.values())
        total_revenue = sum(stat['revenue'] for stat in category_stats.values())
        
        category_list = []
        for category, stat in category_stats.items():
            category_list.append({
                'category': category,
                'quantity': stat['quantity'],
                'revenue': float(stat['revenue']),
                'orders': stat['orders'],
                'quantity_proportion': round(stat['quantity'] / total_quantity * 100, 2) if total_quantity > 0 else 0,
                'revenue_proportion': round(float(stat['revenue']) / float(total_revenue) * 100, 2) if total_revenue > Decimal('0') else 0
            })
        
        category_list.sort(key=lambda x: x['revenue'], reverse=True)
        
        return {
            'success': True,
            'data': {
                'categories': category_list,
                'total_quantity': total_quantity,
                'total_revenue': float(total_revenue)
            }
        }
    
    def get_hourly_distribution(
        self,
        merchant_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        if not self._order_service:
            return {
                'success': False,
                'message': '服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        hourly_stats = defaultdict(lambda: {'orders': 0, 'revenue': Decimal('0')})
        
        order_ids = []
        if self._merchant_order_service:
            order_ids = self._merchant_order_service._merchant_orders.get(merchant_id, [])
        
        for order_id in order_ids:
            order_result = self._order_service.get_order(order_id)
            if not order_result['success']:
                continue
            
            order_data = order_result['data']
            order_created_at = datetime.fromisoformat(order_data['created_at'])
            
            if order_created_at < start_date or order_created_at > end_date:
                continue
            
            if order_data['status'] != OrderStatus.DELIVERED.value:
                continue
            
            hour = order_created_at.hour
            hourly_stats[hour]['orders'] += 1
            hourly_stats[hour]['revenue'] += Decimal(str(order_data['actual_amount']))
        
        hourly_distribution = []
        for hour in range(24):
            stat = hourly_stats.get(hour, {'orders': 0, 'revenue': Decimal('0')})
            hourly_distribution.append({
                'hour': hour,
                'orders': stat['orders'],
                'revenue': float(stat['revenue'])
            })
        
        peak_hours = sorted(
            [(h, s['orders']) for h, s in hourly_stats.items()],
            key=lambda x: x[1],
            reverse=True
        )[:3]
        
        return {
            'success': True,
            'data': {
                'hourly_distribution': hourly_distribution,
                'peak_hours': [{'hour': h, 'orders': o} for h, o in peak_hours]
            }
        }
    
    def get_comparison_report(
        self,
        merchant_id: str,
        current_start: datetime,
        current_end: datetime,
        previous_start: datetime,
        previous_end: datetime
    ) -> Dict[str, Any]:
        current_result = self.get_sales_overview(merchant_id, current_start, current_end)
        previous_result = self.get_sales_overview(merchant_id, previous_start, previous_end)
        
        if not current_result['success'] or not previous_result['success']:
            return {
                'success': False,
                'message': '获取数据失败',
                'code': 'DATA_FETCH_FAILED'
            }
        
        current = current_result['data']
        previous = previous_result['data']
        
        def calculate_growth(current_val, previous_val):
            if previous_val == 0:
                return 100.0 if current_val > 0 else 0.0
            return round((current_val - previous_val) / previous_val * 100, 2)
        
        comparison = {
            'revenue': {
                'current': current['total_revenue'],
                'previous': previous['total_revenue'],
                'growth_rate': calculate_growth(current['total_revenue'], previous['total_revenue'])
            },
            'orders': {
                'current': current['total_orders'],
                'previous': previous['total_orders'],
                'growth_rate': calculate_growth(current['total_orders'], previous['total_orders'])
            },
            'avg_order_value': {
                'current': current['avg_order_value'],
                'previous': previous['avg_order_value'],
                'growth_rate': calculate_growth(current['avg_order_value'], previous['avg_order_value'])
            },
            'completion_rate': {
                'current': current['completion_rate'],
                'previous': previous['completion_rate'],
                'growth_rate': calculate_growth(current['completion_rate'], previous['completion_rate'])
            }
        }
        
        return {
            'success': True,
            'data': {
                'current_period': {
                    'start': current_start.isoformat(),
                    'end': current_end.isoformat()
                },
                'previous_period': {
                    'start': previous_start.isoformat(),
                    'end': previous_end.isoformat()
                },
                'comparison': comparison
            }
        }
    
    def get_dashboard_overview(self, merchant_id: str) -> Dict[str, Any]:
        today = datetime.now()
        today_start = datetime(today.year, today.month, today.day)
        today_end = today_start + timedelta(days=1) - timedelta(seconds=1)
        
        yesterday_start = today_start - timedelta(days=1)
        yesterday_end = today_start - timedelta(seconds=1)
        
        this_month_start = datetime(today.year, today.month, 1)
        this_month_end = today
        
        today_stats = self.get_sales_overview(merchant_id, today_start, today_end)
        yesterday_stats = self.get_sales_overview(merchant_id, yesterday_start, yesterday_end)
        month_stats = self.get_sales_overview(merchant_id, this_month_start, this_month_end)
        
        hourly_dist = self.get_hourly_distribution(merchant_id, today_start - timedelta(days=6), today_end)
        
        return {
            'success': True,
            'data': {
                'today': {
                    'revenue': today_stats['data']['total_revenue'] if today_stats['success'] else 0,
                    'orders': today_stats['data']['total_orders'] if today_stats['success'] else 0,
                    'avg_order_value': today_stats['data']['avg_order_value'] if today_stats['success'] else 0
                },
                'yesterday': {
                    'revenue': yesterday_stats['data']['total_revenue'] if yesterday_stats['success'] else 0,
                    'orders': yesterday_stats['data']['total_orders'] if yesterday_stats['success'] else 0
                },
                'this_month': {
                    'revenue': month_stats['data']['total_revenue'] if month_stats['success'] else 0,
                    'orders': month_stats['data']['total_orders'] if month_stats['success'] else 0,
                    'completion_rate': month_stats['data']['completion_rate'] if month_stats['success'] else 0
                },
                'hourly_distribution': hourly_dist['data']['hourly_distribution'] if hourly_dist['success'] else [],
                'peak_hours': hourly_dist['data']['peak_hours'] if hourly_dist['success'] else []
            }
        }
