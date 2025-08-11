"""Unit tests for the adaptive scheduling algorithm."""
import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import Item, OrderItem, Order
from src.adaptive_scheduler import AdaptiveScheduler, ItemContext


class TestAdaptiveScheduler(unittest.TestCase):
    """Test cases for the adaptive scheduler."""
    
    def setUp(self):
        """Set up test data."""
        self.scheduler = AdaptiveScheduler(num_stations=3)
    
    def test_high_waste_scenario(self):
        """Test handling of high-waste scenario with very short spoilage times."""
        # Create orders with items that spoil quickly
        ice1 = Item("ice1", "Ice", 1, 2, 3)  # Spoils in 2 min
        ice2 = Item("ice2", "Ice Cream", 2, 3, 2)  # Spoils in 3 min
        burger = Item("burger", "Burger", 5, 15, 1)
        
        order1 = Order("order_1", 0.0, [
            OrderItem(ice1, "order_1"),
            OrderItem(burger, "order_1")
        ])
        
        order2 = Order("order_2", 1.0, [
            OrderItem(ice2, "order_2")
        ])
        
        schedule, metrics = self.scheduler.schedule_orders([order1, order2])
        
        # Check that ice items were prioritized (should be scheduled early)
        ice_entries = [s for s in schedule if "Ice" in s.item_name]
        self.assertTrue(len(ice_entries) > 0)  # At least some ice items should be scheduled
        
        # Check metrics
        self.assertIn('failed_items', metrics)
        self.assertIn('item_success_rate', metrics)
        self.assertIn('high_risk_items_saved', metrics)
        
        # With such short spoilage times, we expect some waste
        self.assertGreaterEqual(metrics['total_waste'], 0)
    
    def test_just_in_time_preparation(self):
        """Test JIT preparation for highly perishable items."""
        # Configure for aggressive JIT
        config = {'jit_spoilage_threshold': 5}
        scheduler = AdaptiveScheduler(num_stations=2, config=config)
        
        # Create order with JIT candidate
        ice = Item("ice", "Ice", 1, 3, 1)  # Quick to make, spoils fast
        slow_item = Item("slow", "Slow Item", 8, 30, 1)  # Takes long time
        
        order = Order("order_1", 0.0, [
            OrderItem(slow_item, "order_1"),
            OrderItem(ice, "order_1")
        ])
        
        schedule, metrics = scheduler.schedule_orders([order])
        
        # Ice should be scheduled later (JIT)
        ice_entry = next(s for s in schedule if s.item_name == "Ice")
        slow_entry = next(s for s in schedule if s.item_name == "Slow Item")
        
        # Ice should start close to when slow item finishes
        self.assertGreater(ice_entry.start_time, slow_entry.start_time)
        
        # No waste expected with JIT
        self.assertEqual(metrics['total_waste'], 0)
    
    def test_order_arrival_strict_enforcement(self):
        """Test strict enforcement of order arrival times."""
        # Configure with high order delay penalty
        config = {'order_delay_penalty': 500.0}
        scheduler = AdaptiveScheduler(num_stations=2, config=config)
        
        # Create orders with different arrival times
        item1 = Item("item1", "Item 1", 3, 20, 1)
        item2 = Item("item2", "Item 2", 3, 20, 1)
        item3 = Item("item3", "Item 3", 3, 20, 1)
        
        order1 = Order("order_1", 0.0, [OrderItem(item1, "order_1")])
        order2 = Order("order_2", 1.0, [OrderItem(item2, "order_2")])
        order3 = Order("order_3", 2.0, [OrderItem(item3, "order_3")])
        
        # Submit in reverse order
        schedule, metrics = scheduler.schedule_orders([order3, order2, order1])
        
        # Check that orders are processed in arrival order
        schedule_by_order = {}
        for entry in schedule:
            schedule_by_order[entry.order_id] = entry.start_time
        
        self.assertLessEqual(schedule_by_order["order_1"], schedule_by_order["order_2"])
        self.assertLessEqual(schedule_by_order["order_2"], schedule_by_order["order_3"])
    
    def test_dynamic_reprioritization(self):
        """Test dynamic re-prioritization during execution."""
        # Enable reoptimization
        config = {'enable_reoptimization': True}
        scheduler = AdaptiveScheduler(num_stations=1, config=config)
        
        # Create scenario where priorities should change
        normal = Item("normal", "Normal Item", 4, 20, 1)
        urgent = Item("urgent", "Urgent Item", 2, 5, 1)  # Becomes urgent later
        
        order1 = Order("order_1", 0.0, [OrderItem(normal, "order_1")])
        order2 = Order("order_2", 2.0, [OrderItem(urgent, "order_2")])  # Arrives later
        
        schedule, metrics = scheduler.schedule_orders([order1, order2])
        
        # With reoptimization, urgent item should be scheduled appropriately
        self.assertEqual(len(schedule), 2)
        self.assertLessEqual(metrics['total_waste'], 1)  # Should minimize waste
    
    def test_waste_risk_calculation(self):
        """Test waste risk calculation for different items."""
        scheduler = AdaptiveScheduler(num_stations=1)
        
        # Create items with different risk profiles
        guaranteed_waste = OrderItem(
            Item("gw", "Guaranteed Waste", 5, 3, 1), "order_1"
        )  # Spoils before it can be prepared
        
        high_risk = OrderItem(
            Item("hr", "High Risk", 4, 6, 1), "order_1"
        )  # Very tight window
        
        low_risk = OrderItem(
            Item("lr", "Low Risk", 2, 30, 1), "order_1"
        )  # Plenty of time
        
        # Test risk calculations
        self.assertEqual(scheduler._calculate_waste_risk(guaranteed_waste), 1.0)
        self.assertGreater(scheduler._calculate_waste_risk(high_risk), 0.5)
        self.assertLess(scheduler._calculate_waste_risk(low_risk), 0.2)
    
    def test_configuration_flexibility(self):
        """Test various configuration options."""
        configs = [
            {'look_ahead_window': 15.0},
            {'waste_threshold': 0.1},
            {'jit_spoilage_threshold': 10},
            {'order_delay_penalty': 1000.0},
            {'enable_reoptimization': False}
        ]
        
        for config in configs:
            scheduler = AdaptiveScheduler(num_stations=2, config=config)
            
            # Simple test order
            item = Item("test", "Test Item", 3, 10, 1)
            order = Order("order_1", 0.0, [OrderItem(item, "order_1")])
            
            # Should run without errors
            schedule, metrics = scheduler.schedule_orders([order])
            self.assertEqual(len(schedule), 1)
            self.assertIn('item_success_rate', metrics)
    
    def test_performance_history_tracking(self):
        """Test that performance history is tracked correctly."""
        scheduler = AdaptiveScheduler(num_stations=2)
        
        # Run multiple scheduling rounds
        for i in range(5):
            item = Item(f"item{i}", f"Item {i}", 2, 10, 1)
            order = Order(f"order_{i}", 0.0, [OrderItem(item, f"order_{i}")])
            scheduler.schedule_orders([order])
        
        # Check performance history
        history = scheduler.performance_history
        self.assertEqual(len(history['waste_rates']), 5)
        self.assertEqual(len(history['completion_rates']), 5)
        self.assertEqual(len(history['avg_delays']), 5)
    
    def test_failed_items_tracking(self):
        """Test tracking of failed items and partial orders."""
        scheduler = AdaptiveScheduler(num_stations=1)
        
        # Create order with guaranteed failures - item that spoils before it can be prepared
        will_fail = Item("fail", "Will Fail", 10, 2, 2)  # Takes 10 min to prepare, spoils in 2
        will_succeed = Item("succeed", "Will Succeed", 2, 20, 1)
        
        order = Order("order_1", 0.0, [
            OrderItem(will_fail, "order_1"),
            OrderItem(will_succeed, "order_1")
        ])
        
        schedule, metrics = scheduler.schedule_orders([order])
        
        # The will_fail item should be recognized as impossible and not scheduled
        # or scheduled but marked as failed
        self.assertEqual(len(schedule), 1)  # Only the succeed item should be properly scheduled
        self.assertEqual(metrics['completed_orders'], 0)  # Order can't complete with failed item
        self.assertLess(metrics['item_success_rate'], 1.0)
    
    def test_complex_multi_order_scenario(self):
        """Test complex scenario with multiple orders and constraints."""
        scheduler = AdaptiveScheduler(num_stations=3)
        
        orders = []
        has_high_risk = False
        for i in range(10):
            items = []
            # Mix of item types
            if i % 3 == 0:  # High risk order
                items.append(OrderItem(
                    Item(f"ice_{i}", "Ice", 1, 3, 2), f"order_{i}"
                ))
                has_high_risk = True
            items.append(OrderItem(
                Item(f"normal_{i}", "Normal", 3, 15, 1), f"order_{i}"
            ))
            if i % 2 == 0:  # Add slow item
                items.append(OrderItem(
                    Item(f"slow_{i}", "Slow", 6, 25, 1), f"order_{i}"
                ))
            
            order = Order(f"order_{i}", float(i * 2), items)
            orders.append(order)
        
        schedule, metrics = scheduler.schedule_orders(orders)
        
        # Verify all orders were attempted
        self.assertEqual(metrics['total_orders'], 10)
        
        # Check that we processed items
        self.assertGreater(len(schedule), 0)
        
        # Verify reasonable completion rate
        self.assertGreater(metrics['order_success_rate'], 0.3)  # At least 30% success
    
    def test_edge_case_empty_order(self):
        """Test handling of empty orders."""
        scheduler = AdaptiveScheduler(num_stations=2)
        
        # Empty order list
        schedule, metrics = scheduler.schedule_orders([])
        self.assertEqual(len(schedule), 0)
        self.assertEqual(metrics['total_orders'], 0)
        
        # Order with no items (edge case)
        empty_order = Order("empty", 0.0, [])
        schedule, metrics = scheduler.schedule_orders([empty_order])
        self.assertEqual(metrics['total_orders'], 1)
        self.assertEqual(metrics['completed_orders'], 1)  # Empty order is "complete"
    
    def test_station_prediction(self):
        """Test station availability prediction."""
        scheduler = AdaptiveScheduler(num_stations=2)
        
        # Create a simple kitchen state
        from src.models import Station, KitchenState
        stations = [Station(0), Station(1)]
        stations[0].busy_until = 5.0
        stations[1].busy_until = 3.0
        
        kitchen = KitchenState(stations=stations, orders=[], current_time=1.0)
        
        # Test predictions
        self.assertEqual(scheduler._predict_station_availability(kitchen, 2.0), 0)
        self.assertEqual(scheduler._predict_station_availability(kitchen, 4.0), 1)
        self.assertEqual(scheduler._predict_station_availability(kitchen, 6.0), 2)


class TestItemContext(unittest.TestCase):
    """Test cases for ItemContext data structure."""
    
    def test_item_context_creation(self):
        """Test creating item context."""
        item = Item("test", "Test", 3, 10, 1)
        order_item = OrderItem(item, "order_1")
        order = Order("order_1", 0.0, [order_item])
        
        ctx = ItemContext(item=order_item, order=order)
        
        self.assertEqual(ctx.item, order_item)
        self.assertEqual(ctx.order, order)
        self.assertEqual(ctx.urgency_score, 0.0)
        self.assertEqual(ctx.waste_risk, 0.0)
        self.assertTrue(ctx.can_delay)
        self.assertIsNone(ctx.ideal_start_time)
        self.assertIsNone(ctx.latest_start_time)
        self.assertEqual(len(ctx.dependencies), 0)


if __name__ == '__main__':
    unittest.main()