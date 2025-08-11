#!/usr/bin/env python3
"""
Benchmarking suite for the Kitchen Workflow Optimization System.

This script compares the performance of different scheduling algorithms
across various scenarios and workloads.
"""

import json
import time
import sys
from pathlib import Path
from typing import List, Dict, Any
import statistics

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.models import Order, OrderItem, Item
from src.scheduler import KitchenScheduler, AdvancedScheduler
from src.adaptive_scheduler import AdaptiveScheduler
from src.io_handler import InputParser


class BenchmarkScenario:
    """Represents a test scenario for benchmarking."""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.orders: List[Order] = []
        self.num_stations = 3
    
    def generate_orders(self):
        """Generate orders for the scenario. Override in subclasses."""
        raise NotImplementedError


class HighWasteScenario(BenchmarkScenario):
    """Scenario with many items that have very short spoilage times."""
    
    def __init__(self):
        super().__init__(
            "High Waste", 
            "Many items with very short spoilage times (ice, sushi, etc.)"
        )
    
    def generate_orders(self):
        """Generate orders with high-waste items."""
        self.orders = []
        for i in range(20):
            items = []
            
            # Always include a very perishable item
            items.append(OrderItem(
                Item(f"ice_{i}", "Ice", 1, 2 + (i % 2), 3),
                f"order_{i}"
            ))
            
            # Add some medium perishable items
            if i % 2 == 0:
                items.append(OrderItem(
                    Item(f"sushi_{i}", "Sushi", 4, 6, 2),
                    f"order_{i}"
                ))
            
            # Add a normal item
            items.append(OrderItem(
                Item(f"burger_{i}", "Burger", 5, 20, 1),
                f"order_{i}"
            ))
            
            order = Order(f"order_{i}", float(i * 0.5), items)
            self.orders.append(order)


class HighVolumeScenario(BenchmarkScenario):
    """Scenario with a large number of orders arriving rapidly."""
    
    def __init__(self):
        super().__init__(
            "High Volume",
            "100 orders arriving within a short time window"
        )
        self.num_stations = 5
    
    def generate_orders(self):
        """Generate high volume of orders."""
        self.orders = []
        for i in range(100):
            items = []
            
            # Vary item count
            item_count = 1 + (i % 4)
            for j in range(item_count):
                prep_time = 2 + (j % 5)
                spoil_time = prep_time * 5 + (i % 10)
                
                items.append(OrderItem(
                    Item(f"item_{i}_{j}", f"Item {i}-{j}", prep_time, spoil_time, 1),
                    f"order_{i}"
                ))
            
            # Orders arrive in bursts
            arrival_time = (i // 10) * 2.0 + (i % 10) * 0.1
            order = Order(f"order_{i}", arrival_time, items)
            self.orders.append(order)


class MixedComplexityScenario(BenchmarkScenario):
    """Scenario with mixed item complexities and constraints."""
    
    def __init__(self):
        super().__init__(
            "Mixed Complexity",
            "Mix of simple and complex orders with varying constraints"
        )
    
    def generate_orders(self):
        """Generate orders with mixed complexity."""
        self.orders = []
        
        # Pattern: Simple -> Complex -> Rush -> Normal
        patterns = [
            # Simple orders (single item, plenty of time)
            lambda i: [OrderItem(Item(f"simple_{i}", "Simple", 3, 30, 1), f"order_{i}")],
            
            # Complex orders (many items, tight constraints)
            lambda i: [
                OrderItem(Item(f"ice_{i}", "Ice", 1, 3, 2), f"order_{i}"),
                OrderItem(Item(f"salad_{i}", "Salad", 4, 15, 1), f"order_{i}"),
                OrderItem(Item(f"steak_{i}", "Steak", 8, 25, 1), f"order_{i}"),
                OrderItem(Item(f"dessert_{i}", "Dessert", 2, 10, 2), f"order_{i}")
            ],
            
            # Rush orders (arrive late, need quick service)
            lambda i: [
                OrderItem(Item(f"rush_{i}", "Rush Item", 2, 8, 3), f"order_{i}")
            ],
            
            # Normal orders
            lambda i: [
                OrderItem(Item(f"fries_{i}", "Fries", 3, 15, 2), f"order_{i}"),
                OrderItem(Item(f"burger_{i}", "Burger", 5, 20, 1), f"order_{i}")
            ]
        ]
        
        for i in range(40):
            pattern = patterns[i % len(patterns)]
            items = pattern(i)
            
            # Vary arrival times
            arrival_time = i * 0.5 if i % 4 != 2 else i * 0.5 + 5  # Rush orders arrive late
            
            order = Order(f"order_{i}", arrival_time, items)
            self.orders.append(order)


class StressTestScenario(BenchmarkScenario):
    """Extreme stress test with worst-case conditions."""
    
    def __init__(self):
        super().__init__(
            "Stress Test",
            "Worst-case scenario with impossible items and extreme constraints"
        )
        self.num_stations = 2  # Limited stations
    
    def generate_orders(self):
        """Generate stress test orders."""
        self.orders = []
        
        for i in range(50):
            items = []
            
            # Some impossible items (spoil before they can be prepared)
            if i % 5 == 0:
                items.append(OrderItem(
                    Item(f"impossible_{i}", "Impossible", 10, 5, 1),
                    f"order_{i}"
                ))
            
            # Very tight timing items
            items.append(OrderItem(
                Item(f"tight_{i}", "Tight", 4, 5, 2),
                f"order_{i}"
            ))
            
            # Normal items to test prioritization
            items.append(OrderItem(
                Item(f"normal_{i}", "Normal", 3, 20, 1),
                f"order_{i}"
            ))
            
            # All orders arrive at once
            arrival_time = 0.0 if i < 25 else 10.0
            
            order = Order(f"order_{i}", arrival_time, items)
            self.orders.append(order)


def run_benchmark(scenario: BenchmarkScenario, algorithm_name: str, 
                  scheduler_class, config: Dict = None) -> Dict[str, Any]:
    """Run a single benchmark test."""
    scenario.generate_orders()
    
    # Create scheduler
    if config and algorithm_name == 'adaptive':
        scheduler = scheduler_class(scenario.num_stations, config)
    else:
        scheduler = scheduler_class(scenario.num_stations)
    
    # Time the execution
    start_time = time.time()
    schedule, metrics = scheduler.schedule_orders(scenario.orders)
    end_time = time.time()
    
    execution_time = end_time - start_time
    
    return {
        'algorithm': algorithm_name,
        'scenario': scenario.name,
        'execution_time': execution_time,
        'metrics': metrics,
        'schedule_length': len(schedule)
    }


def compare_algorithms(scenario: BenchmarkScenario) -> List[Dict[str, Any]]:
    """Compare all algorithms on a given scenario."""
    results = []
    
    # Test configurations for adaptive scheduler
    adaptive_configs = [
        {'name': 'adaptive_default', 'config': None},
        {'name': 'adaptive_aggressive', 'config': {
            'jit_spoilage_threshold': 3,
            'order_delay_penalty': 500,
            'waste_threshold': 0.1
        }},
        {'name': 'adaptive_balanced', 'config': {
            'jit_spoilage_threshold': 5,
            'order_delay_penalty': 200,
            'enable_reoptimization': True
        }}
    ]
    
    # Run basic scheduler
    print(f"  Running basic scheduler...")
    results.append(run_benchmark(scenario, 'basic', KitchenScheduler))
    
    # Run advanced scheduler
    print(f"  Running advanced scheduler...")
    results.append(run_benchmark(scenario, 'advanced', AdvancedScheduler))
    
    # Run adaptive scheduler variants
    for variant in adaptive_configs:
        print(f"  Running {variant['name']}...")
        result = run_benchmark(scenario, variant['name'], AdaptiveScheduler, variant['config'])
        results.append(result)
    
    return results


def print_comparison_table(results: List[Dict[str, Any]]):
    """Print a formatted comparison table."""
    print("\n" + "=" * 120)
    print(f"{'Algorithm':<20} {'Time (s)':<10} {'Orders':<12} {'Waste':<8} "
          f"{'Success %':<12} {'Utilization':<12} {'Avg Delay':<10}")
    print("-" * 120)
    
    for result in results:
        metrics = result['metrics']
        
        # Calculate success percentage
        success_pct = (metrics['completed_orders'] / metrics['total_orders'] * 100 
                      if metrics['total_orders'] > 0 else 0)
        
        # Get item success rate for adaptive scheduler
        item_success = metrics.get('item_success_rate', 0) * 100
        
        print(f"{result['algorithm']:<20} "
              f"{result['execution_time']:<10.4f} "
              f"{metrics['completed_orders']}/{metrics['total_orders']:<12} "
              f"{metrics['total_waste']:<8} "
              f"{success_pct:<12.1f} "
              f"{metrics['station_utilization']*100:<12.1f} "
              f"{metrics['average_completion_time']:<10.1f}")
        
        # Print additional metrics for adaptive scheduler
        if 'item_success_rate' in metrics:
            print(f"{'  └─ Details':<20} "
                  f"{'':10} "
                  f"{'Items: ' + f'{item_success:.1f}%':<12} "
                  f"{'':8} "
                  f"{'Saved: ' + str(metrics.get('high_risk_items_saved', 0)):<12}")
    
    print("=" * 120)


def run_all_benchmarks():
    """Run all benchmark scenarios."""
    scenarios = [
        HighWasteScenario(),
        HighVolumeScenario(),
        MixedComplexityScenario(),
        StressTestScenario()
    ]
    
    all_results = {}
    
    for scenario in scenarios:
        print(f"\n\nBenchmarking: {scenario.name}")
        print(f"Description: {scenario.description}")
        print("-" * 80)
        
        results = compare_algorithms(scenario)
        all_results[scenario.name] = results
        
        print_comparison_table(results)
    
    # Summary statistics
    print("\n\n" + "=" * 120)
    print("SUMMARY STATISTICS")
    print("=" * 120)
    
    for scenario_name, results in all_results.items():
        print(f"\n{scenario_name}:")
        
        # Find best performer for each metric
        best_waste = min(results, key=lambda r: r['metrics']['total_waste'])
        best_success = max(results, key=lambda r: r['metrics']['completed_orders'])
        best_time = min(results, key=lambda r: r['execution_time'])
        
        print(f"  Best waste reduction: {best_waste['algorithm']} "
              f"({best_waste['metrics']['total_waste']} items)")
        print(f"  Best order completion: {best_success['algorithm']} "
              f"({best_success['metrics']['completed_orders']} orders)")
        print(f"  Fastest execution: {best_time['algorithm']} "
              f"({best_time['execution_time']:.4f}s)")


if __name__ == '__main__':
    print("Kitchen Workflow Optimization Benchmark Suite")
    print("=" * 120)
    run_all_benchmarks()