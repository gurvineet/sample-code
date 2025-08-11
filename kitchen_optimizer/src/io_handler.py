"""
Input/Output handlers for the Kitchen Workflow Optimization system.
"""
import json
import argparse
from typing import List, Dict, Any
from pathlib import Path
from .models import Order, OrderItem, Item


class InputParser:
    """Handles parsing of input data from JSON format."""
    
    @staticmethod
    def parse_orders_from_json(json_data: Dict[str, Any]) -> List[Order]:
        """
        Parse orders from JSON data.
        
        Expected JSON format:
        {
            "orders": [
                {
                    "order_id": "order_1",
                    "arrival_time": 0,
                    "items": [
                        {
                            "item_id": "item_1",
                            "name": "French Fries",
                            "preparation_time": 3,
                            "spoilage_time": 15,
                            "quantity": 2
                        }
                    ]
                }
            ],
            "kitchen_params": {
                "num_stations": 3
            }
        }
        """
        orders = []
        
        for order_data in json_data.get("orders", []):
            items = []
            
            for item_data in order_data.get("items", []):
                item = Item(
                    item_id=item_data["item_id"],
                    name=item_data["name"],
                    preparation_time=item_data["preparation_time"],
                    spoilage_time=item_data["spoilage_time"],
                    quantity=item_data["quantity"]
                )
                
                order_item = OrderItem(
                    item=item,
                    order_id=order_data["order_id"]
                )
                items.append(order_item)
            
            order = Order(
                order_id=order_data["order_id"],
                arrival_time=float(order_data["arrival_time"]),
                items=items
            )
            orders.append(order)
        
        return orders
    
    @staticmethod
    def parse_kitchen_params(json_data: Dict[str, Any]) -> Dict[str, Any]:
        """Parse kitchen parameters from JSON data."""
        return json_data.get("kitchen_params", {"num_stations": 3})
    
    @staticmethod
    def load_from_file(filepath: Path) -> tuple[List[Order], Dict[str, Any]]:
        """Load and parse data from a JSON file."""
        with open(filepath, 'r') as f:
            data = json.load(f)
        
        orders = InputParser.parse_orders_from_json(data)
        params = InputParser.parse_kitchen_params(data)
        
        return orders, params


class OutputFormatter:
    """Handles formatting of output data."""
    
    @staticmethod
    def format_schedule(schedule: List[Any], metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Format the schedule and metrics for output."""
        schedule_data = [entry.to_dict() for entry in schedule]
        
        # Sort schedule by station and start time for clarity
        schedule_data.sort(key=lambda x: (x["station_id"], x["start_time"]))
        
        output = {
            "schedule": schedule_data,
            "metrics": {
                "total_waste": metrics["total_waste"],
                "average_completion_time": round(metrics["average_completion_time"], 2),
                "completed_orders": metrics["completed_orders"],
                "total_orders": metrics["total_orders"],
                "station_utilization": round(metrics["station_utilization"], 3),
                "total_time": round(metrics["total_time"], 2)
            },
            "summary": {
                "success_rate": f"{metrics['completed_orders']}/{metrics['total_orders']}",
                "efficiency_score": round(
                    (1 - metrics["total_waste"] / max(metrics["total_orders"], 1)) * 
                    metrics["station_utilization"] * 100, 2
                )
            }
        }
        
        return output
    
    @staticmethod
    def save_to_file(output_data: Dict[str, Any], filepath: Path):
        """Save output data to a JSON file."""
        with open(filepath, 'w') as f:
            json.dump(output_data, f, indent=2)
    
    @staticmethod
    def print_summary(output_data: Dict[str, Any]):
        """Print a human-readable summary of the results."""
        print("\n" + "="*50)
        print("KITCHEN WORKFLOW OPTIMIZATION RESULTS")
        print("="*50)
        
        metrics = output_data["metrics"]
        summary = output_data["summary"]
        
        print(f"\nOrder Processing:")
        print(f"  - Completed Orders: {metrics['completed_orders']}/{metrics['total_orders']}")
        print(f"  - Average Completion Time: {metrics['average_completion_time']} minutes")
        print(f"  - Total Processing Time: {metrics['total_time']} minutes")
        
        print(f"\nEfficiency Metrics:")
        print(f"  - Total Waste: {metrics['total_waste']} items")
        print(f"  - Station Utilization: {metrics['station_utilization']:.1%}")
        print(f"  - Efficiency Score: {summary['efficiency_score']}/100")
        
        print(f"\nSchedule Details:")
        print(f"  - Total Schedule Entries: {len(output_data['schedule'])}")
        
        # Show first few schedule entries
        print(f"\n  First 5 Schedule Entries:")
        for i, entry in enumerate(output_data["schedule"][:5]):
            print(f"    {i+1}. Station {entry['station_id']}: {entry['item_name']} "
                  f"({entry['start_time']:.1f}-{entry['end_time']:.1f} min) "
                  f"for {entry['order_id']}")
        
        if len(output_data["schedule"]) > 5:
            print(f"    ... and {len(output_data['schedule']) - 5} more entries")
        
        print("="*50)


def create_argument_parser():
    """Create command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Kitchen Workflow Optimization System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m kitchen_optimizer.main input.json
  python -m kitchen_optimizer.main input.json -o output.json
  python -m kitchen_optimizer.main input.json --algorithm advanced
  python -m kitchen_optimizer.main input.json --stations 5
        """
    )
    
    parser.add_argument(
        "input_file",
        type=str,
        help="Path to input JSON file containing orders and kitchen parameters"
    )
    
    parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help="Path to output JSON file (default: prints to console)"
    )
    
    parser.add_argument(
        "--algorithm",
        type=str,
        choices=["basic", "advanced"],
        default="advanced",
        help="Scheduling algorithm to use (default: advanced)"
    )
    
    parser.add_argument(
        "--stations",
        type=int,
        default=None,
        help="Override number of preparation stations"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output"
    )
    
    return parser


def read_input_file(filepath: str):
    """Simple wrapper to read input file."""
    return InputParser.load_from_file(Path(filepath))


def write_output_file(filepath: str, data: dict):
    """Simple wrapper to write output file."""
    OutputFormatter.save_to_file(data, Path(filepath))


def format_output_for_console(data: dict) -> str:
    """Format output for console display."""
    lines = []
    lines.append("\n" + "=" * 50)
    lines.append("KITCHEN WORKFLOW OPTIMIZATION RESULTS")
    lines.append("=" * 50)
    
    metrics = data['metrics']
    summary = data['summary']
    
    lines.append("\nOrder Processing:")
    lines.append(f"  - Algorithm: {summary.get('algorithm', 'unknown')}")
    lines.append(f"  - Completed Orders: {summary['success_rate']}")
    lines.append(f"  - Average Completion Time: {metrics['average_completion_time']:.1f} minutes")
    lines.append(f"  - Total Processing Time: {metrics['total_time']:.1f} minutes")
    
    lines.append("\nEfficiency Metrics:")
    lines.append(f"  - Total Waste: {metrics['total_waste']} items")
    lines.append(f"  - Station Utilization: {metrics['station_utilization']:.1%}")
    lines.append(f"  - Efficiency Score: {summary['efficiency_score']}/100")
    
    # Add adaptive scheduler metrics if available
    if 'item_success_rate' in summary:
        lines.append("\nAdaptive Scheduler Metrics:")
        lines.append(f"  - Item Success Rate: {summary['item_success_rate']}")
        lines.append(f"  - Order Success Rate: {summary['order_success_rate']}")
        lines.append(f"  - High Risk Items Saved: {summary['high_risk_items_saved']}")
        lines.append(f"  - Failed Items: {metrics.get('failed_items', 0)}")
        lines.append(f"  - Partially Completed Orders: {metrics.get('partially_completed_orders', 0)}")
    
    lines.append("\nSchedule Details:")
    lines.append(f"  - Total Schedule Entries: {len(data['schedule'])}")
    
    # Show first few schedule entries
    if data['schedule']:
        lines.append("\n  First 5 Schedule Entries:")
        for i, entry in enumerate(data['schedule'][:5], 1):
            lines.append(f"    {i}. Station {entry['station_id']}: {entry['item_name']} "
                        f"({entry['start_time']:.1f}-{entry['end_time']:.1f} min) "
                        f"for {entry['order_id']}")
        if len(data['schedule']) > 5:
            lines.append(f"    ... and {len(data['schedule']) - 5} more entries")
    
    lines.append("=" * 50)
    return "\n".join(lines)