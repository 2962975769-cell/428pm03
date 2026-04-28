"""
分布式追踪服务
实现请求追踪、性能监控、链路分析等功能
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Callable, TypeVar
from dataclasses import dataclass, field, asdict
from enum import Enum
import threading
import uuid
import time
import json
from contextlib import contextmanager
from collections import defaultdict
from functools import wraps

T = TypeVar('T')

class SpanKind(Enum):
    INTERNAL = "internal"
    SERVER = "server"
    CLIENT = "client"
    PRODUCER = "producer"
    CONSUMER = "consumer"

class SpanStatus(Enum):
    UNSET = "unset"
    OK = "ok"
    ERROR = "error"

@dataclass
class SpanEvent:
    name: str
    timestamp: datetime
    attributes: Dict[str, Any] = field(default_factory=dict)

@dataclass
class SpanLink:
    trace_id: str
    span_id: str
    attributes: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Span:
    trace_id: str
    span_id: str
    parent_span_id: Optional[str]
    name: str
    kind: SpanKind
    start_time: datetime
    end_time: Optional[datetime] = None
    status: SpanStatus = SpanStatus.UNSET
    status_description: Optional[str] = None
    attributes: Dict[str, Any] = field(default_factory=dict)
    events: List[SpanEvent] = field(default_factory=list)
    links: List[SpanLink] = field(default_factory=list)
    service_name: str = "unknown"
    resource: str = "unknown"
    
    def end(self, end_time: Optional[datetime] = None):
        self.end_time = end_time or datetime.now()
    
    def set_status(self, status: SpanStatus, description: Optional[str] = None):
        self.status = status
        if description:
            self.status_description = description
    
    def set_attribute(self, key: str, value: Any):
        self.attributes[key] = value
    
    def add_event(
        self,
        name: str,
        timestamp: Optional[datetime] = None,
        attributes: Optional[Dict[str, Any]] = None
    ):
        event = SpanEvent(
            name=name,
            timestamp=timestamp or datetime.now(),
            attributes=attributes or {}
        )
        self.events.append(event)
    
    def add_link(
        self,
        trace_id: str,
        span_id: str,
        attributes: Optional[Dict[str, Any]] = None
    ):
        link = SpanLink(
            trace_id=trace_id,
            span_id=span_id,
            attributes=attributes or {}
        )
        self.links.append(link)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'trace_id': self.trace_id,
            'span_id': self.span_id,
            'parent_span_id': self.parent_span_id,
            'name': self.name,
            'kind': self.kind.value,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'status': self.status.value,
            'status_description': self.status_description,
            'attributes': self.attributes,
            'events': [
                {
                    'name': e.name,
                    'timestamp': e.timestamp.isoformat(),
                    'attributes': e.attributes
                }
                for e in self.events
            ],
            'links': [
                {
                    'trace_id': l.trace_id,
                    'span_id': l.span_id,
                    'attributes': l.attributes
                }
                for l in self.links
            ],
            'service_name': self.service_name,
            'resource': self.resource,
            'duration_ms': (
                (self.end_time - self.start_time).total_seconds() * 1000
                if self.end_time else None
            )
        }

@dataclass
class TraceContext:
    trace_id: str
    span_id: str
    trace_flags: int = 1
    trace_state: Optional[str] = None
    
    def to_header(self) -> str:
        return f"00-{self.trace_id}-{self.span_id}-{self.trace_flags:02x}"
    
    @classmethod
    def from_header(cls, header: str) -> Optional['TraceContext']:
        parts = header.split('-')
        if len(parts) != 4 or parts[0] != '00':
            return None
        
        try:
            trace_flags = int(parts[3], 16)
        except ValueError:
            return None
        
        return cls(
            trace_id=parts[1],
            span_id=parts[2],
            trace_flags=trace_flags
        )

class Tracer:
    """追踪器 - 单例模式"""
    
    _instance: Optional['Tracer'] = None
    _lock: threading.Lock = threading.Lock()
    
    def __new__(cls) -> 'Tracer':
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
        self._service_name = "food_delivery_service"
        self._active_spans: Dict[str, Span] = {}
        self._completed_spans: List[Span] = []
        self._max_completed_spans = 10000
        
        self._exporters: List[Callable[[List[Span]], None]] = []
        self._processors: List[Callable[[Span], Span]] = []
        
        self._sampler: Callable[[str], bool] = lambda _: True
        
        self._local = threading.local()
        
        self._initialized = True
    
    def set_service_name(self, name: str):
        self._service_name = name
    
    def set_sampler(self, sampler: Callable[[str], bool]):
        self._sampler = sampler
    
    def add_exporter(self, exporter: Callable[[List[Span]], None]):
        with self._lock:
            self._exporters.append(exporter)
    
    def add_processor(self, processor: Callable[[Span], Span]):
        with self._lock:
            self._processors.append(processor)
    
    def start_span(
        self,
        name: str,
        kind: SpanKind = SpanKind.INTERNAL,
        parent_context: Optional[TraceContext] = None,
        attributes: Optional[Dict[str, Any]] = None,
        links: Optional[List[SpanLink]] = None,
        resource: str = "unknown"
    ) -> Span:
        trace_id: str
        parent_span_id: Optional[str] = None
        
        if parent_context:
            trace_id = parent_context.trace_id
            parent_span_id = parent_context.span_id
        elif hasattr(self._local, 'current_span') and self._local.current_span:
            trace_id = self._local.current_span.trace_id
            parent_span_id = self._local.current_span.span_id
        else:
            trace_id = self._generate_trace_id()
        
        if not self._sampler(trace_id):
            dummy_span = Span(
                trace_id=trace_id,
                span_id=self._generate_span_id(),
                parent_span_id=parent_span_id,
                name=name,
                kind=kind,
                start_time=datetime.now(),
                service_name=self._service_name,
                resource=resource
            )
            return dummy_span
        
        span_id = self._generate_span_id()
        
        span = Span(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            name=name,
            kind=kind,
            start_time=datetime.now(),
            attributes=attributes or {},
            links=links or [],
            service_name=self._service_name,
            resource=resource
        )
        
        with self._lock:
            self._active_spans[span_id] = span
        
        return span
    
    def end_span(self, span: Span):
        if span.end_time is not None:
            return
        
        span.end()
        
        with self._lock:
            if span.span_id in self._active_spans:
                del self._active_spans[span.span_id]
            
            processed_span = span
            for processor in self._processors:
                try:
                    processed_span = processor(processed_span)
                except Exception as e:
                    print(f"[Tracer] Processor error: {e}")
            
            self._completed_spans.append(processed_span)
            
            if len(self._completed_spans) > self._max_completed_spans:
                self._completed_spans = self._completed_spans[-self._max_completed_spans // 2:]
    
    def get_current_context(self) -> Optional[TraceContext]:
        if hasattr(self._local, 'current_span') and self._local.current_span:
            return TraceContext(
                trace_id=self._local.current_span.trace_id,
                span_id=self._local.current_span.span_id
            )
        return None
    
    @contextmanager
    def span(
        self,
        name: str,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Optional[Dict[str, Any]] = None,
        resource: str = "unknown"
    ):
        span = self.start_span(name, kind, attributes=attributes, resource=resource)
        previous_span = getattr(self._local, 'current_span', None)
        self._local.current_span = span
        
        try:
            yield span
            span.set_status(SpanStatus.OK)
        except Exception as e:
            span.set_status(SpanStatus.ERROR, str(e))
            span.add_event("exception", attributes={
                'exception.type': type(e).__name__,
                'exception.message': str(e)
            })
            raise
        finally:
            self.end_span(span)
            self._local.current_span = previous_span
    
    def trace_function(self, name: Optional[str] = None, kind: SpanKind = SpanKind.INTERNAL):
        def decorator(func: Callable) -> Callable:
            @wraps(func)
            def wrapper(*args, **kwargs):
                span_name = name or f"{func.__module__}.{func.__name__}"
                with self.span(span_name, kind, resource=func.__name__):
                    return func(*args, **kwargs)
            return wrapper
        return decorator
    
    def export_spans(self) -> int:
        with self._lock:
            if not self._completed_spans:
                return 0
            
            spans_to_export = list(self._completed_spans)
            self._completed_spans = []
        
        exported_count = 0
        for exporter in self._exporters:
            try:
                exporter(spans_to_export)
                exported_count += len(spans_to_export)
            except Exception as e:
                print(f"[Tracer] Exporter error: {e}")
        
        return exported_count
    
    def get_active_span_count(self) -> int:
        with self._lock:
            return len(self._active_spans)
    
    def get_completed_span_count(self) -> int:
        with self._lock:
            return len(self._completed_spans)
    
    def get_trace_statistics(self) -> Dict[str, Any]:
        with self._lock:
            total_spans = len(self._completed_spans)
            
            if total_spans == 0:
                return {
                    'total_traces': 0,
                    'total_spans': 0,
                    'avg_duration_ms': 0,
                    'error_rate': 0.0
                }
            
            trace_ids = set()
            total_duration = 0.0
            error_count = 0
            
            for span in self._completed_spans:
                trace_ids.add(span.trace_id)
                if span.end_time:
                    total_duration += (span.end_time - span.start_time).total_seconds() * 1000
                if span.status == SpanStatus.ERROR:
                    error_count += 1
            
            return {
                'total_traces': len(trace_ids),
                'total_spans': total_spans,
                'avg_duration_ms': total_duration / total_spans,
                'error_rate': error_count / total_spans if total_spans > 0 else 0.0,
                'active_spans': len(self._active_spans)
            }
    
    def _generate_trace_id(self) -> str:
        return uuid.uuid4().hex
    
    def _generate_span_id(self) -> str:
        return uuid.uuid4().hex[:16]
    
    def clear(self):
        with self._lock:
            self._active_spans.clear()
            self._completed_spans.clear()

def get_tracer() -> Tracer:
    return Tracer()

def create_console_exporter() -> Callable[[List[Span]], None]:
    def exporter(spans: List[Span]):
        for span in spans:
            print(f"[Trace] {span.to_dict()}")
    return exporter

def create_sampler(rate: float = 1.0) -> Callable[[str], bool]:
    def sampler(trace_id: str) -> bool:
        if rate >= 1.0:
            return True
        if rate <= 0.0:
            return False
        
        hash_value = int(trace_id[:8], 16)
        return (hash_value % 10000) / 10000.0 < rate
    
    return sampler
