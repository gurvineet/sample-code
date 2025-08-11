# Deep Dive Interview Scenarios

## Overview
This document prepares for potential real-time requirements that may be introduced during the deep dive interview, with implementation strategies for each.

## Scenario 1: Handle Rush Hour Surge
**New Requirement**: "Orders triple during lunch rush (11:30 AM - 1:30 PM). How would you adapt?"

### Quick Solution (5-10 minutes)
```python
class RushHourScheduler(AdvancedScheduler):
    def __init__(self, num_stations: int, rush_hours: List[Tuple[float, float]]):
        super().__init__(num_stations)
        self.rush_hours = rush_hours
    
    def _calculate_priority(self, item: OrderItem, current_time: float) -> float:
        base_priority = super()._calculate_priority(item, current_time)
        
        # Check if we're in rush hour
        in_rush = any(start <= current_time <= end for start, end in self.rush_hours)
        
        if in_rush:
            # Prioritize quick items during rush
            if item.item.preparation_time <= 3:  # Quick items
                base_priority -= 500  # Higher priority
            
            # Deprioritize items with very short spoilage
            if item.item.spoilage_time < 5:
                base_priority += 200  # Lower priority
        
        return base_priority
```

### Discussion Points
- Batch similar items together during rush
- Pre-prepare items with longer shelf life
- Dynamic station allocation (more stations for popular items)
- Predictive ordering based on historical data

## Scenario 2: VIP/Priority Orders
**New Requirement**: "Some orders are from VIP customers and must be completed ASAP"

### Quick Solution (5-10 minutes)
```python
@dataclass
class Order:
    order_id: str
    arrival_time: float
    items: List[OrderItem]
    completion_time: Optional[float] = None
    priority_level: int = 0  # 0=normal, 1=priority, 2=VIP
    
class PriorityAwareScheduler(AdvancedScheduler):
    def _calculate_priority(self, item: OrderItem, current_time: float) -> float:
        base_priority = super()._calculate_priority(item, current_time)
        
        # Find the order this item belongs to
        order = next(o for o in self.orders if o.order_id == item.order_id)
        
        # Adjust based on order priority
        priority_boost = {
            0: 0,      # Normal
            1: -1000,  # Priority
            2: -5000   # VIP
        }
        
        return base_priority + priority_boost[order.priority_level]
```

### Discussion Points
- Separate queues for VIP orders
- Reserved stations for high-priority orders
- SLA tracking for different customer tiers
- Fairness considerations (prevent starvation of normal orders)

## Scenario 3: Multi-Station Items
**New Requirement**: "Some items like pizza need oven + prep station"

### Quick Solution (10-15 minutes)
```python
@dataclass
class Item:
    item_id: str
    name: str
    preparation_time: int
    spoilage_time: int
    quantity: int
    required_stations: List[str] = field(default_factory=lambda: ["prep"])
    
class MultiStationScheduler(KitchenScheduler):
    def __init__(self, station_types: Dict[int, str]):
        self.station_types = station_types  # {0: "prep", 1: "prep", 2: "oven"}
        super().__init__(len(station_types))
    
    def _can_prepare_item(self, station_id: int, item: Item) -> bool:
        station_type = self.station_types[station_id]
        return station_type in item.required_stations
    
    def _assign_item_to_stations(self, item: OrderItem, available_stations: List[Station]):
        required_types = item.item.required_stations
        assigned_stations = []
        
        for req_type in required_types:
            # Find available station of required type
            for station in available_stations:
                if self.station_types[station.station_id] == req_type:
                    assigned_stations.append(station)
                    available_stations.remove(station)
                    break
        
        return assigned_stations if len(assigned_stations) == len(required_types) else None
```

### Discussion Points
- Resource scheduling algorithms (like job shop scheduling)
- Dependency management between preparation steps
- Pipeline optimization for multi-stage items
- Equipment maintenance windows

## Scenario 4: Real-Time Order Modifications
**New Requirement**: "Customers can modify orders up to 5 minutes after placing"

### Quick Solution (10-15 minutes)
```python
class ModifiableOrder(Order):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.modification_deadline = self.arrival_time + 5.0
        self.modifications = []
    
    def can_modify(self, current_time: float) -> bool:
        return current_time <= self.modification_deadline

class DynamicScheduler(AdvancedScheduler):
    def handle_order_modification(self, order_id: str, modifications: Dict, 
                                 current_time: float) -> bool:
        order = next((o for o in self.orders if o.order_id == order_id), None)
        if not order or not order.can_modify(current_time):
            return False
        
        # Check which items are already being prepared
        items_in_progress = [
            item for item in order.items 
            if item.status in [ItemStatus.PREPARING, ItemStatus.PREPARED]
        ]
        
        if items_in_progress:
            # Can only modify items not yet started
            return self._apply_partial_modifications(order, modifications)
        else:
            # Full modification possible
            return self._apply_full_modifications(order, modifications)
```

### Discussion Points
- Compensation for wasted prepared items
- Communication system to alert stations
- Modification history tracking
- Impact on scheduling optimization

## Scenario 5: Equipment Failures
**New Requirement**: "How do you handle a station breaking down mid-service?"

### Quick Solution (5-10 minutes)
```python
class ResilientScheduler(AdvancedScheduler):
    def handle_station_failure(self, station_id: int, current_time: float):
        failed_station = self.kitchen.stations[station_id]
        
        # 1. Mark station as unavailable
        failed_station.busy_until = float('inf')
        
        # 2. Rescue item being prepared
        if failed_station.current_item:
            rescued_item = failed_station.current_item
            rescued_item.status = ItemStatus.PENDING
            
            # Add back to queue with high priority
            self._add_urgent_item(rescued_item)
        
        # 3. Rebalance load
        self._rebalance_pending_items()
        
        # 4. Alert about increased completion times
        self._calculate_impact_metrics()
```

### Discussion Points
- Redundancy strategies
- Graceful degradation
- Priority-based item reassignment
- Real-time capacity planning

## Scenario 6: Batch Optimization
**New Requirement**: "French fries can be cooked in batches of up to 5 portions"

### Quick Solution (10-15 minutes)
```python
@dataclass
class BatchableItem(Item):
    max_batch_size: int = 1
    batch_prep_time: Dict[int, float] = field(default_factory=dict)
    
    def get_batch_time(self, batch_size: int) -> float:
        if batch_size in self.batch_prep_time:
            return self.batch_prep_time[batch_size]
        # Linear scaling as fallback
        return self.preparation_time * (1 + 0.2 * (batch_size - 1))

class BatchOptimizingScheduler(AdvancedScheduler):
    def _find_batchable_items(self, item_type: str, 
                             time_window: float) -> List[OrderItem]:
        batchable = []
        for order in self.orders:
            for item in order.items:
                if (item.item.name == item_type and 
                    item.status == ItemStatus.PENDING and
                    abs(order.arrival_time - self.kitchen.current_time) <= time_window):
                    batchable.append(item)
        return batchable[:item.item.max_batch_size]  # Limit to max batch
```

### Discussion Points
- Batch vs individual trade-offs
- Freshness considerations
- Order grouping strategies
- Dynamic batch sizing based on demand

## Key Strategies for Real-Time Adaptations

### 1. Modular Design
- Keep core interfaces clean
- Use composition over inheritance
- Strategy pattern for different scenarios

### 2. Quick Prototyping Approach
```python
# Template for rapid feature addition
class QuickFeatureScheduler(BaseScheduler):
    def __init__(self, base_scheduler: KitchenScheduler, feature_config: Dict):
        self.base = base_scheduler
        self.config = feature_config
    
    def schedule_orders(self, orders: List[Order]) -> Tuple[List[ScheduleEntry], dict]:
        # Pre-process based on new feature
        modified_orders = self._apply_feature(orders)
        
        # Use existing scheduler
        result = self.base.schedule_orders(modified_orders)
        
        # Post-process if needed
        return self._enhance_result(result)
```

### 3. Discussion Framework
For each new requirement:
1. **Clarify constraints**: "What are the exact limitations?"
2. **Identify trade-offs**: "Optimizing for X might impact Y"
3. **Propose incremental solution**: "We can start with..."
4. **Discuss scaling**: "For larger scale, we'd need..."
5. **Consider edge cases**: "What happens when..."

### 4. Performance Impact Analysis
Always be ready to discuss:
- Time complexity changes
- Memory usage implications
- Scalability considerations
- Backward compatibility

### 5. Testing Strategy for New Features
```python
def test_new_feature_quickly():
    # 1. Baseline test
    baseline_result = original_scheduler.schedule_orders(test_orders)
    
    # 2. Feature test
    feature_result = enhanced_scheduler.schedule_orders(test_orders)
    
    # 3. Compare metrics
    assert feature_result['specific_metric'] > baseline_result['specific_metric']
    assert feature_result['total_time'] <= baseline_result['total_time'] * 1.1  # Max 10% slower
```

## Communication Tips

1. **Think aloud**: Verbalize your thought process
2. **Ask clarifying questions**: Don't assume requirements
3. **Propose alternatives**: Show flexibility in approach
4. **Acknowledge trade-offs**: Be honest about limitations
5. **Iterate quickly**: Start simple, enhance progressively

## Conclusion
The key to handling real-time adjustments is maintaining a flexible, modular architecture that allows for quick additions while preserving core functionality. Always consider the broader system impact and be prepared to discuss trade-offs openly.