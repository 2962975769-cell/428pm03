"""
用户端 - 智能推荐服务模块
实现基于用户行为和偏好的个性化推荐
"""

import math
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
from decimal import Decimal

from models import User, Merchant, Dish, Order, Review

class RecommendationService:
    def __init__(self):
        self._user_ratings: Dict[str, Dict[str, float]] = defaultdict(dict)
        self._user_orders: Dict[str, List[Order]] = defaultdict(list)
        self._user_searches: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self._user_categories: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._merchant_popularity: Dict[str, int] = defaultdict(int)
        self._dish_popularity: Dict[str, int] = defaultdict(int)
    
    def record_order(self, user_id: str, order: Order):
        self._user_orders[user_id].append(order)
        
        if order.merchant_id:
            self._merchant_popularity[order.merchant_id] += 1
        
        for item in order.items:
            dish_id = item.get('dish_id')
            if dish_id:
                self._dish_popularity[dish_id] += 1
    
    def record_review(self, user_id: str, review: Review):
        if review.dish_id:
            self._user_ratings[user_id][review.dish_id] = float(review.rating)
        elif review.merchant_id:
            self._user_ratings[user_id][f"merchant_{review.merchant_id}"] = float(review.rating)
    
    def record_search(self, user_id: str, keyword: str, category: Optional[str] = None):
        self._user_searches[user_id].append({
            'keyword': keyword,
            'category': category,
            'timestamp': datetime.now()
        })
        if category:
            self._user_categories[user_id][category] += 1
    
    def record_category_view(self, user_id: str, category: str):
        self._user_categories[user_id][category] += 1
    
    def _calculate_similarity(self, user1_ratings: Dict[str, float], user2_ratings: Dict[str, float]) -> float:
        common_items = set(user1_ratings.keys()) & set(user2_ratings.keys())
        if not common_items:
            return 0.0
        
        user1_mean = sum(user1_ratings.values()) / len(user1_ratings) if user1_ratings else 0
        user2_mean = sum(user2_ratings.values()) / len(user2_ratings) if user2_ratings else 0
        
        numerator = 0.0
        denominator1 = 0.0
        denominator2 = 0.0
        
        for item in common_items:
            diff1 = user1_ratings[item] - user1_mean
            diff2 = user2_ratings[item] - user2_mean
            numerator += diff1 * diff2
            denominator1 += diff1 ** 2
            denominator2 += diff2 ** 2
        
        if denominator1 == 0 or denominator2 == 0:
            return 0.0
        
        return numerator / (math.sqrt(denominator1) * math.sqrt(denominator2))
    
    def _get_similar_users(self, user_id: str, k: int = 5) -> List[Tuple[str, float]]:
        target_ratings = self._user_ratings.get(user_id, {})
        similarities = []
        
        for other_user_id, other_ratings in self._user_ratings.items():
            if other_user_id == user_id:
                continue
            similarity = self._calculate_similarity(target_ratings, other_ratings)
            if similarity > 0:
                similarities.append((other_user_id, similarity))
        
        similarities.sort(key=lambda x: x[1], reverse=True)
        return similarities[:k]
    
    def _predict_rating(self, user_id: str, item_id: str, similar_users: List[Tuple[str, float]]) -> float:
        target_ratings = self._user_ratings.get(user_id, {})
        target_mean = sum(target_ratings.values()) / len(target_ratings) if target_ratings else 3.0
        
        numerator = 0.0
        denominator = 0.0
        
        for similar_user_id, similarity in similar_users:
            similar_ratings = self._user_ratings.get(similar_user_id, {})
            if item_id in similar_ratings:
                similar_mean = sum(similar_ratings.values()) / len(similar_ratings)
                numerator += similarity * (similar_ratings[item_id] - similar_mean)
                denominator += abs(similarity)
        
        if denominator == 0:
            return target_mean
        
        return target_mean + (numerator / denominator)
    
    def recommend_dishes(
        self,
        user_id: str,
        merchants: Dict[str, Merchant],
        dishes: Dict[str, Dish],
        max_recommendations: int = 10
    ) -> List[Dict[str, Any]]:
        if user_id not in self._user_ratings or len(self._user_ratings[user_id]) < 3:
            return self._cold_start_recommendations(user_id, merchants, dishes, max_recommendations)
        
        similar_users = self._get_similar_users(user_id, k=10)
        if not similar_users:
            return self._cold_start_recommendations(user_id, merchants, dishes, max_recommendations)
        
        candidate_dishes = set()
        for similar_user_id, _ in similar_users:
            for item_id in self._user_ratings.get(similar_user_id, {}).keys():
                if not item_id.startswith('merchant_'):
                    candidate_dishes.add(item_id)
        
        user_ordered_dishes = set()
        for order in self._user_orders.get(user_id, []):
            for item in order.items:
                if item.get('dish_id'):
                    user_ordered_dishes.add(item['dish_id'])
        
        candidate_dishes = candidate_dishes - user_ordered_dishes
        
        predictions = []
        for dish_id in candidate_dishes:
            if dish_id in dishes:
                predicted_rating = self._predict_rating(user_id, dish_id, similar_users)
                dish = dishes[dish_id]
                merchant = merchants.get(dish.merchant_id)
                
                if merchant and merchant.status.value == 'approved' and dish.is_available:
                    popularity_score = self._dish_popularity.get(dish_id, 0) * 0.1
                    final_score = predicted_rating * 0.7 + popularity_score * 0.3
                    
                    predictions.append({
                        'dish_id': dish_id,
                        'dish': dish,
                        'merchant': merchant,
                        'predicted_rating': predicted_rating,
                        'popularity_score': popularity_score,
                        'final_score': final_score
                    })
        
        predictions.sort(key=lambda x: x['final_score'], reverse=True)
        
        return self._format_recommendations(predictions[:max_recommendations])
    
    def _cold_start_recommendations(
        self,
        user_id: str,
        merchants: Dict[str, Merchant],
        dishes: Dict[str, Dish],
        max_recommendations: int = 10
    ) -> List[Dict[str, Any]]:
        user_categories = self._user_categories.get(user_id, {})
        
        sorted_dishes = []
        for dish_id, dish in dishes.items():
            if not dish.is_available:
                continue
            
            merchant = merchants.get(dish.merchant_id)
            if not merchant or merchant.status.value != 'approved':
                continue
            
            category_score = user_categories.get(dish.category, 0) * 0.5
            rating_score = dish.rating * 0.3
            popularity_score = self._dish_popularity.get(dish_id, 0) * 0.01 * 0.2
            
            final_score = category_score + rating_score + popularity_score
            
            sorted_dishes.append({
                'dish_id': dish_id,
                'dish': dish,
                'merchant': merchant,
                'predicted_rating': dish.rating,
                'popularity_score': self._dish_popularity.get(dish_id, 0),
                'final_score': final_score
            })
        
        sorted_dishes.sort(key=lambda x: x['final_score'], reverse=True)
        
        return self._format_recommendations(sorted_dishes[:max_recommendations])
    
    def recommend_merchants(
        self,
        user_id: str,
        merchants: Dict[str, Merchant],
        max_recommendations: int = 10
    ) -> List[Dict[str, Any]]:
        user_categories = self._user_categories.get(user_id, {})
        
        sorted_merchants = []
        for merchant_id, merchant in merchants.items():
            if merchant.status.value != 'approved':
                continue
            
            category_score = user_categories.get(merchant.category, 0) * 0.4
            rating_score = merchant.rating * 0.3
            popularity_score = self._merchant_popularity.get(merchant_id, 0) * 0.01 * 0.2
            sales_score = merchant.monthly_sales * 0.001 * 0.1
            
            final_score = category_score + rating_score + popularity_score + sales_score
            
            sorted_merchants.append({
                'merchant_id': merchant_id,
                'merchant': merchant,
                'predicted_rating': merchant.rating,
                'popularity_score': self._merchant_popularity.get(merchant_id, 0),
                'final_score': final_score
            })
        
        sorted_merchants.sort(key=lambda x: x['final_score'], reverse=True)
        
        return [
            {
                'merchant_id': item['merchant_id'],
                'name': item['merchant'].name,
                'category': item['merchant'].category,
                'rating': item['merchant'].rating,
                'review_count': item['merchant'].review_count,
                'monthly_sales': item['merchant'].monthly_sales,
                'delivery_fee': float(item['merchant'].delivery_fee),
                'min_order_amount': float(item['merchant'].min_order_amount),
                'logo': item['merchant'].logo,
                'tags': item['merchant'].tags,
                'is_open': item['merchant'].is_open(),
                'recommendation_score': round(item['final_score'], 2)
            }
            for item in sorted_merchants[:max_recommendations]
        ]
    
    def _format_recommendations(self, recommendations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [
            {
                'dish_id': item['dish_id'],
                'name': item['dish'].name,
                'description': item['dish'].description,
                'price': float(item['dish'].price),
                'original_price': float(item['dish'].original_price) if item['dish'].original_price else None,
                'image': item['dish'].image,
                'category': item['dish'].category,
                'rating': item['dish'].rating,
                'sales_count': item['dish'].sales_count,
                'merchant_id': item['merchant'].id,
                'merchant_name': item['merchant'].name,
                'predicted_rating': round(item['predicted_rating'], 2),
                'recommendation_score': round(item['final_score'], 2)
            }
            for item in recommendations
        ]
    
    def get_user_preferences(self, user_id: str) -> Dict[str, Any]:
        categories = self._user_categories.get(user_id, {})
        sorted_categories = sorted(categories.items(), key=lambda x: x[1], reverse=True)
        
        recent_searches = self._user_searches.get(user_id, [])[-10:]
        
        return {
            'preferred_categories': [
                {'category': cat, 'count': count}
                for cat, count in sorted_categories[:5]
            ],
            'recent_searches': [
                {'keyword': s['keyword'], 'timestamp': s['timestamp'].isoformat()}
                for s in recent_searches
            ],
            'rating_count': len(self._user_ratings.get(user_id, {})),
            'order_count': len(self._user_orders.get(user_id, []))
        }
