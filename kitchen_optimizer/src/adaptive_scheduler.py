"""
Adaptive scheduling algorithm with look-ahead strategies and dynamic re-prioritization.

This module implements advanced scheduling techniques to minimize waste in high-waste
scenarios, especially for items with very short spoilage times.
"""

from typing import List, Tuple, Optional, Dict, Set
from heapq import heappush, heappop
from dataclasses import dataclass, field
from collections import defaultdict
import math

from .models import (
    Order, OrderItem, Station, KitchenState, ScheduleEntry, ItemStatus, Item
)
from .scheduler import KitchenScheduler


@dataclass
class ItemContext:
    """Extended context for an item including look-ahead information."""
    item: OrderItem
    order: Order
    urgency_score: float = 0.0
    waste_risk: float = 0.0
    can_delay: bool = True
    ideal_start_time: Optional[float] = None
    latest_start_time: Optional[float] = None
    dependencies: List[OrderItem] = field(default_factory=list)


class AdaptiveScheduler(KitchenScheduler):
    """
    Advanced scheduler with adaptive strategies for waste minimization.
    
    Features:
    - Look-ahead window for anticipating future bottlenecks
    - Dynamic re-prioritization based on real-time conditions
    - Just-in-time preparation for highly perishable items
    - Order arrival time strict enforcement
    - Adaptive threshold adjustments based on performance
    """
    
    def __init__(self, num_stations: int, config: Optional[Dict] = None):
        super().__init__(num_stations)
        
        # Configuration with defaults
        self.config = config or {}
        self.look_ahead_window = self.config.get('look_ahead_window', 10.0)  # minutes
        self.waste_threshold = self.config.get('waste_threshold', 0.2)  # 20% waste tolerance
        self.jit_spoilage_threshold = self.config.get('jit_spoilage_threshold', 5)  # minutes
        self.order_delay_penalty = self.config.get('order_delay_penalty', 100.0)
        self.enable_reoptimization = self.config.get('enable_reoptimization', True)
        
        # Performance tracking for adaptive behavior
        self.performance_history = {
            'waste_rates': [],
            'completion_rates': [],
            'avg_delays': []
        }
        
        # Metrics for failed orders
        self.failed_items = []
        self.partial_orders = []
        self.impossible_items = []  # Items that can't be prepared without spoiling
    
    def schedule_orders(self, orders: List[Order]) -> Tuple[List[ScheduleEntry], dict]:
        """
        Schedule orders with adaptive strategies.
        """
        # Initialize kitchen state
        stations = [Station(station_id=i) for i in range(self.num_stations)]
        kitchen = KitchenState(stations=stations, orders=orders)
        
        # Sort orders by arrival time (strict enforcement)
        orders.sort(key=lambda o: o.arrival_time)
        
        # Analyze all items for context
        item_contexts = self._analyze_items(orders)
        
        # Check for empty orders at the start
        self._check_completed_orders(kitchen)
        
        # Main scheduling loop with dynamic adjustments
        scheduled_items = set()
        order_index = 0
        reoptimization_counter = 0
        
        # Process initial orders that arrive at time 0
        while (order_index < len(orders) and 
               orders[order_index].arrival_time <= kitchen.current_time):
            order_index += 1
        
        # Main loop - continue while there are unprocessed orders or pending items
        while True:
            # Dynamic re-optimization check
            if self.enable_reoptimization and reoptimization_counter % 5 == 0:
                self._reoptimize_schedule(kitchen, item_contexts, scheduled_items)
            
            # Get items ready for scheduling
            ready_items = self._get_ready_items(
                kitchen, item_contexts, scheduled_items, order_index
            )
            
            # Schedule items on available stations
            available_stations = kitchen.get_available_stations()
            assignments = self._assign_items_to_stations(
                ready_items, available_stations, kitchen.current_time
            )
            
            # Apply assignments
            for item_ctx, station in assignments:
                self._schedule_item(item_ctx, station, kitchen)
                scheduled_items.add(item_ctx.item)
            
            # Check if we're done
            if not self._has_pending_items(kitchen, scheduled_items) and order_index >= len(orders):
                break
            
            # Find next event time
            next_time = self._get_next_event_time(kitchen, orders, order_index)
            if next_time is None and not self._has_active_stations(kitchen):
                # No more events and no active stations - we're done
                break
            
            # If we have a next time, advance to it
            if next_time is not None:
                kitchen.advance_time(next_time)
                self._check_completed_orders(kitchen)
                self._track_failed_items(kitchen)
                
                # Process newly arrived orders
                while (order_index < len(orders) and 
                       orders[order_index].arrival_time <= kitchen.current_time):
                    order_index += 1
            
            reoptimization_counter += 1
        
        # Final metrics calculation
        metrics = self._calculate_enhanced_metrics(kitchen)
        
        # Update performance history for adaptation
        self._update_performance_history(metrics)
        
        return kitchen.schedule, metrics
    
    def _analyze_items(self, orders: List[Order]) -> Dict[str, ItemContext]:
        """
        Analyze all items to create extended context with look-ahead information.
        """
        contexts = {}
        
        for order in orders:
            order_items = list(order.items)
            
            for i, item in enumerate(order_items):
                ctx = ItemContext(item=item, order=order)
                
                # Calculate waste risk based on spoilage time
                ctx.waste_risk = self._calculate_waste_risk(item)
                
                # Determine if item qualifies for just-in-time preparation
                if item.item.spoilage_time <= self.jit_spoilage_threshold:
                    ctx.can_delay = True
                    # Calculate ideal start time (just before order completion)
                    other_prep_times = [
                        oi.item.preparation_time for oi in order_items if oi != item
                    ]
                    max_other_time = max(other_prep_times) if other_prep_times else 0
                    
                    # For JIT items, ideal start time should ensure they're ready when longest item is done
                    if max_other_time > 0:
                        ctx.ideal_start_time = (
                            order.arrival_time + max_other_time - item.item.preparation_time
                        )
                    else:
                        # Single item order or fastest item - schedule immediately
                        ctx.ideal_start_time = order.arrival_time
                else:
                    ctx.can_delay = False
                    ctx.ideal_start_time = order.arrival_time
                
                # Calculate latest possible start time to avoid spoilage
                ctx.latest_start_time = self._calculate_latest_start_time(item, order)
                
                # Track dependencies (other items in same order)
                ctx.dependencies = [oi for oi in order_items if oi != item]
                
                # Initial urgency score
                ctx.urgency_score = self._calculate_urgency(ctx, order.arrival_time)
                
                contexts[f"{order.order_id}_{item.item.item_id}"] = ctx
        
        return contexts
    
    def _calculate_waste_risk(self, item: OrderItem) -> float:
        """
        Calculate the risk of waste for an item (0.0 to 1.0).
        """
        prep_time = item.item.preparation_time
        spoilage_time = item.item.spoilage_time
        
        # Risk increases as spoilage time approaches preparation time
        if spoilage_time <= prep_time:
            return 1.0  # Guaranteed waste
        
        buffer_time = spoilage_time - prep_time
        # Use exponential decay for risk calculation
        risk = math.exp(-buffer_time / 5.0)  # 5 minute decay constant
        
        return min(risk, 1.0)
    
    def _calculate_latest_start_time(self, item: OrderItem, order: Order) -> float:
        """
        Calculate the latest time an item can start preparation without spoiling.
        """
        # Estimate when order will be delivered (conservative estimate)
        max_prep_time = max(oi.item.preparation_time for oi in order.items)
        estimated_delivery = order.arrival_time + max_prep_time + 2.0  # 2 min buffer
        
        # Work backwards from delivery time
        latest_ready_time = estimated_delivery
        latest_start = latest_ready_time - item.item.preparation_time
        
        # Ensure we don't start before order arrives
        return max(latest_start, order.arrival_time)
    
    def _calculate_urgency(self, ctx: ItemContext, current_time: float) -> float:
        """
        Calculate dynamic urgency score for an item.
        """
        # Base urgency from waste risk
        urgency = ctx.waste_risk * 1000
        
        # Order age factor (strict enforcement)
        order_age = max(current_time - ctx.order.arrival_time, 0)
        urgency += order_age * self.order_delay_penalty
        
        # Time pressure factor
        if ctx.latest_start_time:
            time_pressure = 1.0 / max(ctx.latest_start_time - current_time, 0.1)
            urgency += time_pressure * 100
        
        # Just-in-time adjustment
        if ctx.can_delay and ctx.ideal_start_time:
            if current_time < ctx.ideal_start_time:
                # Reduce urgency if we're too early
                early_penalty = (ctx.ideal_start_time - current_time) * 10
                urgency -= early_penalty
        
        return urgency
    
    def _get_ready_items(
        self, 
        kitchen: KitchenState, 
        contexts: Dict[str, ItemContext],
        scheduled_items: Set[OrderItem],
        arrived_orders: int
    ) -> List[ItemContext]:
        """
        Get items that are ready to be scheduled with look-ahead consideration.
        """
        ready_items = []
        current_time = kitchen.current_time
        
        # Look at all pending items from arrived orders
        for order_idx, order in enumerate(kitchen.orders[:arrived_orders]):
            for item in order.items:
                if item in scheduled_items or item.status != ItemStatus.PENDING:
                    continue
                
                ctx_key = f"{order.order_id}_{item.item.item_id}"
                if ctx_key not in contexts:
                    continue
                
                ctx = contexts[ctx_key]
                
                # Update urgency score dynamically
                ctx.urgency_score = self._calculate_urgency(ctx, current_time)
                
                # Check for impossible items (guaranteed to spoil)
                if ctx.waste_risk >= 1.0 and item not in self.impossible_items:
                    self.impossible_items.append(item)
                    item.status = ItemStatus.SPOILED  # Mark as spoiled immediately
                    continue
                
                # Check if item should be scheduled now
                should_schedule = self._should_schedule_now(ctx, current_time, kitchen)
                
                if should_schedule:
                    ready_items.append(ctx)
        
        # Sort by urgency (higher urgency first)
        ready_items.sort(key=lambda x: -x.urgency_score)
        
        return ready_items
    
    def _should_schedule_now(
        self, 
        ctx: ItemContext, 
        current_time: float,
        kitchen: KitchenState
    ) -> bool:
        """
        Determine if an item should be scheduled now based on various factors.
        """
        # Don't schedule items that are guaranteed to spoil
        if ctx.waste_risk >= 1.0:
            return False
        
        # Always schedule if we're approaching latest start time
        if ctx.latest_start_time and current_time >= ctx.latest_start_time - 0.5:
            return True
        
        # For JIT items, check if it's the ideal time
        if ctx.can_delay and ctx.ideal_start_time:
            if current_time < ctx.ideal_start_time - 1.0:
                # Too early, but check if stations will be busy later
                future_availability = self._predict_station_availability(
                    kitchen, ctx.ideal_start_time
                )
                if future_availability < 1:
                    # No stations will be available later, schedule now
                    return True
                # Only delay if we're significantly early
                return False
        
        # For high-risk items, schedule ASAP
        if ctx.waste_risk > 0.7:
            return True
        
        # For normal items, schedule if order has arrived
        return current_time >= ctx.order.arrival_time
    
    def _predict_station_availability(
        self, 
        kitchen: KitchenState, 
        future_time: float
    ) -> int:
        """
        Predict how many stations will be available at a future time.
        """
        available_count = 0
        for station in kitchen.stations:
            if station.busy_until <= future_time:
                available_count += 1
        return available_count
    
    def _assign_items_to_stations(
        self,
        items: List[ItemContext],
        stations: List[Station],
        current_time: float
    ) -> List[Tuple[ItemContext, Station]]:
        """
        Optimally assign items to available stations.
        """
        assignments = []
        used_stations = set()
        
        for item_ctx in items:
            if not stations or len(used_stations) >= len(stations):
                break
            
            # Find best station for this item
            best_station = None
            best_score = float('-inf')
            
            for station in stations:
                if station in used_stations:
                    continue
                
                # Score based on station efficiency and item characteristics
                score = self._score_station_assignment(item_ctx, station, current_time)
                
                if score > best_score:
                    best_score = score
                    best_station = station
            
            if best_station:
                assignments.append((item_ctx, best_station))
                used_stations.add(best_station)
        
        return assignments
    
    def _score_station_assignment(
        self,
        item_ctx: ItemContext,
        station: Station,
        current_time: float
    ) -> float:
        """
        Score a potential station assignment.
        """
        score = 0.0
        
        # Prefer stations that will be free sooner
        wait_time = max(station.busy_until - current_time, 0)
        score -= wait_time * 10
        
        # Bonus for urgent items on immediately available stations
        if wait_time == 0 and item_ctx.urgency_score > 500:
            score += 100
        
        return score
    
    def _schedule_item(
        self,
        item_ctx: ItemContext,
        station: Station,
        kitchen: KitchenState
    ):
        """
        Schedule an item on a station and update the kitchen state.
        """
        item = item_ctx.item
        start_time = max(kitchen.current_time, station.busy_until)
        
        station.assign_item(item, start_time)
        
        schedule_entry = ScheduleEntry(
            station_id=station.station_id,
            order_id=item.order_id,
            item_name=item.item.name,
            start_time=start_time,
            end_time=station.busy_until
        )
        kitchen.schedule.append(schedule_entry)
    
    def _reoptimize_schedule(
        self,
        kitchen: KitchenState,
        contexts: Dict[str, ItemContext],
        scheduled_items: Set[OrderItem]
    ):
        """
        Dynamically reoptimize the schedule based on current conditions.
        """
        # Update urgency scores for all pending items
        for ctx in contexts.values():
            if ctx.item not in scheduled_items and ctx.item.status == ItemStatus.PENDING:
                ctx.urgency_score = self._calculate_urgency(ctx, kitchen.current_time)
        
        # Adjust thresholds based on current waste rate
        current_waste_rate = (
            kitchen.total_waste / len(scheduled_items) 
            if scheduled_items else 0
        )
        
        if current_waste_rate > self.waste_threshold:
            # Increase aggressiveness for JIT items
            self.jit_spoilage_threshold *= 1.1
    
    def _track_failed_items(self, kitchen: KitchenState):
        """
        Track items that failed (spoiled) for metrics.
        """
        for order in kitchen.orders:
            failed_in_order = []
            for item in order.items:
                if item.status == ItemStatus.SPOILED and item not in self.failed_items:
                    self.failed_items.append(item)
                    failed_in_order.append(item)
            
            # Track partial orders (orders with some failed items)
            if failed_in_order and order not in self.partial_orders:
                self.partial_orders.append(order)
    
    def _calculate_enhanced_metrics(self, kitchen: KitchenState) -> dict:
        """
        Calculate comprehensive metrics including failure analysis.
        """
        base_metrics = super()._calculate_metrics(kitchen)
        
        # Additional metrics
        total_items = sum(len(order.items) for order in kitchen.orders)
        failed_items_count = len(self.failed_items) + len(self.impossible_items)
        
        # Order completion rates
        fully_completed = 0
        partially_completed = 0
        failed_orders = 0
        
        for order in kitchen.orders:
            if order.completion_time is not None:
                if order in self.partial_orders:
                    partially_completed += 1
                else:
                    fully_completed += 1
            else:
                # Check if all items failed
                all_failed = all(
                    item.status == ItemStatus.SPOILED or item in self.impossible_items
                    for item in order.items
                )
                if all_failed:
                    failed_orders += 1
                elif any(item.status == ItemStatus.SPOILED or item in self.impossible_items 
                        for item in order.items):
                    partially_completed += 1
        
        # Success rate calculation
        item_success_rate = (total_items - failed_items_count) / total_items if total_items > 0 else 0
        order_success_rate = fully_completed / len(kitchen.orders) if kitchen.orders else 0
        
        # Enhanced metrics
        enhanced_metrics = {
            **base_metrics,
            'failed_items': failed_items_count,
            'item_success_rate': item_success_rate,
            'order_success_rate': order_success_rate,
            'fully_completed_orders': fully_completed,
            'partially_completed_orders': partially_completed,
            'failed_orders': failed_orders,
            'partial_orders': len(self.partial_orders),
            'average_waste_per_order': kitchen.total_waste / len(kitchen.orders) if kitchen.orders else 0,
            'high_risk_items_saved': self._count_saved_high_risk_items(kitchen),
            'impossible_items': len(self.impossible_items),
        }
        
        return enhanced_metrics
    
    def _count_saved_high_risk_items(self, kitchen: KitchenState) -> int:
        """
        Count high-risk items that were successfully delivered.
        """
        saved_count = 0
        for order in kitchen.orders:
            for item in order.items:
                if item.status == ItemStatus.DELIVERED:
                    # Calculate risk for this item
                    risk = self._calculate_waste_risk(item)
                    if risk > 0.7:
                        saved_count += 1
        return saved_count
    
    def _update_performance_history(self, metrics: dict):
        """
        Update performance history for adaptive behavior.
        """
        self.performance_history['waste_rates'].append(
            metrics.get('average_waste_per_order', 0)
        )
        self.performance_history['completion_rates'].append(
            metrics.get('order_success_rate', 0)
        )
        self.performance_history['avg_delays'].append(
            metrics.get('average_completion_time', 0)
        )
        
        # Keep only recent history (last 20 runs)
        for key in self.performance_history:
            if len(self.performance_history[key]) > 20:
                self.performance_history[key].pop(0)
    
    def _has_pending_items(self, kitchen: KitchenState, scheduled_items: Set[OrderItem]) -> bool:
        """
        Check if there are pending items or active stations.
        """
        # Check for active stations
        if self._has_active_stations(kitchen):
            return True
        
        # Check for unscheduled items in arrived orders
        for order in kitchen.orders:
            if order.arrival_time <= kitchen.current_time:
                for item in order.items:
                    if item not in scheduled_items and item.status == ItemStatus.PENDING:
                        return True
        
        return False

    def _check_completed_orders(self, kitchen: KitchenState):
        """Check and mark orders that are ready for delivery."""
        for order in kitchen.orders:
            if order.completion_time is None:
                # Handle empty orders as automatically complete
                if not order.items:
                    order.completion_time = kitchen.current_time
                elif order.is_ready():
                    # Mark all items as delivered
                    for item in order.items:
                        if item.status == ItemStatus.PREPARED:
                            item.status = ItemStatus.DELIVERED
                    
                    order.completion_time = kitchen.current_time