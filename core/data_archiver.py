"""
数据归档服务
实现历史数据归档、数据清理、数据备份等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Callable, TypeVar, Generic, Union
from dataclasses import dataclass, field
from enum import Enum
import threading
import json
import gzip
import os
from pathlib import Path
from collections import defaultdict
import uuid
from abc import ABC, abstractmethod

T = TypeVar('T')

class ArchiveStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class ArchiveType(Enum):
    ORDERS = "orders"
    PAYMENTS = "payments"
    NOTIFICATIONS = "notifications"
    REVIEWS = "reviews"
    TRACKING = "tracking"
    LOGS = "logs"
    METRICS = "metrics"

@dataclass
class ArchivePolicy:
    archive_type: ArchiveType
    retention_days: int
    archive_after_days: int
    compress: bool = True
    delete_after_archive: bool = True
    backup_enabled: bool = True
    max_archive_size_mb: int = 100

@dataclass
class ArchiveTask:
    task_id: str
    archive_type: ArchiveType
    status: ArchiveStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    failed_at: Optional[datetime] = None
    failure_reason: Optional[str] = None
    records_archived: int = 0
    archive_size_bytes: int = 0
    archive_path: Optional[str] = None
    policy: Optional[ArchivePolicy] = None

@dataclass
class ArchiveRecord:
    record_id: str
    archive_type: ArchiveType
    original_id: str
    archive_path: str
    archived_at: datetime
    original_created_at: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)

class ArchiveStorage(ABC):
    """归档存储抽象基类"""
    
    @abstractmethod
    def save(self, archive_type: ArchiveType, data: bytes, metadata: Dict[str, Any]) -> str:
        """保存归档数据，返回存储路径"""
        pass
    
    @abstractmethod
    def load(self, path: str) -> Optional[bytes]:
        """加载归档数据"""
        pass
    
    @abstractmethod
    def delete(self, path: str) -> bool:
        """删除归档数据"""
        pass
    
    @abstractmethod
    def list(self, archive_type: Optional[ArchiveType] = None) -> List[str]:
        """列出归档文件"""
        pass

class FileSystemArchiveStorage(ArchiveStorage):
    """文件系统存储实现"""
    
    def __init__(self, base_path: str = "./archives"):
        self._base_path = Path(base_path)
        self._base_path.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
    
    def save(self, archive_type: ArchiveType, data: bytes, metadata: Dict[str, Any]) -> str:
        with self._lock:
            type_path = self._base_path / archive_type.value
            type_path.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{timestamp}_{uuid.uuid4().hex[:8]}.json"
            
            if metadata.get('compress', False):
                filename += ".gz"
                data = gzip.compress(data)
            
            file_path = type_path / filename
            file_path.write_bytes(data)
            
            return str(file_path)
    
    def load(self, path: str) -> Optional[bytes]:
        file_path = Path(path)
        if not file_path.exists():
            return None
        
        data = file_path.read_bytes()
        
        if path.endswith('.gz'):
            try:
                data = gzip.decompress(data)
            except Exception:
                return None
        
        return data
    
    def delete(self, path: str) -> bool:
        file_path = Path(path)
        if file_path.exists():
            file_path.unlink()
            return True
        return False
    
    def list(self, archive_type: Optional[ArchiveType] = None) -> List[str]:
        with self._lock:
            if archive_type:
                type_path = self._base_path / archive_type.value
                if not type_path.exists():
                    return []
                return [str(f) for f in type_path.iterdir() if f.is_file()]
            else:
                all_files = []
                for subdir in self._base_path.iterdir():
                    if subdir.is_dir():
                        all_files.extend([str(f) for f in subdir.iterdir() if f.is_file()])
                return all_files

class DataArchiver:
    """数据归档服务 - 单例模式"""
    
    _instance: Optional['DataArchiver'] = None
    _lock: threading.Lock = threading.Lock()
    
    DEFAULT_POLICIES = {
        ArchiveType.ORDERS: ArchivePolicy(
            archive_type=ArchiveType.ORDERS,
            retention_days=365,
            archive_after_days=90,
            compress=True,
            delete_after_archive=True,
            backup_enabled=True,
            max_archive_size_mb=100
        ),
        ArchiveType.PAYMENTS: ArchivePolicy(
            archive_type=ArchiveType.PAYMENTS,
            retention_days=730,
            archive_after_days=180,
            compress=True,
            delete_after_archive=True,
            backup_enabled=True,
            max_archive_size_mb=100
        ),
        ArchiveType.NOTIFICATIONS: ArchivePolicy(
            archive_type=ArchiveType.NOTIFICATIONS,
            retention_days=90,
            archive_after_days=30,
            compress=True,
            delete_after_archive=True,
            backup_enabled=False,
            max_archive_size_mb=50
        ),
        ArchiveType.REVIEWS: ArchivePolicy(
            archive_type=ArchiveType.REVIEWS,
            retention_days=365,
            archive_after_days=180,
            compress=True,
            delete_after_archive=False,
            backup_enabled=True,
            max_archive_size_mb=50
        ),
        ArchiveType.TRACKING: ArchivePolicy(
            archive_type=ArchiveType.TRACKING,
            retention_days=30,
            archive_after_days=7,
            compress=True,
            delete_after_archive=True,
            backup_enabled=False,
            max_archive_size_mb=200
        ),
        ArchiveType.LOGS: ArchivePolicy(
            archive_type=ArchiveType.LOGS,
            retention_days=90,
            archive_after_days=7,
            compress=True,
            delete_after_archive=True,
            backup_enabled=False,
            max_archive_size_mb=500
        ),
        ArchiveType.METRICS: ArchivePolicy(
            archive_type=ArchiveType.METRICS,
            retention_days=180,
            archive_after_days=30,
            compress=True,
            delete_after_archive=True,
            backup_enabled=True,
            max_archive_size_mb=100
        )
    }
    
    def __new__(cls) -> 'DataArchiver':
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
        self._storage: ArchiveStorage = FileSystemArchiveStorage()
        self._policies: Dict[ArchiveType, ArchivePolicy] = dict(self.DEFAULT_POLICIES)
        
        self._tasks: Dict[str, ArchiveTask] = {}
        self._task_queue = []
        
        self._archive_records: Dict[str, ArchiveRecord] = {}
        self._index_by_type: Dict[ArchiveType, List[str]] = defaultdict(list)
        self._index_by_original_id: Dict[str, str] = {}
        
        self._data_providers: Dict[ArchiveType, Callable[[datetime], List[Dict[str, Any]]]] = {}
        self._data_cleaners: Dict[ArchiveType, Callable[[List[str]], bool]] = {}
        
        self._worker_thread: Optional[threading.Thread] = None
        self._running = False
        
        self._initialized = True
    
    def set_storage(self, storage: ArchiveStorage):
        with self._lock:
            self._storage = storage
    
    def set_policy(self, policy: ArchivePolicy):
        with self._lock:
            self._policies[policy.archive_type] = policy
    
    def get_policy(self, archive_type: ArchiveType) -> ArchivePolicy:
        with self._lock:
            return self._policies.get(archive_type, self.DEFAULT_POLICIES[archive_type])
    
    def register_data_provider(
        self,
        archive_type: ArchiveType,
        provider: Callable[[datetime], List[Dict[str, Any]]]
    ):
        with self._lock:
            self._data_providers[archive_type] = provider
    
    def register_data_cleaner(
        self,
        archive_type: ArchiveType,
        cleaner: Callable[[List[str]], bool]
    ):
        with self._lock:
            self._data_cleaners[archive_type] = cleaner
    
    def create_archive_task(
        self,
        archive_type: ArchiveType,
        custom_date: Optional[datetime] = None,
        policy: Optional[ArchivePolicy] = None
    ) -> ArchiveTask:
        with self._lock:
            task_id = str(uuid.uuid4())
            
            task = ArchiveTask(
                task_id=task_id,
                archive_type=archive_type,
                status=ArchiveStatus.PENDING,
                created_at=datetime.now(),
                policy=policy or self.get_policy(archive_type)
            )
            
            self._tasks[task_id] = task
            self._task_queue.append(task_id)
            
            return task
    
    def start_archiving(self):
        if self._running:
            return
        
        self._running = True
        self._worker_thread = threading.Thread(target=self._archive_worker, daemon=True)
        self._worker_thread.start()
    
    def stop_archiving(self):
        self._running = False
    
    def _archive_worker(self):
        while self._running:
            try:
                task_id = None
                with self._lock:
                    if self._task_queue:
                        task_id = self._task_queue.pop(0)
                
                if task_id:
                    self._execute_archive_task(task_id)
                
                import time
                time.sleep(1)
                
            except Exception as e:
                print(f"[DataArchiver] Worker error: {e}")
    
    def _execute_archive_task(self, task_id: str):
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.status != ArchiveStatus.PENDING:
                return
            
            task.status = ArchiveStatus.RUNNING
            task.started_at = datetime.now()
        
        try:
            policy = task.policy or self.get_policy(task.archive_type)
            
            cutoff_date = datetime.now() - timedelta(days=policy.archive_after_days)
            
            provider = self._data_providers.get(task.archive_type)
            if not provider:
                raise ValueError(f"No data provider registered for {task.archive_type}")
            
            records_to_archive = provider(cutoff_date)
            
            if not records_to_archive:
                with self._lock:
                    task.status = ArchiveStatus.COMPLETED
                    task.completed_at = datetime.now()
                    task.records_archived = 0
                return
            
            archive_data = {
                'archive_type': task.archive_type.value,
                'created_at': datetime.now().isoformat(),
                'cutoff_date': cutoff_date.isoformat(),
                'record_count': len(records_to_archive),
                'records': records_to_archive
            }
            
            json_data = json.dumps(archive_data, ensure_ascii=False, default=str).encode('utf-8')
            
            archive_path = self._storage.save(
                task.archive_type,
                json_data,
                {'compress': policy.compress}
            )
            
            archive_size_bytes = len(json_data)
            if policy.compress:
                import gzip
                archive_size_bytes = len(gzip.compress(json_data))
            
            original_ids = []
            for record in records_to_archive:
                record_id = str(uuid.uuid4())
                original_id = record.get('id') or record.get('order_id') or record.get('transaction_id')
                
                if original_id:
                    archive_record = ArchiveRecord(
                        record_id=record_id,
                        archive_type=task.archive_type,
                        original_id=str(original_id),
                        archive_path=archive_path,
                        archived_at=datetime.now(),
                        original_created_at=datetime.fromisoformat(record['created_at']) if 'created_at' in record else datetime.now(),
                        metadata={'archive_task_id': task_id}
                    )
                    
                    with self._lock:
                        self._archive_records[record_id] = archive_record
                        self._index_by_type[task.archive_type].append(record_id)
                        self._index_by_original_id[str(original_id)] = record_id
                    
                    original_ids.append(str(original_id))
            
            if policy.delete_after_archive and original_ids:
                cleaner = self._data_cleaners.get(task.archive_type)
                if cleaner:
                    try:
                        cleaner(original_ids)
                    except Exception as e:
                        print(f"[DataArchiver] Data cleaner error: {e}")
            
            with self._lock:
                task = self._tasks.get(task_id)
                if task:
                    task.status = ArchiveStatus.COMPLETED
                    task.completed_at = datetime.now()
                    task.records_archived = len(records_to_archive)
                    task.archive_size_bytes = archive_size_bytes
                    task.archive_path = archive_path
        
        except Exception as e:
            with self._lock:
                task = self._tasks.get(task_id)
                if task:
                    task.status = ArchiveStatus.FAILED
                    task.failed_at = datetime.now()
                    task.failure_reason = str(e)
    
    def get_task_status(self, task_id: str) -> Optional[ArchiveTask]:
        with self._lock:
            return self._tasks.get(task_id)
    
    def list_tasks(
        self,
        archive_type: Optional[ArchiveType] = None,
        status: Optional[ArchiveStatus] = None
    ) -> List[ArchiveTask]:
        with self._lock:
            tasks = list(self._tasks.values())
            
            if archive_type:
                tasks = [t for t in tasks if t.archive_type == archive_type]
            
            if status:
                tasks = [t for t in tasks if t.status == status]
            
            return sorted(tasks, key=lambda t: t.created_at, reverse=True)
    
    def retrieve_archive(
        self,
        archive_type: ArchiveType,
        date_from: datetime,
        date_to: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        with self._lock:
            record_ids = self._index_by_type.get(archive_type, [])
            matching_records = []
            
            for record_id in record_ids:
                archive_record = self._archive_records.get(record_id)
                if not archive_record:
                    continue
                
                if archive_record.original_created_at >= date_from:
                    if date_to is None or archive_record.original_created_at <= date_to:
                        matching_records.append(archive_record)
        
        results = []
        paths_loaded = {}
        
        for archive_record in matching_records:
            path = archive_record.archive_path
            
            if path not in paths_loaded:
                data = self._storage.load(path)
                if data:
                    try:
                        paths_loaded[path] = json.loads(data.decode('utf-8'))
                    except Exception:
                        paths_loaded[path] = None
                else:
                    paths_loaded[path] = None
            
            if paths_loaded[path]:
                archive_data = paths_loaded[path]
                for record in archive_data.get('records', []):
                    record_id = record.get('id') or record.get('order_id')
                    if str(record_id) == archive_record.original_id:
                        results.append(record)
                        break
        
        return results
    
    def get_statistics(self) -> Dict[str, Any]:
        with self._lock:
            status_counts = defaultdict(int)
            type_counts = defaultdict(int)
            total_records_archived = 0
            total_size_bytes = 0
            
            for task in self._tasks.values():
                status_counts[task.status.value] += 1
                type_counts[task.archive_type.value] += 1
                total_records_archived += task.records_archived
                total_size_bytes += task.archive_size_bytes
            
            return {
                'total_tasks': len(self._tasks),
                'by_status': dict(status_counts),
                'by_type': dict(type_counts),
                'total_records_archived': total_records_archived,
                'total_size_bytes': total_size_bytes,
                'total_size_mb': round(total_size_bytes / (1024 * 1024), 2),
                'active_tasks': sum(1 for t in self._tasks.values() if t.status == ArchiveStatus.RUNNING),
                'pending_tasks': sum(1 for t in self._tasks.values() if t.status == ArchiveStatus.PENDING)
            }

def get_data_archiver() -> DataArchiver:
    return DataArchiver()
