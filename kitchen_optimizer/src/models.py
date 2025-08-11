"""
Data models for the Kitchen Workflow Optimization system.
"""
from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime
from enum import Enum


class ItemStatus(Enum):
    """Status of a food item in the preparation process."""
    PENDING = "pending"
    PREPARING = "preparing"
    PREPARED = "prepared"
    DELIVERED = "delivered"
    SPOILED = "spoiled"


@dataclass
class Item:
    """Represents a food item with its properties."""
    item_id: str
    name: str
    preparation_time: int  # in minutes
    spoilage_time: int  # in minutes
    quantity: int
    
    def __hash__(self):
        return hash(self.item_id)


@dataclass
class OrderItem:
    """Represents an item within an order."""
    item: Item
    order_id: str
    status: ItemStatus = ItemStatus.PENDING
    preparation_start_time: Optional[float] = None
    preparation_end_time: Optional[float] = None
    
    def __hash__(self):
        return hash((self.item.item_id, self.order_id))
    
    def __eq__(self, other):
        if not isinstance(other, OrderItem):
            return False
        return self.item.item_id == other.item.item_id and self.order_id == other.order_id
    
    @property
    def spoilage_deadline(self) -> Optional[float]:
        """Calculate when this item will spoil after preparation."""
        if self.preparation_end_time is not None:
            return self.preparation_end_time + self.item.spoilage_time
        return None
    
    def is_spoiled(self, current_time: float) -> bool:
        """Check if the item has spoiled at the given time."""
        if self.preparation_end_time is None:
            return False
        return current_time > self.spoilage_deadline


@dataclass
class Order:
    """Represents a customer order."""
    order_id: str
    arrival_time: float  # in minutes from start
    items: List[OrderItem]
    completion_time: Optional[float] = None
    
    def is_ready(self) -> bool:
        """Check if all items in the order are prepared and not spoiled."""
        return all(
            item.status in [ItemStatus.PREPARED, ItemStatus.DELIVERED]
            for item in self.items
        )
    
    def get_pending_items(self) -> List[OrderItem]:
        """Get items that still need to be prepared."""
        return [item for item in self.items if item.status == ItemStatus.PENDING]


@dataclass
class Station:
    """Represents a preparation station in the kitchen."""
    station_id: int
    current_item: Optional[OrderItem] = None
    busy_until: float = 0.0
    
    def __hash__(self):
        return hash(self.station_id)
    
    def __eq__(self, other):
        if not isinstance(other, Station):
            return False
        return self.station_id == other.station_id
    
    def is_available(self, current_time: float) -> bool:
        """Check if the station is available at the given time."""
        return current_time >= self.busy_until
    
    def assign_item(self, item: OrderItem, start_time: float):
        """Assign an item to this station."""
        self.current_item = item
        self.busy_until = start_time + item.item.preparation_time
        item.status = ItemStatus.PREPARING
        item.preparation_start_time = start_time


@dataclass
class ScheduleEntry:
    """Represents an entry in the preparation schedule."""
    station_id: int
    order_id: str
    item_name: str
    start_time: float
    end_time: float
    
    def to_dict(self):
        """Convert to dictionary for JSON serialization."""
        return {
            "station_id": self.station_id,
            "order_id": self.order_id,
            "item_name": self.item_name,
            "start_time": self.start_time,
            "end_time": self.end_time
        }


@dataclass
class KitchenState:
    """Represents the current state of the kitchen."""
    stations: List[Station]
    orders: List[Order]
    current_time: float = 0.0
    schedule: List[ScheduleEntry] = field(default_factory=list)
    total_waste: int = 0
    
    def get_available_stations(self) -> List[Station]:
        """Get all currently available stations."""
        return [s for s in self.stations if s.is_available(self.current_time)]
    
    def update_stations(self):
        """Update station states and mark completed items."""
        for station in self.stations:
            if (station.current_item and 
                station.busy_until <= self.current_time):
                # Mark item as prepared
                item = station.current_item
                item.status = ItemStatus.PREPARED
                item.preparation_end_time = station.busy_until
                station.current_item = None
    
    def check_spoilage(self):
        """Check for spoiled items and update waste count."""
        for order in self.orders:
            for item in order.items:
                if (item.status == ItemStatus.PREPARED and 
                    item.is_spoiled(self.current_time)):
                    item.status = ItemStatus.SPOILED
                    self.total_waste += item.item.quantity
    
    def advance_time(self, new_time: float):
        """Advance the simulation time and update states."""
        self.current_time = new_time
        self.update_stations()
        self.check_spoilage()