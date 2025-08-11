"""
Main entry point for the Kitchen Workflow Optimization System.
"""
import sys
from pathlib import Path
from .io_handler import InputParser, OutputFormatter, create_argument_parser
from .scheduler import KitchenScheduler, AdvancedScheduler


def main():
    """Main function to run the kitchen optimizer."""
    # Parse command-line arguments
    parser = create_argument_parser()
    args = parser.parse_args()
    
    try:
        # Load input data
        input_path = Path(args.input_file)
        if not input_path.exists():
            print(f"Error: Input file '{input_path}' not found.")
            sys.exit(1)
        
        if args.verbose:
            print(f"Loading orders from: {input_path}")
        
        orders, kitchen_params = InputParser.load_from_file(input_path)
        
        # Override stations if specified
        if args.stations is not None:
            kitchen_params["num_stations"] = args.stations
        
        if args.verbose:
            print(f"Loaded {len(orders)} orders")
            print(f"Kitchen configuration: {kitchen_params['num_stations']} stations")
        
        # Select scheduler
        if args.algorithm == "advanced":
            scheduler = AdvancedScheduler(kitchen_params["num_stations"])
        else:
            scheduler = KitchenScheduler(kitchen_params["num_stations"])
        
        if args.verbose:
            print(f"Using {args.algorithm} scheduling algorithm")
        
        # Run scheduling
        schedule, metrics = scheduler.schedule_orders(orders)
        
        # Format output
        output_data = OutputFormatter.format_schedule(schedule, metrics)
        
        # Save or print results
        if args.output:
            output_path = Path(args.output)
            OutputFormatter.save_to_file(output_data, output_path)
            print(f"Results saved to: {output_path}")
            
            # Also print summary
            OutputFormatter.print_summary(output_data)
        else:
            # Print to console
            OutputFormatter.print_summary(output_data)
            
            if args.verbose:
                import json
                print("\nFull JSON output:")
                print(json.dumps(output_data, indent=2))
        
    except Exception as e:
        print(f"Error: {str(e)}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()