"""
Main entry point for the Kitchen Workflow Optimization System.
"""
import argparse
import sys
from typing import Optional, Dict
from .io_handler import read_input_file, write_output_file, format_output_for_console
from .scheduler import KitchenScheduler, AdvancedScheduler
from .adaptive_scheduler import AdaptiveScheduler


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Kitchen Workflow Optimization System',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m kitchen_optimizer data/example_input.json
  python -m kitchen_optimizer data/example_input.json -o results.json
  python -m kitchen_optimizer data/example_input.json --algorithm adaptive --config '{"jit_spoilage_threshold": 3}'
        """
    )
    
    parser.add_argument(
        'input_file',
        help='Path to input JSON file containing orders and kitchen parameters'
    )
    
    parser.add_argument(
        '-o', '--output',
        help='Save results to JSON file (default: print to console)'
    )
    
    parser.add_argument(
        '--algorithm',
        choices=['basic', 'advanced', 'adaptive'],
        default='advanced',
        help='Scheduling algorithm to use (default: advanced)'
    )
    
    parser.add_argument(
        '--stations',
        type=int,
        help='Override number of preparation stations'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Enable verbose output'
    )
    
    parser.add_argument(
        '--config',
        type=str,
        help='JSON string with configuration for adaptive scheduler'
    )
    
    return parser.parse_args()


def get_scheduler(algorithm: str, num_stations: int, config: Optional[Dict] = None):
    """Get the appropriate scheduler based on algorithm choice."""
    if algorithm == 'basic':
        return KitchenScheduler(num_stations)
    elif algorithm == 'advanced':
        return AdvancedScheduler(num_stations)
    elif algorithm == 'adaptive':
        return AdaptiveScheduler(num_stations, config)
    else:
        raise ValueError(f"Unknown algorithm: {algorithm}")


def main():
    """Main function."""
    args = parse_arguments()
    
    try:
        # Read input data
        orders, kitchen_params = read_input_file(args.input_file)
        
        # Override stations if specified
        num_stations = args.stations or kitchen_params['num_stations']
        
        # Parse config if provided
        config = None
        if args.config:
            import json
            try:
                config = json.loads(args.config)
            except json.JSONDecodeError as e:
                print(f"Error parsing config JSON: {e}", file=sys.stderr)
                return 1
        
        # Create scheduler
        scheduler = get_scheduler(args.algorithm, num_stations, config)
        
        # Run scheduling algorithm
        if args.verbose:
            print(f"Running {args.algorithm} scheduler with {num_stations} stations...")
            print(f"Processing {len(orders)} orders...")
        
        schedule, metrics = scheduler.schedule_orders(orders)
        
        # Prepare output
        output_data = {
            'schedule': [entry.to_dict() for entry in schedule],
            'metrics': metrics,
            'summary': {
                'algorithm': args.algorithm,
                'success_rate': f"{metrics['completed_orders']}/{metrics['total_orders']}",
                'efficiency_score': round(metrics['station_utilization'] * 100, 2)
            }
        }
        
        # Add enhanced metrics for adaptive scheduler
        if args.algorithm == 'adaptive':
            output_data['summary']['item_success_rate'] = f"{metrics.get('item_success_rate', 0):.1%}"
            output_data['summary']['order_success_rate'] = f"{metrics.get('order_success_rate', 0):.1%}"
            output_data['summary']['high_risk_items_saved'] = metrics.get('high_risk_items_saved', 0)
        
        # Output results
        if args.output:
            write_output_file(args.output, output_data)
            print(f"Results saved to {args.output}")
        else:
            print(format_output_for_console(output_data))
            
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())