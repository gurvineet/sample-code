"""Unit tests for data models."""
import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import Item, OrderItem, Order, Station, ItemStatus, KitchenState


class TestItem(unittest.TestCase):
    """Test cases for Item model."""
    
    def test_item_creation(self):
        """Test creating an item."""
        item = Item(
            item_id="ff1",
            name="French Fries",
            preparation_time=3,
            spoilage_time=15,
            quantity=2
        )
        self.assertEqual(item.item_id, "ff1")
        self.assertEqual(item.name, "French Fries")
        self.assertEqual(item.preparation_time, 3)
        self.assertEqual(item.spoilage_time, 15)
        self.assertEqual(item.quantity, 2)
    
    def test_item_hash(self):
        """Test item hashing for use in sets/dicts."""
        item1 = Item("ff1", "French Fries", 3, 15, 2)
        item2 = Item("ff1", "French Fries", 3, 15, 2)
        item3 = Item("ks1", "Kale Salad", 5, 30, 1)
        
        self.assertEqual(hash(item1), hash(item2))
        self.assertNotEqual(hash(item1), hash(item3))


class TestOrderItem(unittest.TestCase):
    """Test cases for OrderItem model."""
    
    def setUp(self):
        """Set up test data."""
        self.item = Item("ice1", "Ice", 1, 5, 3)
        self.order_item = OrderItem(self.item, "order_1")
    
    def test_initial_status(self):
        """Test initial status is pending."""
        self.assertEqual(self.order_item.status, ItemStatus.PENDING)
    
    def test_spoilage_deadline(self):
        """Test spoilage deadline calculation."""
        # Before preparation
        self.assertIsNone(self.order_item.spoilage_deadline)
        
        # After preparation
        self.order_item.preparation_end_time = 10.0
        self.assertEqual(self.order_item.spoilage_deadline, 15.0)  # 10 + 5
    
    def test_is_spoiled(self):
        """Test spoilage checking."""
        # Not prepared yet
        self.assertFalse(self.order_item.is_spoiled(20.0))
        
        # Just prepared
        self.order_item.preparation_end_time = 10.0
        self.assertFalse(self.order_item.is_spoiled(14.9))
        
        # Spoiled
        self.assertTrue(self.order_item.is_spoiled(15.1))


class TestOrder(unittest.TestCase):
    """Test cases for Order model."""
    
    def setUp(self):
        """Set up test data."""
        item1 = Item("ff1", "French Fries", 3, 15, 2)
        item2 = Item("ks1", "Kale Salad", 5, 30, 1)
        
        self.order_item1 = OrderItem(item1, "order_1")
        self.order_item2 = OrderItem(item2, "order_1")
        
        self.order = Order(
            order_id="order_1",
            arrival_time=0.0,
            items=[self.order_item1, self.order_item2]
        )
    
    def test_order_creation(self):
        """Test creating an order."""
        self.assertEqual(self.order.order_id, "order_1")
        self.assertEqual(self.order.arrival_time, 0.0)
        self.assertEqual(len(self.order.items), 2)
        self.assertIsNone(self.order.completion_time)
    
    def test_is_ready(self):
        """Test order readiness checking."""
        # Initially not ready
        self.assertFalse(self.order.is_ready())
        
        # One item prepared
        self.order_item1.status = ItemStatus.PREPARED
        self.assertFalse(self.order.is_ready())
        
        # Both items prepared
        self.order_item2.status = ItemStatus.PREPARED
        self.assertTrue(self.order.is_ready())
        
        # One item spoiled
        self.order_item1.status = ItemStatus.SPOILED
        self.assertFalse(self.order.is_ready())
    
    def test_get_pending_items(self):
        """Test getting pending items."""
        pending = self.order.get_pending_items()
        self.assertEqual(len(pending), 2)
        
        self.order_item1.status = ItemStatus.PREPARING
        pending = self.order.get_pending_items()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0], self.order_item2)


class TestStation(unittest.TestCase):
    """Test cases for Station model."""
    
    def setUp(self):
        """Set up test data."""
        self.station = Station(station_id=0)
        self.item = Item("ff1", "French Fries", 3, 15, 2)
        self.order_item = OrderItem(self.item, "order_1")
    
    def test_station_creation(self):
        """Test creating a station."""
        self.assertEqual(self.station.station_id, 0)
        self.assertIsNone(self.station.current_item)
        self.assertEqual(self.station.busy_until, 0.0)
    
    def test_is_available(self):
        """Test station availability checking."""
        self.assertTrue(self.station.is_available(0.0))
        self.assertTrue(self.station.is_available(10.0))
        
        self.station.busy_until = 5.0
        self.assertFalse(self.station.is_available(4.9))
        self.assertTrue(self.station.is_available(5.0))
    
    def test_assign_item(self):
        """Test assigning an item to a station."""
        self.station.assign_item(self.order_item, 2.0)
        
        self.assertEqual(self.station.current_item, self.order_item)
        self.assertEqual(self.station.busy_until, 5.0)  # 2 + 3
        self.assertEqual(self.order_item.status, ItemStatus.PREPARING)
        self.assertEqual(self.order_item.preparation_start_time, 2.0)


class TestKitchenState(unittest.TestCase):
    """Test cases for KitchenState model."""
    
    def setUp(self):
        """Set up test data."""
        self.stations = [Station(i) for i in range(3)]
        
        # Create orders
        item1 = Item("ff1", "French Fries", 3, 15, 2)
        item2 = Item("ice1", "Ice", 1, 5, 3)
        
        order_item1 = OrderItem(item1, "order_1")
        order_item2 = OrderItem(item2, "order_1")
        
        self.order = Order("order_1", 0.0, [order_item1, order_item2])
        self.kitchen = KitchenState(self.stations, [self.order])
    
    def test_kitchen_creation(self):
        """Test creating kitchen state."""
        self.assertEqual(len(self.kitchen.stations), 3)
        self.assertEqual(len(self.kitchen.orders), 1)
        self.assertEqual(self.kitchen.current_time, 0.0)
        self.assertEqual(self.kitchen.total_waste, 0)
    
    def test_get_available_stations(self):
        """Test getting available stations."""
        available = self.kitchen.get_available_stations()
        self.assertEqual(len(available), 3)
        
        # Make one station busy
        self.stations[0].busy_until = 5.0
        available = self.kitchen.get_available_stations()
        self.assertEqual(len(available), 2)
    
    def test_update_stations(self):
        """Test updating station states."""
        order_item = self.order.items[0]
        self.stations[0].assign_item(order_item, 0.0)
        
        # Before completion time
        self.kitchen.current_time = 2.0
        self.kitchen.update_stations()
        self.assertEqual(order_item.status, ItemStatus.PREPARING)
        
        # After completion time
        self.kitchen.current_time = 3.0
        self.kitchen.update_stations()
        self.assertEqual(order_item.status, ItemStatus.PREPARED)
        self.assertEqual(order_item.preparation_end_time, 3.0)
        self.assertIsNone(self.stations[0].current_item)
    
    def test_check_spoilage(self):
        """Test checking for spoiled items."""
        ice_item = self.order.items[1]
        ice_item.status = ItemStatus.PREPARED
        ice_item.preparation_end_time = 2.0
        
        # Not spoiled yet
        self.kitchen.current_time = 6.9
        self.kitchen.check_spoilage()
        self.assertEqual(ice_item.status, ItemStatus.PREPARED)
        self.assertEqual(self.kitchen.total_waste, 0)
        
        # Spoiled
        self.kitchen.current_time = 7.1
        self.kitchen.check_spoilage()
        self.assertEqual(ice_item.status, ItemStatus.SPOILED)
        self.assertEqual(self.kitchen.total_waste, 3)  # quantity = 3


if __name__ == '__main__':
    unittest.main()