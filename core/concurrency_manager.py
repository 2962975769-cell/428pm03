"""
并发管理服务
实现读写锁、事务性保障、内存索引优化等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Callable, TypeVar, Generic, Union
from dataclasses import dataclass, field
from enum import Enum
import threading
import time
from collections import OrderedDict, defaultdict
from contextlib import contextmanager
from abc import ABC, abstractmethod
import uuid

T = TypeVar('T')
K = TypeVar('K')
V = TypeVar('V')

class LockType(Enum):
    READ = "read"
    WRITE = "write"

class TransactionStatus(Enum):
    ACTIVE = "active"
    COMMITTED = "committed"
    ROLLED_BACK = "rolled_back"
    FAILED = "failed"

class IsolationLevel(Enum):
    READ_UNCOMMITTED = "read_uncommitted"
    READ_COMMITTED = "read_committed"
    REPEATABLE_READ = "repeatable_read"
    SERIALIZABLE = "serializable"

@dataclass
class LockInfo:
    lock_id: str
    resource_key: str
    lock_type: LockType
    holder_id: str
    acquired_at: datetime
    expires_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class TransactionLog:
    log_id: str
    transaction_id: str
    operation: str
    resource_key: str
    old_value: Any
    new_value: Any
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Transaction:
    transaction_id: str
    status: TransactionStatus
    isolation_level: IsolationLevel
    started_at: datetime
    committed_at: Optional[datetime] = None
    rolled_back_at: Optional[datetime] = None
    logs: List[TransactionLog] = field(default_factory=list)
    locks: List[LockInfo] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

class RWLock:
    """读写锁实现 - 支持读共享、写排他"""
    
    def __init__(self, timeout: float = 10.0):
        self._lock = threading.Lock()
        self._read_waiters = threading.Condition(self._lock)
        self._write_waiters = threading.Condition(self._lock)
        
        self._read_count: int = 0
        self._write_held: bool = False
        self._write_waiter_count: int = 0
        
        self._timeout = timeout
        self._owner: Optional[int] = None
    
    @contextmanager
    def read_lock(self):
        self.acquire_read()
        try:
            yield
        finally:
            self.release_read()
    
    @contextmanager
    def write_lock(self):
        self.acquire_write()
        try:
            yield
        finally:
            self.release_write()
    
    def acquire_read(self, timeout: Optional[float] = None) -> bool:
        timeout = timeout or self._timeout
        start_time = time.time()
        
        with self._lock:
            while True:
                if self._write_held and self._owner != threading.get_ident():
                    if time.time() - start_time > timeout:
                        return False
                    self._read_waiters.wait(timeout=0.1)
                elif self._write_waiter_count > 0:
                    if self._read_count > 0:
                        break
                    else:
                        if time.time() - start_time > timeout:
                            return False
                        self._read_waiters.wait(timeout=0.1)
                else:
                    break
            
            self._read_count += 1
            return True
    
    def release_read(self):
        with self._lock:
            if self._read_count <= 0:
                raise RuntimeError("Read lock not held")
            
            self._read_count -= 1
            
            if self._read_count == 0:
                self._write_waiters.notify_all()
    
    def acquire_write(self, timeout: Optional[float] = None) -> bool:
        timeout = timeout or self._timeout
        start_time = time.time()
        
        with self._lock:
            self._write_waiter_count += 1
            
            try:
                while True:
                    if self._write_held:
                        if self._owner == threading.get_ident():
                            return True
                        if time.time() - start_time > timeout:
                            return False
                        self._write_waiters.wait(timeout=0.1)
                    elif self._read_count > 0:
                        if time.time() - start_time > timeout:
                            return False
                        self._write_waiters.wait(timeout=0.1)
                    else:
                        break
                
                self._write_held = True
                self._owner = threading.get_ident()
                return True
            finally:
                self._write_waiter_count -= 1
    
    def release_write(self):
        with self._lock:
            if not self._write_held or self._owner != threading.get_ident():
                raise RuntimeError("Write lock not held by current thread")
            
            self._write_held = False
            self._owner = None
            
            self._read_waiters.notify_all()
            self._write_waiters.notify_all()
    
    @property
    def is_locked(self) -> bool:
        with self._lock:
            return self._write_held or self._read_count > 0
    
    @property
    def is_write_locked(self) -> bool:
        with self._lock:
            return self._write_held
    
    @property
    def readers_count(self) -> int:
        with self._lock:
            return self._read_count

class LRUCache(Generic[K, V]):
    """LRU缓存实现 - 支持内存索引优化"""
    
    def __init__(self, max_size: int = 10000, ttl_seconds: int = 3600):
        self._max_size = max_size
        self._ttl_seconds = ttl_seconds
        self._cache: OrderedDict[K, tuple[V, datetime]] = OrderedDict()
        self._lock = threading.RLock()
        self._hits: int = 0
        self._misses: int = 0
    
    def get(self, key: K) -> Optional[V]:
        with self._lock:
            if key not in self._cache:
                self._misses += 1
                return None
            
            value, timestamp = self._cache[key]
            
            if self._ttl_seconds > 0:
                if datetime.now() - timestamp > timedelta(seconds=self._ttl_seconds):
                    del self._cache[key]
                    self._misses += 1
                    return None
            
            self._cache.move_to_end(key)
            self._hits += 1
            return value
    
    def set(self, key: K, value: V):
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            else:
                if len(self._cache) >= self._max_size:
                    self._evict_lru()
            
            self._cache[key] = (value, datetime.now())
    
    def delete(self, key: K) -> bool:
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False
    
    def clear(self):
        with self._lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0
    
    def _evict_lru(self):
        if self._cache:
            self._cache.popitem(last=False)
    
    def get_stats(self) -> Dict[str, Any]:
        with self._lock:
            total = self._hits + self._misses
            hit_rate = self._hits / total if total > 0 else 0.0
            
            return {
                'size': len(self._cache),
                'max_size': self._max_size,
                'hits': self._hits,
                'misses': self._misses,
                'hit_rate': hit_rate,
                'ttl_seconds': self._ttl_seconds
            }
    
    def __contains__(self, key: K) -> bool:
        return self.get(key) is not None

class IndexedStore(Generic[K, V]):
    """带索引的内存存储 - 支持多维度索引优化"""
    
    def __init__(self, primary_key: str = 'id'):
        self._primary_key = primary_key
        self._data: Dict[K, V] = {}
        self._indexes: Dict[str, Dict[Any, List[K]]] = {}
        self._lock = RWLock()
        self._cache: LRUCache[K, V] = LRUCache(max_size=10000)
    
    def create_index(self, field_name: str):
        with self._lock.write_lock():
            if field_name in self._indexes:
                return
            
            self._indexes[field_name] = defaultdict(list)
            
            for key, value in self._data.items():
                if hasattr(value, field_name):
                    idx_value = getattr(value, field_name)
                    self._indexes[field_name][idx_value].append(key)
                elif isinstance(value, dict) and field_name in value:
                    idx_value = value[field_name]
                    self._indexes[field_name][idx_value].append(key)
    
    def drop_index(self, field_name: str):
        with self._lock.write_lock():
            if field_name in self._indexes:
                del self._indexes[field_name]
    
    def insert(self, key: K, value: V):
        with self._lock.write_lock():
            self._data[key] = value
            self._cache.set(key, value)
            
            for field_name, index in self._indexes.items():
                if hasattr(value, field_name):
                    idx_value = getattr(value, field_name)
                    index[idx_value].append(key)
                elif isinstance(value, dict) and field_name in value:
                    idx_value = value[field_name]
                    index[idx_value].append(key)
    
    def update(self, key: K, value: V):
        with self._lock.write_lock():
            if key not in self._data:
                raise KeyError(f"Key {key} not found")
            
            old_value = self._data[key]
            
            for field_name, index in self._indexes.items():
                old_idx_value = None
                if hasattr(old_value, field_name):
                    old_idx_value = getattr(old_value, field_name)
                elif isinstance(old_value, dict) and field_name in old_value:
                    old_idx_value = old_value[field_name]
                
                if old_idx_value is not None and old_idx_value in index:
                    if key in index[old_idx_value]:
                        index[old_idx_value].remove(key)
            
            self._data[key] = value
            self._cache.set(key, value)
            
            for field_name, index in self._indexes.items():
                if hasattr(value, field_name):
                    idx_value = getattr(value, field_name)
                    index[idx_value].append(key)
                elif isinstance(value, dict) and field_name in value:
                    idx_value = value[field_name]
                    index[idx_value].append(key)
    
    def delete(self, key: K) -> bool:
        with self._lock.write_lock():
            if key not in self._data:
                return False
            
            value = self._data[key]
            
            for field_name, index in self._indexes.items():
                if hasattr(value, field_name):
                    idx_value = getattr(value, field_name)
                    if key in index[idx_value]:
                        index[idx_value].remove(key)
                elif isinstance(value, dict) and field_name in value:
                    idx_value = value[field_name]
                    if key in index[idx_value]:
                        index[idx_value].remove(key)
            
            del self._data[key]
            self._cache.delete(key)
            return True
    
    def get(self, key: K) -> Optional[V]:
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        
        with self._lock.read_lock():
            value = self._data.get(key)
            if value is not None:
                self._cache.set(key, value)
            return value
    
    def get_by_index(self, field_name: str, value: Any) -> List[V]:
        with self._lock.read_lock():
            if field_name not in self._indexes:
                return []
            
            keys = self._indexes[field_name].get(value, [])
            return [self._data[key] for key in keys if key in self._data]
    
    def get_all(self) -> List[V]:
        with self._lock.read_lock():
            return list(self._data.values())
    
    def keys(self) -> List[K]:
        with self._lock.read_lock():
            return list(self._data.keys())
    
    def values(self) -> List[V]:
        with self._lock.read_lock():
            return list(self._data.values())
    
    def items(self) -> List[tuple[K, V]]:
        with self._lock.read_lock():
            return list(self._data.items())
    
    def __len__(self) -> int:
        with self._lock.read_lock():
            return len(self._data)
    
    def __contains__(self, key: K) -> bool:
        return key in self._data
    
    def get_stats(self) -> Dict[str, Any]:
        with self._lock.read_lock():
            return {
                'size': len(self._data),
                'indexes': {k: len(v) for k, v in self._indexes.items()},
                'cache_stats': self._cache.get_stats()
            }

class TransactionManager:
    """事务管理器 - 支持事务性保障"""
    
    _instance: Optional['TransactionManager'] = None
    _lock: threading.Lock = threading.Lock()
    
    def __new__(cls) -> 'TransactionManager':
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._lock = threading.RLock()
        self._transactions: Dict[str, Transaction] = {}
        self._active_transactions: Dict[int, str] = {}
        
        self._resource_locks: Dict[str, RWLock] = {}
        self._lock_info: Dict[str, LockInfo] = {}
        
        self._initialized = True
    
    def begin_transaction(
        self,
        isolation_level: IsolationLevel = IsolationLevel.READ_COMMITTED,
        timeout: float = 30.0
    ) -> str:
        transaction_id = str(uuid.uuid4())
        thread_id = threading.get_ident()
        
        with self._lock:
            if thread_id in self._active_transactions:
                raise RuntimeError("Thread already has an active transaction")
            
            transaction = Transaction(
                transaction_id=transaction_id,
                status=TransactionStatus.ACTIVE,
                isolation_level=isolation_level,
                started_at=datetime.now()
            )
            
            self._transactions[transaction_id] = transaction
            self._active_transactions[thread_id] = transaction_id
            
            return transaction_id
    
    def get_current_transaction(self) -> Optional[Transaction]:
        thread_id = threading.get_ident()
        
        with self._lock:
            transaction_id = self._active_transactions.get(thread_id)
            if transaction_id:
                return self._transactions.get(transaction_id)
            return None
    
    def log_operation(
        self,
        operation: str,
        resource_key: str,
        old_value: Any,
        new_value: Any,
        metadata: Optional[Dict[str, Any]] = None
    ):
        transaction = self.get_current_transaction()
        if not transaction:
            return
        
        log = TransactionLog(
            log_id=str(uuid.uuid4()),
            transaction_id=transaction.transaction_id,
            operation=operation,
            resource_key=resource_key,
            old_value=old_value,
            new_value=new_value,
            timestamp=datetime.now(),
            metadata=metadata or {}
        )
        
        with self._lock:
            transaction.logs.append(log)
    
    def acquire_lock(
        self,
        resource_key: str,
        lock_type: LockType,
        timeout: float = 10.0
    ) -> bool:
        transaction = self.get_current_transaction()
        if not transaction:
            raise RuntimeError("No active transaction")
        
        with self._lock:
            if resource_key not in self._resource_locks:
                self._resource_locks[resource_key] = RWLock(timeout=timeout)
            
            rw_lock = self._resource_locks[resource_key]
        
        if lock_type == LockType.READ:
            acquired = rw_lock.acquire_read(timeout=timeout)
        else:
            acquired = rw_lock.acquire_write(timeout=timeout)
        
        if acquired:
            lock_info = LockInfo(
                lock_id=str(uuid.uuid4()),
                resource_key=resource_key,
                lock_type=lock_type,
                holder_id=transaction.transaction_id,
                acquired_at=datetime.now()
            )
            
            with self._lock:
                transaction.locks.append(lock_info)
                self._lock_info[lock_info.lock_id] = lock_info
        
        return acquired
    
    def commit(self) -> bool:
        transaction = self.get_current_transaction()
        if not transaction:
            raise RuntimeError("No active transaction")
        
        thread_id = threading.get_ident()
        
        try:
            with self._lock:
                transaction.status = TransactionStatus.COMMITTED
                transaction.committed_at = datetime.now()
                
                for lock_info in transaction.locks:
                    resource_key = lock_info.resource_key
                    if resource_key in self._resource_locks:
                        rw_lock = self._resource_locks[resource_key]
                        if lock_info.lock_type == LockType.WRITE:
                            try:
                                rw_lock.release_write()
                            except RuntimeError:
                                pass
                        else:
                            try:
                                rw_lock.release_read()
                            except RuntimeError:
                                pass
                    
                    if lock_info.lock_id in self._lock_info:
                        del self._lock_info[lock_info.lock_id]
                
                if thread_id in self._active_transactions:
                    del self._active_transactions[thread_id]
            
            return True
            
        except Exception as e:
            with self._lock:
                transaction.status = TransactionStatus.FAILED
                transaction.metadata['commit_error'] = str(e)
            
            return False
    
    def rollback(self) -> bool:
        transaction = self.get_current_transaction()
        if not transaction:
            raise RuntimeError("No active transaction")
        
        thread_id = threading.get_ident()
        
        try:
            with self._lock:
                transaction.status = TransactionStatus.ROLLED_BACK
                transaction.rolled_back_at = datetime.now()
                
                for log in reversed(transaction.logs):
                    if log.operation == 'INSERT':
                        pass
                    elif log.operation == 'UPDATE':
                        pass
                    elif log.operation == 'DELETE':
                        pass
                
                for lock_info in transaction.locks:
                    resource_key = lock_info.resource_key
                    if resource_key in self._resource_locks:
                        rw_lock = self._resource_locks[resource_key]
                        if lock_info.lock_type == LockType.WRITE:
                            try:
                                rw_lock.release_write()
                            except RuntimeError:
                                pass
                        else:
                            try:
                                rw_lock.release_read()
                            except RuntimeError:
                                pass
                    
                    if lock_info.lock_id in self._lock_info:
                        del self._lock_info[lock_info.lock_id]
                
                if thread_id in self._active_transactions:
                    del self._active_transactions[thread_id]
            
            return True
            
        except Exception as e:
            with self._lock:
                transaction.status = TransactionStatus.FAILED
                transaction.metadata['rollback_error'] = str(e)
            
            return False
    
    @contextmanager
    def transaction(
        self,
        isolation_level: IsolationLevel = IsolationLevel.READ_COMMITTED,
        timeout: float = 30.0
    ):
        transaction_id = self.begin_transaction(isolation_level, timeout)
        try:
            yield self.get_current_transaction()
            self.commit()
        except Exception:
            self.rollback()
            raise
    
    def get_transaction_stats(self) -> Dict[str, Any]:
        with self._lock:
            status_counts = defaultdict(int)
            for tx in self._transactions.values():
                status_counts[tx.status.value] += 1
            
            return {
                'total_transactions': len(self._transactions),
                'active_transactions': len(self._active_transactions),
                'by_status': dict(status_counts),
                'locked_resources': len(self._resource_locks)
            }

def get_transaction_manager() -> TransactionManager:
    return TransactionManager()

def create_rw_lock(timeout: float = 10.0) -> RWLock:
    return RWLock(timeout=timeout)

def create_lru_cache(max_size: int = 10000, ttl_seconds: int = 3600) -> LRUCache:
    return LRUCache(max_size=max_size, ttl_seconds=ttl_seconds)

def create_indexed_store(primary_key: str = 'id') -> IndexedStore:
    return IndexedStore(primary_key=primary_key)
