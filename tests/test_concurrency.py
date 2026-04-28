"""
并发压测
测试读写锁、并发操作、事务性保障等
"""

import pytest
import threading
import time
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
import queue

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestRWLock:
    """读写锁测试"""
    
    def test_read_lock_shared(self, rw_lock):
        """测试读锁共享"""
        acquired = []
        errors = []
        
        def acquire_read():
            try:
                if rw_lock.acquire_read(timeout=1.0):
                    acquired.append(True)
                    time.sleep(0.1)
                    rw_lock.release_read()
                else:
                    errors.append("Timeout")
            except Exception as e:
                errors.append(str(e))
        
        threads = [threading.Thread(target=acquire_read) for _ in range(10)]
        
        for t in threads:
            t.start()
        
        for t in threads:
            t.join()
        
        assert len(errors) == 0, f"Errors: {errors}"
        assert len(acquired) == 10
    
    def test_write_lock_exclusive(self, rw_lock):
        """测试写锁排他"""
        write_holder = []
        concurrent_writes = 0
        lock = threading.Lock()
        
        def acquire_write():
            nonlocal concurrent_writes
            
            if rw_lock.acquire_write(timeout=2.0):
                with lock:
                    concurrent_writes += 1
                    if concurrent_writes > 1:
                        write_holder.append(False)
                    else:
                        write_holder.append(True)
                
                time.sleep(0.05)
                
                with lock:
                    concurrent_writes -= 1
                
                rw_lock.release_write()
        
        threads = [threading.Thread(target=acquire_write) for _ in range(5)]
        
        for t in threads:
            t.start()
        
        for t in threads:
            t.join()
        
        assert all(write_holder), "写锁不是排他的！"
    
    def test_write_blocks_read(self, rw_lock):
        """测试写锁阻塞读锁"""
        read_acquired_during_write = []
        
        def writer():
            rw_lock.acquire_write()
            time.sleep(0.2)
            rw_lock.release_write()
        
        def reader():
            start = time.time()
            if rw_lock.acquire_read(timeout=0.5):
                elapsed = time.time() - start
                if elapsed < 0.15:
                    read_acquired_during_write.append(True)
                rw_lock.release_read()
        
        writer_thread = threading.Thread(target=writer)
        reader_threads = [threading.Thread(target=reader) for _ in range(3)]
        
        writer_thread.start()
        time.sleep(0.05)
        
        for t in reader_threads:
            t.start()
        
        writer_thread.join()
        for t in reader_threads:
            t.join()
        
        assert len(read_acquired_during_write) == 0, "读锁不应该在写锁持有期间获取"
    
    def test_read_write_priority(self, rw_lock):
        """测试读写优先级"""
        write_acquired = []
        lock = threading.Lock()
        
        def continuous_reader():
            for _ in range(10):
                rw_lock.acquire_read()
                time.sleep(0.01)
                rw_lock.release_read()
                time.sleep(0.001)
        
        def writer():
            start = time.time()
            if rw_lock.acquire_write(timeout=1.0):
                with lock:
                    write_acquired.append(True)
                rw_lock.release_write()
        
        reader_threads = [threading.Thread(target=continuous_reader) for _ in range(5)]
        writer_thread = threading.Thread(target=writer)
        
        for t in reader_threads:
            t.start()
        
        time.sleep(0.05)
        writer_thread.start()
        
        writer_thread.join()
        for t in reader_threads:
            t.join()
        
        assert len(write_acquired) > 0, "写锁应该在读者队列中获取到"


class TestLRUCache:
    """LRU缓存并发测试"""
    
    def test_concurrent_access(self, lru_cache):
        """测试并发访问缓存"""
        errors = []
        lock = threading.Lock()
        
        def cache_operations(thread_id):
            try:
                for i in range(100):
                    key = f"key_{thread_id}_{i}"
                    value = f"value_{thread_id}_{i}"
                    
                    lru_cache.set(key, value)
                    
                    retrieved = lru_cache.get(key)
                    
                    if retrieved != value:
                        with lock:
                            errors.append(f"缓存不匹配: key={key}, expected={value}, got={retrieved}")
            except Exception as e:
                with lock:
                    errors.append(f"线程{thread_id}错误: {str(e)}")
        
        threads = [threading.Thread(target=cache_operations, args=(i,)) for i in range(10)]
        
        for t in threads:
            t.start()
        
        for t in threads:
            t.join()
        
        assert len(errors) == 0, f"并发错误: {errors}"
    
    def test_cache_eviction(self):
        """测试缓存淘汰"""
        from core.concurrency_manager import LRUCache
        
        cache = LRUCache(max_size=5, ttl_seconds=100)
        
        for i in range(10):
            cache.set(f"key_{i}", f"value_{i}")
        
        stats = cache.get_stats()
        assert stats['size'] == 5
        
        for i in range(5):
            assert cache.get(f"key_{i}") is None
        
        for i in range(5, 10):
            assert cache.get(f"key_{i}") == f"value_{i}"
    
    def test_cache_ttl(self):
        """测试缓存过期"""
        from core.concurrency_manager import LRUCache
        
        cache = LRUCache(max_size=100, ttl_seconds=1)
        
        cache.set("test_key", "test_value")
        assert cache.get("test_key") == "test_value"
        
        time.sleep(1.1)
        
        assert cache.get("test_key") is None
    
    def test_cache_hit_rate(self):
        """测试缓存命中率"""
        from core.concurrency_manager import LRUCache
        
        cache = LRUCache(max_size=10, ttl_seconds=100)
        
        for i in range(10):
            cache.set(f"key_{i}", f"value_{i}")
        
        for _ in range(100):
            for i in range(10):
                cache.get(f"key_{i}")
        
        stats = cache.get_stats()
        assert stats['hit_rate'] == 1.0
        assert stats['hits'] == 1000


class TestTransaction:
    """事务测试"""
    
    def test_transaction_commit(self, transaction_manager):
        """测试事务提交"""
        from core.concurrency_manager import TransactionStatus
        
        with transaction_manager.transaction() as tx:
            assert tx.status == TransactionStatus.ACTIVE
        
        tx = transaction_manager.get_transaction_stats()
        assert tx['total_transactions'] > 0
    
    def test_transaction_rollback(self, transaction_manager):
        """测试事务回滚"""
        from core.concurrency_manager import TransactionStatus
        
        try:
            with transaction_manager.transaction():
                raise ValueError("测试异常")
        except ValueError:
            pass
        
        stats = transaction_manager.get_transaction_stats()
        assert stats['total_transactions'] > 0
    
    def test_nested_transactions(self, transaction_manager):
        """测试嵌套事务"""
        from core.concurrency_manager import TransactionStatus
        
        with transaction_manager.transaction() as tx1:
            tx1_id = tx1.transaction_id
            
            with transaction_manager.transaction() as tx2:
                tx2_id = tx2.transaction_id
                assert tx1_id != tx2_id


class TestConcurrentOrderOperations:
    """并发订单操作测试"""
    
    def test_concurrent_order_creation(self, order_service):
        """测试并发订单创建"""
        from decimal import Decimal
        
        errors = []
        lock = threading.Lock()
        order_count = 0
        
        def create_order(thread_id):
            nonlocal order_count
            
            try:
                result = order_service.create_order(
                    user_id=f"user_{thread_id}",
                    merchant_id=f"merchant_{thread_id}",
                    address_id=f"addr_{thread_id}",
                    items=[
                        {'dish_id': 'dish_1', 'name': '测试菜品', 'price': 10.0, 'quantity': 2}
                    ],
                    total_amount=Decimal('20.0'),
                    discount_amount=Decimal('0'),
                    delivery_fee=Decimal('3.0'),
                    package_fee=Decimal('1.0'),
                    actual_amount=Decimal('24.0')
                )
                
                if result.get('success'):
                    with lock:
                        order_count += 1
                else:
                    with lock:
                        errors.append(result.get('message'))
            except Exception as e:
                with lock:
                    errors.append(str(e))
        
        threads = [threading.Thread(target=create_order, args=(i,)) for i in range(20)]
        
        for t in threads:
            t.start()
        
        for t in threads:
            t.join()
        
        assert len(errors) == 0, f"订单创建错误: {errors}"
        assert order_count == 20


class TestStressTest:
    """压力测试"""
    
    def test_high_concurrency_rw_lock(self, rw_lock):
        """高并发读写锁测试"""
        ops_count = 0
        errors = []
        lock = threading.Lock()
        
        def mixed_operations():
            nonlocal ops_count
            
            for _ in range(100):
                try:
                    if random.random() < 0.8:
                        if rw_lock.acquire_read(timeout=1.0):
                            with lock:
                                ops_count += 1
                            time.sleep(0.001)
                            rw_lock.release_read()
                    else:
                        if rw_lock.acquire_write(timeout=1.0):
                            with lock:
                                ops_count += 1
                            time.sleep(0.002)
                            rw_lock.release_write()
                except Exception as e:
                    with lock:
                        errors.append(str(e))
        
        threads = [threading.Thread(target=mixed_operations) for _ in range(20)]
        
        start_time = time.time()
        
        for t in threads:
            t.start()
        
        for t in threads:
            t.join()
        
        elapsed = time.time() - start_time
        
        assert len(errors) == 0, f"并发错误: {errors}"
        print(f"\n高并发测试: 完成 {ops_count} 次操作, 耗时 {elapsed:.2f} 秒")
        print(f"吞吐量: {ops_count / elapsed:.2f} ops/sec")


class TestIndexedStore:
    """带索引存储测试"""
    
    def test_concurrent_index_operations(self):
        """测试并发索引操作"""
        from core.concurrency_manager import IndexedStore
        
        store = IndexedStore(primary_key='id')
        store.create_index('status')
        store.create_index('category')
        
        errors = []
        lock = threading.Lock()
        
        def add_items(thread_id):
            try:
                for i in range(50):
                    item = {
                        'id': f"{thread_id}_{i}",
                        'name': f"Item {thread_id} {i}",
                        'status': 'active' if i % 2 == 0 else 'inactive',
                        'category': f"cat_{i % 3}",
                        'value': i
                    }
                    store.insert(item['id'], item)
            except Exception as e:
                with lock:
                    errors.append(str(e))
        
        threads = [threading.Thread(target=add_items, args=(i,)) for i in range(10)]
        
        for t in threads:
            t.start()
        
        for t in threads:
            t.join()
        
        assert len(errors) == 0, f"索引操作错误: {errors}"
        
        stats = store.get_stats()
        assert stats['size'] == 500
        
        active_items = store.get_by_index('status', 'active')
        assert len(active_items) == 250
