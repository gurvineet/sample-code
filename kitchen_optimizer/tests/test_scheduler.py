"""Unit tests for the scheduling algorithm."""
import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import Item, OrderItem, Order
from src.scheduler import KitchenScheduler, AdvancedScheduler


class TestKitchenScheduler(unittest.TestCase):
    """Test cases for the basic kitchen scheduler."""
    
    def setUp(self):
        """Set up test data."""
        self.scheduler = KitchenScheduler(num_stations=2)
    
    def test_simple_order(self):
        """Test scheduling a simple single order."""
        item = Item("ff1", "French Fries", 3, 15, 2)
        order_item = OrderItem(item, "order_1")
        order = Order("order_1", 0.0, [order_item])
        
        schedule, metrics = self.scheduler.schedule_orders([order])
        
        # Verify schedule
        self.assertEqual(len(schedule), 1)
        self.assertEqual(schedule[0].item_name, "French Fries")
        self.assertEqual(schedule[0].start_time, 0.0)
        self.assertEqual(schedule[0].end_time, 3.0)
        
        # Verify metrics
        self.assertEqual(metrics["completed_orders"], 1)
        self.assertEqual(metrics["total_waste"], 0)
        self.assertEqual(metrics["average_completion_time"], 3.0)
    
    def test_parallel_preparation(self):
        """Test parallel preparation on multiple stations."""
        item1 = Item("ff1", "French Fries", 3, 15, 2)
        item2 = Item("ks1", "Kale Salad", 5, 30, 1)
        
        order_item1 = OrderItem(item1, "order_1")
        order_item2 = OrderItem(item2, "order_1")
        order = Order("order_1", 0.0, [order_item1, order_item2])
        
        schedule, metrics = self.scheduler.schedule_orders([order])
        
        # Both items should start at time 0 on different stations
        self.assertEqual(len(schedule), 2)
        self.assertEqual(schedule[0].start_time, 0.0)
        self.assertEqual(schedule[1].start_time, 0.0)
        self.assertNotEqual(schedule[0].station_id, schedule[1].station_id)
        
        # Order should complete when longest item is done
        self.assertEqual(metrics["average_completion_time"], 5.0)
    
    def test_spoilage_priority(self):
        """Test that items with shorter spoilage times get priority."""
        # Ice has very short spoilage time
        ice = Item("ice1", "Ice", 1, 3, 1)
        fries = Item("ff1", "French Fries", 3, 15, 1)
        
        order_item1 = OrderItem(ice, "order_1")
        order_item2 = OrderItem(fries, "order_1")
        order = Order("order_1", 0.0, [order_item2, order_item1])  # Fries listed first
        
        schedule, metrics = self.scheduler.schedule_orders([order])
        
        # Ice should be scheduled first due to spoilage urgency
        ice_entry = next(s for s in schedule if s.item_name == "Ice")
        fries_entry = next(s for s in schedule if s.item_name == "French Fries")
        self.assertLessEqual(ice_entry.start_time, fries_entry.start_time)
    
    def test_order_sequencing(self):
        """Test multiple orders are processed in arrival order."""
        item1 = Item("ff1", "French Fries", 3, 15, 1)
        item2 = Item("ff2", "French Fries", 3, 15, 1)
        
        order1 = Order("order_1", 0.0, [OrderItem(item1, "order_1")])
        order2 = Order("order_2", 1.0, [OrderItem(item2, "order_2")])
        
        schedule, metrics = self.scheduler.schedule_orders([order2, order1])  # Reverse order
        
        # Order 1 should still be processed first
        order1_entry = next(s for s in schedule if s.order_id == "order_1")
        order2_entry = next(s for s in schedule if s.order_id == "order_2")
        self.assertLess(order1_entry.start_time, order2_entry.start_time)
    
    def test_station_bottleneck(self):
        """Test handling when stations are the bottleneck."""
        # 3 items but only 1 station
        scheduler = KitchenScheduler(num_stations=1)
        
        items = []
        order_items = []
        for i in range(3):
            item = Item(f"item_{i}", f"Item {i}", 2, 20, 1)
            order_items.append(OrderItem(item, "order_1"))
        
        order = Order("order_1", 0.0, order_items)
        schedule, metrics = scheduler.schedule_orders([order])
        
        # Items should be processed sequentially
        self.assertEqual(len(schedule), 3)
        for i in range(2):
            self.assertEqual(schedule[i].end_time, schedule[i+1].start_time)
        
        # Total time should be sum of all preparation times
        self.assertEqual(metrics["total_time"], 6.0)
    
    def test_spoilage_waste(self):
        """Test that spoiled items are counted as waste."""
        # Create scenario where ice will spoil
        ice = Item("ice1", "Ice", 1, 2, 3)  # Spoils in 2 minutes after prep
        slow_item1 = Item("slow1", "Slow Item 1", 5, 30, 1)  # Takes 5 minutes
        slow_item2 = Item("slow2", "Slow Item 2", 5, 30, 1)  # Takes 5 minutes
        
        # Single station forces sequential processing
        scheduler = KitchenScheduler(num_stations=1)
        
        order = Order("order_1", 0.0, [
            OrderItem(ice, "order_1"),  # Ice prepared first
            OrderItem(slow_item1, "order_1"),
            OrderItem(slow_item2, "order_1")
        ])
        
        schedule, metrics = scheduler.schedule_orders([order])
        
        # Ice prepared at t=1, spoils at t=3
        # Order completes when all items done at t=11
        # Ice will have spoiled by then
        self.assertEqual(metrics["total_waste"], 3)  # 3 units of ice spoiled
    
    def test_empty_orders(self):
        """Test handling empty order list."""
        schedule, metrics = self.scheduler.schedule_orders([])
        
        self.assertEqual(len(schedule), 0)
        self.assertEqual(metrics["completed_orders"], 0)
        self.assertEqual(metrics["total_orders"], 0)
        self.assertEqual(metrics["total_waste"], 0)
    
    def test_high_volume(self):
        """Test handling high volume of orders."""
        orders = []
        for i in range(20):
            items = []
            for j in range(5):
                item = Item(f"item_{i}_{j}", f"Item {i}-{j}", 2, 20, 1)
                items.append(OrderItem(item, f"order_{i}"))
            
            order = Order(f"order_{i}", float(i), items)
            orders.append(order)
        
        schedule, metrics = self.scheduler.schedule_orders(orders)
        
        # All orders should be completed
        self.assertEqual(metrics["completed_orders"], 20)
        self.assertEqual(len(schedule), 100)  # 20 orders * 5 items


class TestAdvancedScheduler(unittest.TestCase):
    """Test cases for the advanced scheduler."""
    
    def setUp(self):
        """Set up test data."""
        self.scheduler = AdvancedScheduler(num_stations=3)
    
    def test_order_id_parsing(self):
        """Test that advanced scheduler handles order IDs correctly."""
        item = Item("ff1", "French Fries", 3, 15, 1)
        order = Order("custom_order", 5.0, [OrderItem(item, "custom_order")])
        
        schedule, metrics = self.scheduler.schedule_orders([order])
        
        # Should handle custom order IDs
        self.assertEqual(len(schedule), 1)
        self.assertEqual(metrics["completed_orders"], 1)
    
    def test_improved_priority(self):
        """Test that advanced scheduler has better priority calculation."""
        # Create a complex scenario
        ice = Item("ice1", "Ice", 1, 5, 1)  # Quick but spoils in 5 min (enough time)
        fries = Item("ff1", "French Fries", 3, 15, 1)  # Medium
        salad = Item("ks1", "Kale Salad", 5, 30, 1)  # Slow but lasts long
        
        order = Order("order_1", 0.0, [
            OrderItem(salad, "order_1"),
            OrderItem(fries, "order_1"),
            OrderItem(ice, "order_1")
        ])
        
        schedule, metrics = self.scheduler.schedule_orders([order])
        
        # Ice should be prioritized despite being listed last
        ice_start = next(s for s in schedule if s.item_name == "Ice").start_time
        salad_start = next(s for s in schedule if s.item_name == "Kale Salad").start_time
        
        # With 3 stations, all should start at time 0
        self.assertEqual(ice_start, 0.0)
        # Ice prepared at t=1, order completes at t=5, ice spoils at t=6, so no waste
        self.assertEqual(metrics["total_waste"], 0)


class TestEdgeCases(unittest.TestCase):
    """Test edge cases and error conditions."""
    
    def test_zero_prep_time(self):
        """Test items with zero preparation time."""
        scheduler = KitchenScheduler(num_stations=1)
        item = Item("instant", "Instant Item", 0, 10, 1)
        order = Order("order_1", 0.0, [OrderItem(item, "order_1")])
        
        schedule, metrics = scheduler.schedule_orders([order])
        
        # Should handle zero prep time
        self.assertEqual(len(schedule), 1)
        self.assertEqual(schedule[0].start_time, 0.0)
        self.assertEqual(schedule[0].end_time, 0.0)
    
    def test_very_short_spoilage(self):
        """Test items that spoil almost immediately."""
        scheduler = KitchenScheduler(num_stations=1)
        
        # Item that spoils before it can be prepared
        item1 = Item("impossible", "Impossible Item", 5, 1, 1)  # Takes 5 min, spoils in 1
        item2 = Item("normal", "Normal Item", 2, 10, 1)
        
        order = Order("order_1", 0.0, [
            OrderItem(item1, "order_1"),
            OrderItem(item2, "order_1")
        ])
        
        schedule, metrics = scheduler.schedule_orders([order])
        
        # Should still attempt to prepare both items
        self.assertEqual(len(schedule), 2)
    
    def test_concurrent_arrivals(self):
        """Test multiple orders arriving at the same time."""
        scheduler = KitchenScheduler(num_stations=2)
        
        orders = []
        for i in range(3):
            item = Item(f"item_{i}", f"Item {i}", 3, 20, 1)
            order = Order(f"order_{i}", 0.0, [OrderItem(item, f"order_{i}")])
            orders.append(order)
        
        schedule, metrics = scheduler.schedule_orders(orders)
        
        # First two orders should start immediately
        starting_at_zero = sum(1 for s in schedule if s.start_time == 0.0)
        self.assertEqual(starting_at_zero, 2)
        
        # Third order should wait
        self.assertTrue(any(s.start_time > 0 for s in schedule))


if __name__ == '__main__':
    unittest.main()