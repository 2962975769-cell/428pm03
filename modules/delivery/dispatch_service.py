"""
配送端 - 智能派单服务模块
实现订单分配、骑手匹配、派单优化等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from decimal import Decimal
import math

from models import (
    DeliveryPerson, DeliveryStatus, DeliveryTask,
    Order, OrderStatus, generate_id
)

class DispatchService:
    def __init__(self, order_service: Any = None):
        self._order_service = order_service
        self._delivery_persons: Dict[str, DeliveryPerson] = {}
        self._delivery_tasks: Dict[str, DeliveryTask] = {}
        self._order_task_map: Dict[str, str] = {}
        self._person_tasks: Dict[str, List[str]] = {}
        self._pending_orders: List[str] = []
    
    def link_order_service(self, order_service: Any):
        self._order_service = order_service
    
    def register_delivery_person(
        self,
        user_id: str,
        name: str,
        phone: str,
        id_card: str,
        vehicle_type: str,
        vehicle_no: str
    ) -> Dict[str, Any]:
        delivery_id = generate_id()
        
        delivery_person = DeliveryPerson(
            id=delivery_id,
            user_id=user_id,
            name=name,
            phone=phone,
            id_card=id_card,
            vehicle_type=vehicle_type,
            vehicle_no=vehicle_no,
            status=DeliveryStatus.OFFLINE,
            created_at=datetime.now()
        )
        
        self._delivery_persons[delivery_id] = delivery_person
        self._person_tasks[delivery_id] = []
        
        return {
            'success': True,
            'message': '注册成功',
            'data': self._person_to_dict(delivery_person)
        }
    
    def update_delivery_person_status(
        self,
        delivery_id: str,
        status: DeliveryStatus,
        longitude: Optional[float] = None,
        latitude: Optional[float] = None
    ) -> Dict[str, Any]:
        person = self._delivery_persons.get(delivery_id)
        if not person:
            return {
                'success': False,
                'message': '配送员不存在',
                'code': 'PERSON_NOT_FOUND'
            }
        
        person.status = status
        
        if longitude is not None:
            person.current_longitude = longitude
        if latitude is not None:
            person.current_latitude = latitude
        
        return {
            'success': True,
            'message': '状态更新成功',
            'data': self._person_to_dict(person)
        }
    
    def update_location(
        self,
        delivery_id: str,
        longitude: float,
        latitude: float
    ) -> Dict[str, Any]:
        person = self._delivery_persons.get(delivery_id)
        if not person:
            return {
                'success': False,
                'message': '配送员不存在',
                'code': 'PERSON_NOT_FOUND'
            }
        
        person.current_longitude = longitude
        person.current_latitude = latitude
        
        return {
            'success': True,
            'message': '位置更新成功'
        }
    
    def add_pending_order(self, order_id: str) -> Dict[str, Any]:
        if order_id in self._pending_orders:
            return {
                'success': False,
                'message': '订单已在待派单队列中',
                'code': 'ALREADY_PENDING'
            }
        
        self._pending_orders.append(order_id)
        
        return {
            'success': True,
            'message': '订单已加入待派单队列'
        }
    
    def dispatch_pending_orders(self) -> Dict[str, Any]:
        dispatched_count = 0
        failed_count = 0
        
        pending_orders_copy = self._pending_orders.copy()
        
        for order_id in pending_orders_copy:
            result = self._dispatch_single_order(order_id)
            if result['success']:
                self._pending_orders.remove(order_id)
                dispatched_count += 1
            else:
                failed_count += 1
        
        return {
            'success': True,
            'data': {
                'dispatched_count': dispatched_count,
                'failed_count': failed_count,
                'remaining_pending': len(self._pending_orders)
            }
        }
    
    def _dispatch_single_order(self, order_id: str) -> Dict[str, Any]:
        if not self._order_service:
            return {
                'success': False,
                'message': '订单服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        if order_id in self._order_task_map:
            return {
                'success': False,
                'message': '订单已派单',
                'code': 'ALREADY_DISPATCHED'
            }
        
        order_result = self._order_service.get_order(order_id)
        if not order_result['success']:
            return order_result
        
        order_data = order_result['data']
        
        if order_data['status'] != OrderStatus.READY_FOR_PICKUP.value:
            return {
                'success': False,
                'message': '订单状态不适合派单',
                'code': 'INVALID_ORDER_STATUS'
            }
        
        available_persons = self._get_available_persons()
        if not available_persons:
            return {
                'success': False,
                'message': '没有可用的配送员',
                'code': 'NO_AVAILABLE_PERSON'
            }
        
        best_person = self._select_best_person(order_data, available_persons)
        if not best_person:
            return {
                'success': False,
                'message': '无法找到合适的配送员',
                'code': 'NO_SUITABLE_PERSON'
            }
        
        task_id = self._create_delivery_task(order_data, best_person)
        
        return {
            'success': True,
            'data': {
                'task_id': task_id,
                'delivery_person_id': best_person.id,
                'order_id': order_id
            }
        }
    
    def _get_available_persons(self) -> List[DeliveryPerson]:
        available = []
        for person in self._delivery_persons.values():
            if person.status == DeliveryStatus.AVAILABLE:
                available.append(person)
            elif person.status == DeliveryStatus.BUSY:
                current_tasks = self._person_tasks.get(person.id, [])
                active_tasks = [
                    task_id for task_id in current_tasks
                    if self._delivery_tasks.get(task_id) and 
                    self._delivery_tasks[task_id].status in ['assigned', 'picked_up']
                ]
                if len(active_tasks) < 3:
                    available.append(person)
        return available
    
    def _select_best_person(
        self,
        order_data: Dict[str, Any],
        candidates: List[DeliveryPerson]
    ) -> Optional[DeliveryPerson]:
        if not candidates:
            return None
        
        merchant_lat = order_data.get('merchant_latitude', 39.9)
        merchant_lng = order_data.get('merchant_longitude', 116.4)
        
        scored_candidates = []
        for person in candidates:
            score = self._calculate_person_score(person, merchant_lat, merchant_lng)
            scored_candidates.append((person, score))
        
        scored_candidates.sort(key=lambda x: x[1], reverse=True)
        
        return scored_candidates[0][0] if scored_candidates else None
    
    def _calculate_person_score(
        self,
        person: DeliveryPerson,
        merchant_lat: float,
        merchant_lng: float
    ) -> float:
        score = 0.0
        
        if person.status == DeliveryStatus.AVAILABLE:
            score += 50
        elif person.status == DeliveryStatus.BUSY:
            score += 20
        
        score += person.rating * 10
        
        if person.current_latitude and person.current_longitude:
            distance = self._calculate_distance(
                person.current_latitude, person.current_longitude,
                merchant_lat, merchant_lng
            )
            
            distance_score = max(0, 30 - distance * 5)
            score += distance_score
        
        score += min(person.completed_orders * 0.01, 10)
        
        return score
    
    def _calculate_distance(
        self,
        lat1: float,
        lng1: float,
        lat2: float,
        lng2: float
    ) -> float:
        R = 6371.0
        
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        lat_diff = math.radians(lat2 - lat1)
        lng_diff = math.radians(lng2 - lng1)
        
        a = math.sin(lat_diff / 2) ** 2 + \
            math.cos(lat1_rad) * math.cos(lat2_rad) * \
            math.sin(lng_diff / 2) ** 2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        return R * c
    
    def _create_delivery_task(
        self,
        order_data: Dict[str, Any],
        delivery_person: DeliveryPerson
    ) -> str:
        task_id = generate_id()
        
        merchant_lat = order_data.get('merchant_latitude', 39.9)
        merchant_lng = order_data.get('merchant_longitude', 116.4)
        customer_lat = order_data.get('customer_latitude', 39.91)
        customer_lng = order_data.get('customer_longitude', 116.41)
        
        estimated_distance = self._calculate_distance(
            merchant_lat, merchant_lng,
            customer_lat, customer_lng
        )
        
        estimated_duration = int(estimated_distance * 10 + 15)
        
        task = DeliveryTask(
            id=task_id,
            order_id=order_data['id'],
            delivery_person_id=delivery_person.id,
            merchant_longitude=merchant_lng,
            merchant_latitude=merchant_lat,
            customer_longitude=customer_lng,
            customer_latitude=customer_lat,
            status='assigned',
            assigned_time=datetime.now(),
            estimated_distance=estimated_distance,
            estimated_duration=estimated_duration
        )
        
        self._delivery_tasks[task_id] = task
        self._order_task_map[order_data['id']] = task_id
        
        if delivery_person.id not in self._person_tasks:
            self._person_tasks[delivery_person.id] = []
        self._person_tasks[delivery_person.id].append(task_id)
        
        delivery_person.status = DeliveryStatus.BUSY
        
        return task_id
    
    def pickup_order(self, task_id: str, delivery_id: str) -> Dict[str, Any]:
        task = self._delivery_tasks.get(task_id)
        if not task:
            return {
                'success': False,
                'message': '配送任务不存在',
                'code': 'TASK_NOT_FOUND'
            }
        
        if task.delivery_person_id != delivery_id:
            return {
                'success': False,
                'message': '无权限操作此任务',
                'code': 'PERMISSION_DENIED'
            }
        
        if task.status != 'assigned':
            return {
                'success': False,
                'message': '任务状态不允许取餐',
                'code': 'INVALID_STATUS'
            }
        
        task.status = 'picked_up'
        task.picked_up_time = datetime.now()
        
        if self._order_service:
            self._order_service.update_order_status(
                task.order_id,
                OrderStatus.PICKED_UP,
                delivery_id,
                'delivery'
            )
        
        return {
            'success': True,
            'message': '取餐成功',
            'data': self._task_to_dict(task)
        }
    
    def complete_delivery(self, task_id: str, delivery_id: str) -> Dict[str, Any]:
        task = self._delivery_tasks.get(task_id)
        if not task:
            return {
                'success': False,
                'message': '配送任务不存在',
                'code': 'TASK_NOT_FOUND'
            }
        
        if task.delivery_person_id != delivery_id:
            return {
                'success': False,
                'message': '无权限操作此任务',
                'code': 'PERMISSION_DENIED'
            }
        
        if task.status != 'picked_up':
            return {
                'success': False,
                'message': '任务状态不允许完成',
                'code': 'INVALID_STATUS'
            }
        
        task.status = 'delivered'
        task.delivered_time = datetime.now()
        
        if self._order_service:
            self._order_service.update_order_status(
                task.order_id,
                OrderStatus.DELIVERING,
                delivery_id,
                'delivery'
            )
        
        person = self._delivery_persons.get(delivery_id)
        if person:
            person.completed_orders += 1
            
            active_tasks = [
                t_id for t_id in self._person_tasks.get(delivery_id, [])
                if self._delivery_tasks.get(t_id) and 
                self._delivery_tasks[t_id].status in ['assigned', 'picked_up']
            ]
            if not active_tasks:
                person.status = DeliveryStatus.AVAILABLE
        
        return {
            'success': True,
            'message': '配送完成',
            'data': self._task_to_dict(task)
        }
    
    def get_person_tasks(
        self,
        delivery_id: str,
        status: Optional[str] = None
    ) -> Dict[str, Any]:
        task_ids = self._person_tasks.get(delivery_id, [])
        
        tasks = []
        for task_id in task_ids:
            task = self._delivery_tasks.get(task_id)
            if task:
                if status is None or task.status == status:
                    tasks.append(self._task_to_dict(task))
        
        tasks.sort(key=lambda x: x['assigned_time'], reverse=True)
        
        return {
            'success': True,
            'data': tasks
        }
    
    def get_task_detail(self, task_id: str) -> Dict[str, Any]:
        task = self._delivery_tasks.get(task_id)
        if not task:
            return {
                'success': False,
                'message': '配送任务不存在',
                'code': 'TASK_NOT_FOUND'
            }
        
        return {
            'success': True,
            'data': self._task_to_dict(task)
        }
    
    def get_delivery_person_info(self, delivery_id: str) -> Dict[str, Any]:
        person = self._delivery_persons.get(delivery_id)
        if not person:
            return {
                'success': False,
                'message': '配送员不存在',
                'code': 'PERSON_NOT_FOUND'
            }
        
        return {
            'success': True,
            'data': self._person_to_dict(person)
        }
    
    def _person_to_dict(self, person: DeliveryPerson) -> Dict[str, Any]:
        return {
            'id': person.id,
            'user_id': person.user_id,
            'name': person.name,
            'phone': person.phone,
            'vehicle_type': person.vehicle_type,
            'vehicle_no': person.vehicle_no,
            'status': person.status.value,
            'current_longitude': person.current_longitude,
            'current_latitude': person.current_latitude,
            'rating': person.rating,
            'completed_orders': person.completed_orders,
            'total_income': float(person.total_income),
            'created_at': person.created_at.isoformat()
        }
    
    def _task_to_dict(self, task: DeliveryTask) -> Dict[str, Any]:
        return {
            'id': task.id,
            'order_id': task.order_id,
            'delivery_person_id': task.delivery_person_id,
            'merchant_longitude': task.merchant_longitude,
            'merchant_latitude': task.merchant_latitude,
            'customer_longitude': task.customer_longitude,
            'customer_latitude': task.customer_latitude,
            'status': task.status,
            'assigned_time': task.assigned_time.isoformat(),
            'picked_up_time': task.picked_up_time.isoformat() if task.picked_up_time else None,
            'delivered_time': task.delivered_time.isoformat() if task.delivered_time else None,
            'estimated_distance': task.estimated_distance,
            'estimated_duration': task.estimated_duration
        }
