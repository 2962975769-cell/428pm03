"""
服务容器模块
实现服务依赖注入、服务生命周期管理、服务解耦
"""

from datetime import datetime
from typing import Dict, Any, Optional, List, Type, Callable, TypeVar, Generic
from dataclasses import dataclass, field
from enum import Enum
import threading
from abc import ABC, abstractmethod
from collections import defaultdict
import inspect

T = TypeVar('T')

class ServiceLifetime(Enum):
    """服务生命周期"""
    SINGLETON = "singleton"
    TRANSIENT = "transient"
    SCOPED = "scoped"

@dataclass
class ServiceDescriptor:
    """服务描述符"""
    service_type: Type
    implementation_type: Optional[Type]
    factory: Optional[Callable]
    lifetime: ServiceLifetime
    instance: Optional[Any] = None
    dependencies: List[str] = field(default_factory=list)
    lazy: bool = True

@dataclass
class Scope:
    """服务范围"""
    scope_id: str
    created_at: datetime
    services: Dict[str, Any] = field(default_factory=dict)
    parent_scope: Optional['Scope'] = None

class ServiceRegistry:
    """服务注册表"""
    
    def __init__(self):
        self._lock = threading.RLock()
        self._descriptors: Dict[str, ServiceDescriptor] = {}
        self._type_to_name: Dict[Type, str] = {}
    
    def register(
        self,
        name: str,
        service_type: Type,
        implementation_type: Optional[Type] = None,
        factory: Optional[Callable] = None,
        lifetime: ServiceLifetime = ServiceLifetime.SINGLETON,
        dependencies: Optional[List[str]] = None,
        lazy: bool = True
    ):
        with self._lock:
            descriptor = ServiceDescriptor(
                service_type=service_type,
                implementation_type=implementation_type or service_type,
                factory=factory,
                lifetime=lifetime,
                dependencies=dependencies or [],
                lazy=lazy
            )
            
            self._descriptors[name] = descriptor
            self._type_to_name[service_type] = name
            
            if not lazy and lifetime == ServiceLifetime.SINGLETON:
                pass
    
    def get_descriptor(self, name: str) -> Optional[ServiceDescriptor]:
        with self._lock:
            return self._descriptors.get(name)
    
    def get_name_by_type(self, service_type: Type) -> Optional[str]:
        with self._lock:
            return self._type_to_name.get(service_type)
    
    def list_services(self) -> List[str]:
        with self._lock:
            return list(self._descriptors.keys())

class ServiceContainer:
    """服务容器 - 实现依赖注入"""
    
    _instance: Optional['ServiceContainer'] = None
    _lock: threading.Lock = threading.Lock()
    
    def __new__(cls) -> 'ServiceContainer':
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
        self._registry = ServiceRegistry()
        self._singletons: Dict[str, Any] = {}
        self._scopes: Dict[str, Scope] = {}
        self._current_scope: Optional[Scope] = None
        
        self._initialized = True
    
    def register(
        self,
        name: str,
        service_type: Type,
        implementation_type: Optional[Type] = None,
        factory: Optional[Callable] = None,
        lifetime: ServiceLifetime = ServiceLifetime.SINGLETON,
        dependencies: Optional[List[str]] = None,
        lazy: bool = True
    ) -> 'ServiceContainer':
        self._registry.register(
            name=name,
            service_type=service_type,
            implementation_type=implementation_type,
            factory=factory,
            lifetime=lifetime,
            dependencies=dependencies,
            lazy=lazy
        )
        
        if not lazy and lifetime == ServiceLifetime.SINGLETON:
            self.get(name)
        
        return self
    
    def register_singleton(
        self,
        name: str,
        service_type: Type,
        implementation_type: Optional[Type] = None,
        factory: Optional[Callable] = None,
        dependencies: Optional[List[str]] = None
    ) -> 'ServiceContainer':
        return self.register(
            name=name,
            service_type=service_type,
            implementation_type=implementation_type,
            factory=factory,
            lifetime=ServiceLifetime.SINGLETON,
            dependencies=dependencies,
            lazy=True
        )
    
    def register_transient(
        self,
        name: str,
        service_type: Type,
        implementation_type: Optional[Type] = None,
        factory: Optional[Callable] = None,
        dependencies: Optional[List[str]] = None
    ) -> 'ServiceContainer':
        return self.register(
            name=name,
            service_type=service_type,
            implementation_type=implementation_type,
            factory=factory,
            lifetime=ServiceLifetime.TRANSIENT,
            dependencies=dependencies
        )
    
    def register_scoped(
        self,
        name: str,
        service_type: Type,
        implementation_type: Optional[Type] = None,
        factory: Optional[Callable] = None,
        dependencies: Optional[List[str]] = None
    ) -> 'ServiceContainer':
        return self.register(
            name=name,
            service_type=service_type,
            implementation_type=implementation_type,
            factory=factory,
            lifetime=ServiceLifetime.SCOPED,
            dependencies=dependencies
        )
    
    def register_instance(
        self,
        name: str,
        instance: Any,
        service_type: Optional[Type] = None
    ) -> 'ServiceContainer':
        with self._lock:
            actual_type = service_type or type(instance)
            
            descriptor = ServiceDescriptor(
                service_type=actual_type,
                implementation_type=actual_type,
                factory=None,
                lifetime=ServiceLifetime.SINGLETON,
                instance=instance,
                lazy=False
            )
            
            self._registry._descriptors[name] = descriptor
            self._registry._type_to_name[actual_type] = name
            self._singletons[name] = instance
            
            return self
    
    def get(self, name: str) -> Any:
        with self._lock:
            descriptor = self._registry.get_descriptor(name)
            if not descriptor:
                raise ValueError(f"Service '{name}' is not registered")
            
            if descriptor.lifetime == ServiceLifetime.SINGLETON:
                if name in self._singletons:
                    return self._singletons[name]
                
                instance = self._create_instance(descriptor)
                self._singletons[name] = instance
                descriptor.instance = instance
                return instance
            
            elif descriptor.lifetime == ServiceLifetime.SCOPED:
                if self._current_scope:
                    if name in self._current_scope.services:
                        return self._current_scope.services[name]
                    
                    instance = self._create_instance(descriptor)
                    self._current_scope.services[name] = instance
                    return instance
                else:
                    instance = self._create_instance(descriptor)
                    return instance
            
            else:
                return self._create_instance(descriptor)
    
    def get_by_type(self, service_type: Type[T]) -> T:
        with self._lock:
            name = self._registry.get_name_by_type(service_type)
            if not name:
                raise ValueError(f"Service type '{service_type}' is not registered")
            
            return self.get(name)
    
    def _create_instance(self, descriptor: ServiceDescriptor) -> Any:
        if descriptor.factory:
            dependencies = {}
            for dep_name in descriptor.dependencies:
                dependencies[dep_name] = self.get(dep_name)
            
            return descriptor.factory(**dependencies)
        
        if not descriptor.implementation_type:
            raise ValueError(f"No implementation type or factory for service")
        
        sig = inspect.signature(descriptor.implementation_type.__init__)
        params = list(sig.parameters.values())
        
        if len(params) <= 1:
            return descriptor.implementation_type()
        
        dependencies = {}
        for param in params[1:]:
            if param.name in descriptor.dependencies:
                dependencies[param.name] = self.get(param.name)
            elif param.annotation != inspect.Parameter.empty:
                dep_name = self._registry.get_name_by_type(param.annotation)
                if dep_name:
                    dependencies[param.name] = self.get(dep_name)
        
        return descriptor.implementation_type(**dependencies)
    
    def begin_scope(self, parent_scope: Optional[Scope] = None) -> Scope:
        import uuid
        
        scope = Scope(
            scope_id=str(uuid.uuid4()),
            created_at=datetime.now(),
            parent_scope=parent_scope
        )
        
        with self._lock:
            self._scopes[scope.scope_id] = scope
            self._current_scope = scope
        
        return scope
    
    def end_scope(self, scope_id: str):
        with self._lock:
            if scope_id in self._scopes:
                del self._scopes[scope_id]
            
            if self._current_scope and self._current_scope.scope_id == scope_id:
                self._current_scope = None
    
    @property
    def current_scope(self) -> Optional[Scope]:
        return self._current_scope
    
    def is_registered(self, name: str) -> bool:
        with self._lock:
            return self._registry.get_descriptor(name) is not None
    
    def list_services(self) -> List[str]:
        return self._registry.list_services()
    
    def get_service_info(self, name: str) -> Optional[Dict[str, Any]]:
        descriptor = self._registry.get_descriptor(name)
        if not descriptor:
            return None
        
        is_instance = name in self._singletons
        
        return {
            'name': name,
            'service_type': descriptor.service_type.__name__,
            'implementation_type': descriptor.implementation_type.__name__ if descriptor.implementation_type else None,
            'lifetime': descriptor.lifetime.value,
            'dependencies': descriptor.dependencies,
            'lazy': descriptor.lazy,
            'is_instantiated': is_instance
        }
    
    def clear_singletons(self):
        with self._lock:
            self._singletons.clear()
            for descriptor in self._registry._descriptors.values():
                descriptor.instance = None

def get_service_container() -> ServiceContainer:
    return ServiceContainer()

class ServiceModule(ABC):
    """服务模块基类"""
    
    @abstractmethod
    def configure_services(self, container: ServiceContainer):
        """配置服务"""
        pass

def register_default_services(container: ServiceContainer):
    """注册默认服务"""
    pass
