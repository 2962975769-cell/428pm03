"""
商家端 - 菜品管理服务模块
实现菜品的增删改查、分类管理、上下架等功能
"""

from datetime import datetime
from typing import Dict, Any, Optional, List
from decimal import Decimal

from models import Dish, generate_id

class DishService:
    def __init__(self):
        self._dishes: Dict[str, Dish] = {}
        self._merchant_dishes: Dict[str, List[str]] = {}
        self._category_dishes: Dict[str, Dict[str, List[str]]] = {}
    
    def create_dish(
        self,
        merchant_id: str,
        name: str,
        description: str,
        price: Decimal,
        category: str,
        original_price: Optional[Decimal] = None,
        image: Optional[str] = None,
        stock: int = -1,
        is_available: bool = True,
        is_recommended: bool = False,
        tags: Optional[List[str]] = None,
        specifications: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        if not name or len(name.strip()) == 0:
            return {
                'success': False,
                'message': '菜品名称不能为空',
                'code': 'NAME_REQUIRED'
            }
        
        if price <= Decimal('0'):
            return {
                'success': False,
                'message': '菜品价格必须大于0',
                'code': 'INVALID_PRICE'
            }
        
        dish_id = generate_id()
        
        dish = Dish(
            id=dish_id,
            merchant_id=merchant_id,
            name=name,
            description=description,
            price=price,
            original_price=original_price,
            image=image,
            category=category,
            rating=5.0,
            review_count=0,
            sales_count=0,
            is_available=is_available,
            is_recommended=is_recommended,
            stock=stock,
            tags=tags or [],
            specifications=specifications or [],
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        self._dishes[dish_id] = dish
        
        if merchant_id not in self._merchant_dishes:
            self._merchant_dishes[merchant_id] = []
        self._merchant_dishes[merchant_id].append(dish_id)
        
        if merchant_id not in self._category_dishes:
            self._category_dishes[merchant_id] = {}
        if category not in self._category_dishes[merchant_id]:
            self._category_dishes[merchant_id][category] = []
        self._category_dishes[merchant_id][category].append(dish_id)
        
        return {
            'success': True,
            'message': '菜品创建成功',
            'data': self._dish_to_dict(dish)
        }
    
    def get_dish(self, dish_id: str) -> Dict[str, Any]:
        dish = self._dishes.get(dish_id)
        if not dish:
            return {
                'success': False,
                'message': '菜品不存在',
                'code': 'DISH_NOT_FOUND'
            }
        
        return {
            'success': True,
            'data': self._dish_to_dict(dish)
        }
    
    def get_merchant_dishes(
        self,
        merchant_id: str,
        category: Optional[str] = None,
        is_available: Optional[bool] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        if category:
            dish_ids = self._category_dishes.get(merchant_id, {}).get(category, [])
        else:
            dish_ids = self._merchant_dishes.get(merchant_id, [])
        
        dishes = []
        for dish_id in dish_ids:
            dish = self._dishes.get(dish_id)
            if dish:
                if is_available is not None and dish.is_available != is_available:
                    continue
                dishes.append(dish)
        
        dishes.sort(key=lambda x: x.created_at, reverse=True)
        
        total = len(dishes)
        start = (page - 1) * page_size
        end = start + page_size
        paginated_dishes = dishes[start:end]
        
        categories = self._get_merchant_categories(merchant_id)
        
        return {
            'success': True,
            'data': {
                'dishes': [self._dish_to_dict(d) for d in paginated_dishes],
                'categories': categories,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def update_dish(
        self,
        dish_id: str,
        merchant_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        price: Optional[Decimal] = None,
        original_price: Optional[Decimal] = None,
        image: Optional[str] = None,
        category: Optional[str] = None,
        stock: Optional[int] = None,
        is_available: Optional[bool] = None,
        is_recommended: Optional[bool] = None,
        tags: Optional[List[str]] = None,
        specifications: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        dish = self._dishes.get(dish_id)
        if not dish:
            return {
                'success': False,
                'message': '菜品不存在',
                'code': 'DISH_NOT_FOUND'
            }
        
        if dish.merchant_id != merchant_id:
            return {
                'success': False,
                'message': '无权限修改此菜品',
                'code': 'PERMISSION_DENIED'
            }
        
        if category is not None and category != dish.category:
            old_category = dish.category
            if old_category in self._category_dishes.get(merchant_id, {}):
                if dish_id in self._category_dishes[merchant_id][old_category]:
                    self._category_dishes[merchant_id][old_category].remove(dish_id)
            
            if merchant_id not in self._category_dishes:
                self._category_dishes[merchant_id] = {}
            if category not in self._category_dishes[merchant_id]:
                self._category_dishes[merchant_id][category] = []
            self._category_dishes[merchant_id][category].append(dish_id)
            
            dish.category = category
        
        if name is not None:
            dish.name = name
        if description is not None:
            dish.description = description
        if price is not None:
            dish.price = price
        if original_price is not None:
            dish.original_price = original_price
        if image is not None:
            dish.image = image
        if stock is not None:
            dish.stock = stock
        if is_available is not None:
            dish.is_available = is_available
        if is_recommended is not None:
            dish.is_recommended = is_recommended
        if tags is not None:
            dish.tags = tags
        if specifications is not None:
            dish.specifications = specifications
        
        dish.updated_at = datetime.now()
        
        return {
            'success': True,
            'message': '菜品更新成功',
            'data': self._dish_to_dict(dish)
        }
    
    def toggle_availability(
        self,
        dish_id: str,
        merchant_id: str,
        is_available: bool
    ) -> Dict[str, Any]:
        return self.update_dish(dish_id, merchant_id, is_available=is_available)
    
    def delete_dish(self, dish_id: str, merchant_id: str) -> Dict[str, Any]:
        dish = self._dishes.get(dish_id)
        if not dish:
            return {
                'success': False,
                'message': '菜品不存在',
                'code': 'DISH_NOT_FOUND'
            }
        
        if dish.merchant_id != merchant_id:
            return {
                'success': False,
                'message': '无权限删除此菜品',
                'code': 'PERMISSION_DENIED'
            }
        
        if dish_id in self._merchant_dishes.get(merchant_id, []):
            self._merchant_dishes[merchant_id].remove(dish_id)
        
        if dish.category in self._category_dishes.get(merchant_id, {}):
            if dish_id in self._category_dishes[merchant_id][dish.category]:
                self._category_dishes[merchant_id][dish.category].remove(dish_id)
        
        del self._dishes[dish_id]
        
        return {
            'success': True,
            'message': '菜品删除成功'
        }
    
    def _get_merchant_categories(self, merchant_id: str) -> List[Dict[str, Any]]:
        categories_dict = self._category_dishes.get(merchant_id, {})
        categories = []
        
        for category_name, dish_ids in categories_dict.items():
            available_count = 0
            for dish_id in dish_ids:
                dish = self._dishes.get(dish_id)
                if dish and dish.is_available:
                    available_count += 1
            
            categories.append({
                'name': category_name,
                'total_count': len(dish_ids),
                'available_count': available_count
            })
        
        return categories
    
    def update_sales_count(self, dish_id: str, quantity: int = 1) -> Dict[str, Any]:
        dish = self._dishes.get(dish_id)
        if not dish:
            return {
                'success': False,
                'message': '菜品不存在',
                'code': 'DISH_NOT_FOUND'
            }
        
        dish.sales_count += quantity
        
        if dish.stock > 0:
            dish.stock -= quantity
            if dish.stock <= 0:
                dish.is_available = False
        
        dish.updated_at = datetime.now()
        
        return {
            'success': True,
            'data': {
                'dish_id': dish_id,
                'sales_count': dish.sales_count,
                'stock': dish.stock,
                'is_available': dish.is_available
            }
        }
    
    def _dish_to_dict(self, dish: Dish) -> Dict[str, Any]:
        return {
            'id': dish.id,
            'merchant_id': dish.merchant_id,
            'name': dish.name,
            'description': dish.description,
            'price': float(dish.price),
            'original_price': float(dish.original_price) if dish.original_price else None,
            'image': dish.image,
            'category': dish.category,
            'rating': dish.rating,
            'review_count': dish.review_count,
            'sales_count': dish.sales_count,
            'is_available': dish.is_available,
            'is_recommended': dish.is_recommended,
            'stock': dish.stock,
            'tags': dish.tags,
            'specifications': dish.specifications,
            'created_at': dish.created_at.isoformat(),
            'updated_at': dish.updated_at.isoformat()
        }
