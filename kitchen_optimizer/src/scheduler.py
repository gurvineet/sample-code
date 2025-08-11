"""
Core scheduling algorithm for kitchen workflow optimization.
"""
from typing import List, Tuple, Optional
from heapq import heappush, heappop
from .models import (
    Order, OrderItem, Station, KitchenState, ScheduleEntry, ItemStatus
)


class KitchenScheduler:
    """
    Implements the scheduling algorithm for optimizing kitchen workflows.
    
    The algorithm uses a priority-based approach considering:
    - Spoilage deadlines (items with shorter spoilage times get higher priority)
    - Order arrival times (earlier orders get priority)
    - Preparation times (shorter prep times can be scheduled to fill gaps)
    """
    
    def __init__(self, num_stations: int):
        self.num_stations = num_stations
    
    def schedule_orders(self, orders: List[Order]) -> Tuple[List[ScheduleEntry], dict]:
        """
        Schedule all orders and return the optimized schedule with metrics.
        
        Args:
            orders: List of orders to schedule
            
        Returns:
            Tuple of (schedule entries, metrics dictionary)
        """
        # Initialize kitchen state
        stations = [Station(station_id=i) for i in range(self.num_stations)]
        kitchen = KitchenState(stations=stations, orders=orders)
        
        # Sort orders by arrival time
        orders.sort(key=lambda o: o.arrival_time)
        
        # Priority queue for scheduling decisions (priority, counter, item)
        item_queue = []
        item_counter = 0  # Counter to ensure unique heap entries
        
        # Track which orders have been processed
        order_index = 0
        
        # Main scheduling loop
        while order_index < len(orders) or item_queue or self._has_active_stations(kitchen):
            # Add newly arrived orders to the queue
            while (order_index < len(orders) and 
                   orders[order_index].arrival_time <= kitchen.current_time):
                order = orders[order_index]
                for item in order.items:
                    priority = self._calculate_priority(item, kitchen.current_time)
                    heappush(item_queue, (priority, item_counter, item))
                    item_counter += 1
                order_index += 1
            
            # Try to assign items to available stations
            available_stations = kitchen.get_available_stations()
            
            while available_stations and item_queue:
                priority, counter, item = heappop(item_queue)
                
                # Skip if already being prepared or prepared
                if item.status != ItemStatus.PENDING:
                    continue
                
                # Assign to the first available station
                station = available_stations.pop(0)
                station.assign_item(item, kitchen.current_time)
                
                # Add to schedule
                schedule_entry = ScheduleEntry(
                    station_id=station.station_id,
                    order_id=item.order_id,
                    item_name=item.item.name,
                    start_time=kitchen.current_time,
                    end_time=station.busy_until
                )
                kitchen.schedule.append(schedule_entry)
            
            # Find next time event (station completion or order arrival)
            next_time = self._get_next_event_time(kitchen, orders, order_index)
            
            if next_time is None:
                break
                
            # Advance time and update states
            kitchen.advance_time(next_time)
            
            # Check for completed orders
            self._check_completed_orders(kitchen)
        
        # Calculate final metrics
        metrics = self._calculate_metrics(kitchen)
        
        return kitchen.schedule, metrics
    
    def _calculate_priority(self, item: OrderItem, current_time: float) -> float:
        """
        Calculate priority for an item. Lower values = higher priority.
        
        Factors considered:
        1. Spoilage urgency: items with shorter spoilage times get priority
        2. Order age: older orders get priority
        3. Preparation time: shorter prep times can fill gaps better
        """
        # Base priority on spoilage time (shorter = more urgent)
        spoilage_urgency = 1.0 / (item.item.spoilage_time + 1)
        
        # Factor in how long the order has been waiting
        # We'll extract arrival time from the parent order later
        
        # Combine factors (weights can be tuned)
        priority = (
            -spoilage_urgency * 100 +  # Most important: prevent spoilage
            item.item.preparation_time * 0.01  # Slight preference for shorter tasks
        )
        
        return priority
    
    def _has_active_stations(self, kitchen: KitchenState) -> bool:
        """Check if any stations are currently preparing items."""
        return any(station.current_item is not None for station in kitchen.stations)
    
    def _get_next_event_time(self, kitchen: KitchenState, orders: List[Order], 
                           order_index: int) -> Optional[float]:
        """Find the time of the next event (station completion or order arrival)."""
        next_times = []
        
        # Check station completion times
        for station in kitchen.stations:
            if station.current_item and station.busy_until > kitchen.current_time:
                next_times.append(station.busy_until)
        
        # Check next order arrival
        if order_index < len(orders):
            next_times.append(orders[order_index].arrival_time)
        
        return min(next_times) if next_times else None
    
    def _check_completed_orders(self, kitchen: KitchenState):
        """Check and mark orders that are ready for delivery."""
        for order in kitchen.orders:
            if order.completion_time is None and order.is_ready():
                # Mark all items as delivered
                for item in order.items:
                    if item.status == ItemStatus.PREPARED:
                        item.status = ItemStatus.DELIVERED
                
                order.completion_time = kitchen.current_time
    
    def _calculate_metrics(self, kitchen: KitchenState) -> dict:
        """Calculate performance metrics."""
        # Calculate average completion time
        completion_times = []
        for order in kitchen.orders:
            if order.completion_time is not None:
                completion_times.append(order.completion_time - order.arrival_time)
        
        avg_completion_time = (
            sum(completion_times) / len(completion_times) 
            if completion_times else 0
        )
        
        # Count completed orders
        completed_orders = sum(1 for o in kitchen.orders if o.completion_time is not None)
        
        # Calculate station utilization
        total_busy_time = sum(
            entry.end_time - entry.start_time 
            for entry in kitchen.schedule
        )
        total_available_time = kitchen.current_time * self.num_stations
        utilization = (
            total_busy_time / total_available_time 
            if total_available_time > 0 else 0
        )
        
        return {
            "total_waste": kitchen.total_waste,
            "average_completion_time": avg_completion_time,
            "completed_orders": completed_orders,
            "total_orders": len(kitchen.orders),
            "station_utilization": utilization,
            "total_time": kitchen.current_time
        }


class AdvancedScheduler(KitchenScheduler):
    """
    Advanced scheduler with improved heuristics for better optimization.
    """
    
    def _calculate_priority(self, item: OrderItem, current_time: float) -> float:
        """
        Enhanced priority calculation considering more factors.
        """
        # Calculate effective spoilage window
        prep_time = item.item.preparation_time
        spoilage_time = item.item.spoilage_time
        effective_window = spoilage_time - prep_time
        
        # Extract arrival time from order_id if it contains it
        try:
            if '_' in item.order_id:
                arrival_time = float(item.order_id.split('_')[1])
            else:
                arrival_time = 0.0
        except (ValueError, IndexError):
            arrival_time = 0.0
        
        # Urgency increases as we approach the point of no return
        time_since_arrival = max(current_time - arrival_time, 0)
        time_until_must_start = effective_window - time_since_arrival
        urgency = 1.0 / max(time_until_must_start, 0.1)
        
        # Combine factors
        priority = (
            -urgency * 1000 +           # Most critical: prevent spoilage
            arrival_time * 10 +         # Maintain order sequence
            prep_time * 0.1            # Slight preference for quick items
        )
        
        return priority
    
    def schedule_orders(self, orders: List[Order]) -> Tuple[List[ScheduleEntry], dict]:
        """
        Override to add order ID parsing for arrival times.
        """
        # Ensure order IDs contain arrival time information
        for i, order in enumerate(orders):
            if '_' not in order.order_id:
                order.order_id = f"order_{order.arrival_time}"
        
        return super().schedule_orders(orders)