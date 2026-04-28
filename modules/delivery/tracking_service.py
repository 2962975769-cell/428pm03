"""
配送端 - 实时定位与轨迹跟踪服务模块
实现配送员位置追踪、轨迹记录、ETA计算等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from collections import defaultdict
import math

from models import DeliveryTask, DeliveryPerson, DeliveryStatus

class LocationPoint:
    def __init__(
        self,
        delivery_id: str,
        longitude: float,
        latitude: float,
        timestamp: datetime = None,
        accuracy: float = 10.0,
        speed: float = 0.0,
        bearing: float = 0.0
    ):
        self.delivery_id = delivery_id
        self.longitude = longitude
        self.latitude = latitude
        self.timestamp = timestamp or datetime.now()
        self.accuracy = accuracy
        self.speed = speed
        self.bearing = bearing

class TrackingService:
    def __init__(self, dispatch_service: Any = None):
        self._dispatch_service = dispatch_service
        self._location_history: Dict[str, List[LocationPoint]] = defaultdict(list)
        self._current_locations: Dict[str, LocationPoint] = {}
        self._task_tracks: Dict[str, List[LocationPoint]] = defaultdict(list)
        self._eta_cache: Dict[str, Dict[str, Any]] = {}
    
    def link_dispatch_service(self, dispatch_service: Any):
        self._dispatch_service = dispatch_service
    
    def update_location(
        self,
        delivery_id: str,
        longitude: float,
        latitude: float,
        accuracy: float = 10.0,
        speed: float = 0.0,
        bearing: float = 0.0
    ) -> Dict[str, Any]:
        point = LocationPoint(
            delivery_id=delivery_id,
            longitude=longitude,
            latitude=latitude,
            accuracy=accuracy,
            speed=speed,
            bearing=bearing
        )
        
        self._current_locations[delivery_id] = point
        
        if delivery_id not in self._location_history:
            self._location_history[delivery_id] = []
        self._location_history[delivery_id].append(point)
        
        max_history = 1000
        if len(self._location_history[delivery_id]) > max_history:
            self._location_history[delivery_id] = self._location_history[delivery_id][-max_history:]
        
        self._update_task_tracks(delivery_id, point)
        
        return {
            'success': True,
            'message': '位置更新成功',
            'data': {
                'delivery_id': delivery_id,
                'longitude': longitude,
                'latitude': latitude,
                'timestamp': point.timestamp.isoformat()
            }
        }
    
    def _update_task_tracks(self, delivery_id: str, point: LocationPoint):
        if not self._dispatch_service:
            return
        
        person_tasks = self._dispatch_service._person_tasks.get(delivery_id, [])
        
        for task_id in person_tasks:
            task = self._dispatch_service._delivery_tasks.get(task_id)
            if task and task.status in ['assigned', 'picked_up']:
                if task_id not in self._task_tracks:
                    self._task_tracks[task_id] = []
                self._task_tracks[task_id].append(point)
                
                max_track_points = 500
                if len(self._task_tracks[task_id]) > max_track_points:
                    self._task_tracks[task_id] = self._task_tracks[task_id][-max_track_points:]
                
                self._update_eta(task_id)
    
    def get_current_location(self, delivery_id: str) -> Dict[str, Any]:
        point = self._current_locations.get(delivery_id)
        if not point:
            return {
                'success': False,
                'message': '暂无位置信息',
                'code': 'NO_LOCATION_DATA'
            }
        
        return {
            'success': True,
            'data': {
                'delivery_id': delivery_id,
                'longitude': point.longitude,
                'latitude': point.latitude,
                'timestamp': point.timestamp.isoformat(),
                'accuracy': point.accuracy,
                'speed': point.speed,
                'bearing': point.bearing
            }
        }
    
    def get_location_history(
        self,
        delivery_id: str,
        start_time: datetime = None,
        end_time: datetime = None,
        max_points: int = 100
    ) -> Dict[str, Any]:
        history = self._location_history.get(delivery_id, [])
        
        if not history:
            return {
                'success': True,
                'data': []
            }
        
        filtered = history
        if start_time:
            filtered = [p for p in filtered if p.timestamp >= start_time]
        if end_time:
            filtered = [p for p in filtered if p.timestamp <= end_time]
        
        if len(filtered) > max_points:
            step = len(filtered) // max_points
            filtered = filtered[::step]
        
        return {
            'success': True,
            'data': [
                {
                    'longitude': p.longitude,
                    'latitude': p.latitude,
                    'timestamp': p.timestamp.isoformat(),
                    'speed': p.speed,
                    'bearing': p.bearing
                }
                for p in filtered
            ]
        }
    
    def get_task_track(self, task_id: str) -> Dict[str, Any]:
        track = self._task_tracks.get(task_id, [])
        
        if not track:
            return {
                'success': True,
                'data': {
                    'task_id': task_id,
                    'track': [],
                    'eta': None
                }
            }
        
        simplified_track = self._simplify_track(track)
        eta_info = self._eta_cache.get(task_id)
        
        return {
            'success': True,
            'data': {
                'task_id': task_id,
                'track': [
                    {
                        'longitude': p.longitude,
                        'latitude': p.latitude,
                        'timestamp': p.timestamp.isoformat()
                    }
                    for p in simplified_track
                ],
                'eta': eta_info,
                'total_points': len(track),
                'simplified_points': len(simplified_track)
            }
        }
    
    def _simplify_track(
        self,
        track: List[LocationPoint],
        tolerance: float = 0.0001
    ) -> List[LocationPoint]:
        if len(track) <= 2:
            return track
        
        def perpendicular_distance(
            point: LocationPoint,
            line_start: LocationPoint,
            line_end: LocationPoint
        ) -> float:
            if line_start.longitude == line_end.longitude and line_start.latitude == line_end.latitude:
                return math.sqrt(
                    (point.longitude - line_start.longitude) ** 2 +
                    (point.latitude - line_start.latitude) ** 2
                )
            
            x0, y0 = point.longitude, point.latitude
            x1, y1 = line_start.longitude, line_start.latitude
            x2, y2 = line_end.longitude, line_end.latitude
            
            numerator = abs((y2 - y1) * x0 - (x2 - x1) * y0 + x2 * y1 - y2 * x1)
            denominator = math.sqrt((y2 - y1) ** 2 + (x2 - x1) ** 2)
            
            return numerator / denominator if denominator > 0 else 0
        
        def douglas_peucker(points: List[LocationPoint], eps: float) -> List[LocationPoint]:
            if len(points) <= 2:
                return points
            
            max_dist = 0.0
            index = 0
            
            for i in range(1, len(points) - 1):
                dist = perpendicular_distance(points[i], points[0], points[-1])
                if dist > max_dist:
                    max_dist = dist
                    index = i
            
            if max_dist > eps:
                results1 = douglas_peucker(points[:index + 1], eps)
                results2 = douglas_peucker(points[index:], eps)
                return results1[:-1] + results2
            else:
                return [points[0], points[-1]]
        
        return douglas_peucker(track, tolerance)
    
    def _update_eta(self, task_id: str):
        if not self._dispatch_service:
            return
        
        task = self._dispatch_service._delivery_tasks.get(task_id)
        if not task:
            return
        
        delivery_id = task.delivery_person_id
        current_location = self._current_locations.get(delivery_id)
        
        if not current_location:
            return
        
        if task.status == 'assigned':
            target_lat = task.merchant_latitude
            target_lng = task.merchant_longitude
        elif task.status == 'picked_up':
            target_lat = task.customer_latitude
            target_lng = task.customer_longitude
        else:
            return
        
        distance = self._calculate_distance(
            current_location.latitude, current_location.longitude,
            target_lat, target_lng
        )
        
        avg_speed = self._calculate_average_speed(delivery_id)
        if avg_speed <= 0:
            avg_speed = 5.0
        
        eta_seconds = int((distance * 1000) / avg_speed)
        
        self._eta_cache[task_id] = {
            'distance_km': round(distance, 2),
            'eta_seconds': eta_seconds,
            'eta_minutes': round(eta_seconds / 60),
            'avg_speed_mps': round(avg_speed, 2),
            'calculated_at': datetime.now().isoformat(),
            'target_type': 'merchant' if task.status == 'assigned' else 'customer'
        }
    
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
    
    def _calculate_average_speed(self, delivery_id: str, recent_minutes: int = 5) -> float:
        history = self._location_history.get(delivery_id, [])
        if not history or len(history) < 2:
            return 0.0
        
        cutoff_time = datetime.now() - timedelta(minutes=recent_minutes)
        recent_points = [p for p in history if p.timestamp >= cutoff_time]
        
        if len(recent_points) < 2:
            recent_points = history[-min(10, len(history)):]
        
        if len(recent_points) < 2:
            return 0.0
        
        total_distance = 0.0
        total_time = 0.0
        
        for i in range(1, len(recent_points)):
            prev = recent_points[i - 1]
            curr = recent_points[i]
            
            distance = self._calculate_distance(
                prev.latitude, prev.longitude,
                curr.latitude, curr.longitude
            ) * 1000
            
            time_diff = (curr.timestamp - prev.timestamp).total_seconds()
            
            if time_diff > 0 and time_diff < 300:
                total_distance += distance
                total_time += time_diff
        
        if total_time > 0:
            return total_distance / total_time
        
        return 0.0
    
    def get_eta(self, task_id: str) -> Dict[str, Any]:
        eta_info = self._eta_cache.get(task_id)
        
        if not eta_info:
            return {
                'success': False,
                'message': '暂无ETA信息',
                'code': 'NO_ETA_DATA'
            }
        
        return {
            'success': True,
            'data': eta_info
        }
    
    def get_delivery_persons_locations(
        self,
        status_filter: DeliveryStatus = None
    ) -> Dict[str, Any]:
        if not self._dispatch_service:
            return {
                'success': False,
                'message': '派单服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        locations = []
        
        for delivery_id, person in self._dispatch_service._delivery_persons.items():
            if status_filter and person.status != status_filter:
                continue
            
            location = self._current_locations.get(delivery_id)
            
            locations.append({
                'delivery_id': delivery_id,
                'name': person.name,
                'phone': person.phone,
                'status': person.status.value,
                'rating': person.rating,
                'completed_orders': person.completed_orders,
                'location': {
                    'longitude': location.longitude,
                    'latitude': location.latitude,
                    'timestamp': location.timestamp.isoformat()
                } if location else None
            })
        
        return {
            'success': True,
            'data': locations
        }
    
    def get_order_tracking_info(self, order_id: str) -> Dict[str, Any]:
        if not self._dispatch_service:
            return {
                'success': False,
                'message': '派单服务未初始化',
                'code': 'SERVICE_NOT_INITIALIZED'
            }
        
        task_id = self._dispatch_service._order_task_map.get(order_id)
        if not task_id:
            return {
                'success': False,
                'message': '该订单暂无配送信息',
                'code': 'NO_DELIVERY_TASK'
            }
        
        task = self._dispatch_service._delivery_tasks.get(task_id)
        if not task:
            return {
                'success': False,
                'message': '配送任务不存在',
                'code': 'TASK_NOT_FOUND'
            }
        
        delivery_person = self._dispatch_service._delivery_persons.get(task.delivery_person_id)
        current_location = self._current_locations.get(task.delivery_person_id)
        eta_info = self._eta_cache.get(task_id)
        
        status_messages = {
            'assigned': '骑手正在前往商家取餐',
            'picked_up': '骑手正在配送中',
            'delivered': '订单已送达'
        }
        
        return {
            'success': True,
            'data': {
                'order_id': order_id,
                'task_id': task_id,
                'status': task.status,
                'status_display': status_messages.get(task.status, '未知状态'),
                'delivery_person': {
                    'id': delivery_person.id,
                    'name': delivery_person.name,
                    'phone': delivery_person.phone,
                    'rating': delivery_person.rating,
                    'vehicle_type': delivery_person.vehicle_type
                } if delivery_person else None,
                'current_location': {
                    'longitude': current_location.longitude,
                    'latitude': current_location.latitude,
                    'timestamp': current_location.timestamp.isoformat()
                } if current_location else None,
                'eta': eta_info,
                'merchant_location': {
                    'longitude': task.merchant_longitude,
                    'latitude': task.merchant_latitude
                },
                'customer_location': {
                    'longitude': task.customer_longitude,
                    'latitude': task.customer_latitude
                },
                'timeline': self._generate_timeline(task)
            }
        }
    
    def _generate_timeline(self, task: DeliveryTask) -> List[Dict[str, Any]]:
        timeline = []
        
        timeline.append({
            'status': 'assigned',
            'status_display': '骑手已接单',
            'time': task.assigned_time.isoformat() if task.assigned_time else None,
            'description': '骑手正在前往商家'
        })
        
        if task.picked_up_time:
            timeline.append({
                'status': 'picked_up',
                'status_display': '已取餐',
                'time': task.picked_up_time.isoformat(),
                'description': '骑手已取餐，正在配送'
            })
        
        if task.delivered_time:
            timeline.append({
                'status': 'delivered',
                'status_display': '已送达',
                'time': task.delivered_time.isoformat(),
                'description': '订单已送达'
            })
        
        return timeline
