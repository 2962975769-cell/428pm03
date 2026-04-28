"""
用户端 - 评价服务模块
实现订单评价、商家回复、评价查询等功能
"""

from datetime import datetime
from typing import Dict, Any, Optional, List
from decimal import Decimal

from models import Review, generate_id

class ReviewService:
    def __init__(self):
        self._reviews: Dict[str, Review] = {}
        self._order_reviews: Dict[str, str] = {}
        self._merchant_reviews: Dict[str, List[str]] = {}
        self._user_reviews: Dict[str, List[str]] = {}
    
    def create_review(
        self,
        order_id: str,
        user_id: str,
        merchant_id: str,
        rating: int,
        content: str,
        dish_id: Optional[str] = None,
        images: Optional[List[str]] = None,
        is_anonymous: bool = False
    ) -> Dict[str, Any]:
        if order_id in self._order_reviews:
            return {
                'success': False,
                'message': '该订单已评价',
                'code': 'ALREADY_REVIEWED'
            }
        
        if rating < 1 or rating > 5:
            return {
                'success': False,
                'message': '评分必须在1-5之间',
                'code': 'INVALID_RATING'
            }
        
        if not content or len(content.strip()) < 5:
            return {
                'success': False,
                'message': '评价内容至少5个字符',
                'code': 'CONTENT_TOO_SHORT'
            }
        
        review_id = generate_id()
        
        review = Review(
            id=review_id,
            order_id=order_id,
            user_id=user_id,
            merchant_id=merchant_id,
            dish_id=dish_id,
            rating=rating,
            content=content,
            images=images or [],
            is_anonymous=is_anonymous,
            created_at=datetime.now()
        )
        
        self._reviews[review_id] = review
        self._order_reviews[order_id] = review_id
        
        if merchant_id not in self._merchant_reviews:
            self._merchant_reviews[merchant_id] = []
        self._merchant_reviews[merchant_id].append(review_id)
        
        if user_id not in self._user_reviews:
            self._user_reviews[user_id] = []
        self._user_reviews[user_id].append(review_id)
        
        return {
            'success': True,
            'message': '评价成功',
            'data': self._review_to_dict(review)
        }
    
    def get_review(self, review_id: str) -> Dict[str, Any]:
        review = self._reviews.get(review_id)
        if not review:
            return {
                'success': False,
                'message': '评价不存在',
                'code': 'REVIEW_NOT_FOUND'
            }
        
        return {
            'success': True,
            'data': self._review_to_dict(review)
        }
    
    def get_order_review(self, order_id: str) -> Dict[str, Any]:
        review_id = self._order_reviews.get(order_id)
        if not review_id:
            return {
                'success': True,
                'data': None
            }
        
        return self.get_review(review_id)
    
    def get_merchant_reviews(
        self,
        merchant_id: str,
        rating_filter: Optional[int] = None,
        has_image: bool = False,
        page: int = 1,
        page_size: int = 10
    ) -> Dict[str, Any]:
        review_ids = self._merchant_reviews.get(merchant_id, [])
        
        reviews = []
        for review_id in review_ids:
            review = self._reviews.get(review_id)
            if review:
                if rating_filter is not None and review.rating != rating_filter:
                    continue
                if has_image and not review.images:
                    continue
                reviews.append(review)
        
        reviews.sort(key=lambda x: x.created_at, reverse=True)
        
        total = len(reviews)
        start = (page - 1) * page_size
        end = start + page_size
        paginated_reviews = reviews[start:end]
        
        stats = self._calculate_merchant_review_stats(merchant_id)
        
        return {
            'success': True,
            'data': {
                'reviews': [self._review_to_dict(r) for r in paginated_reviews],
                'stats': stats,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def get_user_reviews(
        self,
        user_id: str,
        page: int = 1,
        page_size: int = 10
    ) -> Dict[str, Any]:
        review_ids = self._user_reviews.get(user_id, [])
        
        reviews = []
        for review_id in review_ids:
            review = self._reviews.get(review_id)
            if review:
                reviews.append(review)
        
        reviews.sort(key=lambda x: x.created_at, reverse=True)
        
        total = len(reviews)
        start = (page - 1) * page_size
        end = start + page_size
        paginated_reviews = reviews[start:end]
        
        return {
            'success': True,
            'data': {
                'reviews': [self._review_to_dict(r) for r in paginated_reviews],
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        }
    
    def reply_review(
        self,
        review_id: str,
        merchant_id: str,
        reply_content: str
    ) -> Dict[str, Any]:
        review = self._reviews.get(review_id)
        if not review:
            return {
                'success': False,
                'message': '评价不存在',
                'code': 'REVIEW_NOT_FOUND'
            }
        
        if review.merchant_id != merchant_id:
            return {
                'success': False,
                'message': '无权限回复此评价',
                'code': 'PERMISSION_DENIED'
            }
        
        if review.reply:
            return {
                'success': False,
                'message': '已回复过此评价',
                'code': 'ALREADY_REPLIED'
            }
        
        if not reply_content or len(reply_content.strip()) < 2:
            return {
                'success': False,
                'message': '回复内容至少2个字符',
                'code': 'CONTENT_TOO_SHORT'
            }
        
        review.reply = reply_content
        review.reply_time = datetime.now()
        
        return {
            'success': True,
            'message': '回复成功',
            'data': self._review_to_dict(review)
        }
    
    def _calculate_merchant_review_stats(self, merchant_id: str) -> Dict[str, Any]:
        review_ids = self._merchant_reviews.get(merchant_id, [])
        
        if not review_ids:
            return {
                'average_rating': 0.0,
                'total_reviews': 0,
                'rating_distribution': {
                    '5': 0, '4': 0, '3': 0, '2': 0, '1': 0
                },
                'image_count': 0
            }
        
        total_rating = 0
        rating_counts = {'5': 0, '4': 0, '3': 0, '2': 0, '1': 0}
        image_count = 0
        
        for review_id in review_ids:
            review = self._reviews.get(review_id)
            if review:
                total_rating += review.rating
                rating_counts[str(review.rating)] += 1
                if review.images:
                    image_count += 1
        
        average_rating = round(total_rating / len(review_ids), 1)
        
        return {
            'average_rating': average_rating,
            'total_reviews': len(review_ids),
            'rating_distribution': rating_counts,
            'image_count': image_count
        }
    
    def _review_to_dict(self, review: Review) -> Dict[str, Any]:
        return {
            'id': review.id,
            'order_id': review.order_id,
            'user_id': review.user_id,
            'merchant_id': review.merchant_id,
            'dish_id': review.dish_id,
            'rating': review.rating,
            'content': review.content,
            'images': review.images,
            'is_anonymous': review.is_anonymous,
            'reply': review.reply,
            'reply_time': review.reply_time.isoformat() if review.reply_time else None,
            'created_at': review.created_at.isoformat()
        }
