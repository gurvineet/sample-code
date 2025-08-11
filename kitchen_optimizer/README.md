# Kitchen Workflow Optimization System

A production-ready solution for optimizing kitchen workflows in a delivery-only kitchen model. This system efficiently schedules food preparation across multiple stations while minimizing waste from spoilage and reducing order completion times.

## Overview

CloudKitchens operates delivery-only kitchens that must efficiently manage the preparation of various food items with different spoilage rates. This system solves the complex scheduling problem of determining:
- Which items to prepare when
- Which station should prepare each item
- How to minimize food waste from spoilage
- How to minimize average order completion time

## Features

- **Intelligent Scheduling**: Priority-based algorithm that considers spoilage rates, preparation times, and order sequencing
- **Spoilage Management**: Tracks and minimizes waste from items that spoil before delivery
- **Parallel Processing**: Optimally distributes work across multiple preparation stations
- **Scalable Design**: Handles high-volume scenarios with 100+ orders efficiently
- **Comprehensive Metrics**: Provides detailed performance metrics including waste, completion times, and station utilization

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd kitchen_optimizer
```

2. Ensure Python 3.8+ is installed:
```bash
python3 --version
```

3. No external dependencies required - uses only Python standard library

## Usage

### Basic Usage

Run the optimizer with an input JSON file:
```bash
python3 -m kitchen_optimizer data/example_input.json
```

### Command Line Options

```bash
python3 -m kitchen_optimizer <input_file> [options]

Options:
  -o, --output FILE       Save results to JSON file (default: print to console)
  --algorithm {basic,advanced}  Choose scheduling algorithm (default: advanced)
  --stations N           Override number of preparation stations
  -v, --verbose         Enable verbose output
  -h, --help           Show help message
```

### Examples

1. Basic run with console output:
```bash
python3 -m kitchen_optimizer data/example_input.json
```

2. Save results to file:
```bash
python3 -m kitchen_optimizer data/example_input.json -o results.json
```

3. Override station count:
```bash
python3 -m kitchen_optimizer data/example_input.json --stations 5
```

4. Use basic algorithm with verbose output:
```bash
python3 -m kitchen_optimizer data/example_input.json --algorithm basic -v
```

## Input Format

The system expects a JSON file with the following structure:

```json
{
  "orders": [
    {
      "order_id": "order_1",
      "arrival_time": 0,
      "items": [
        {
          "item_id": "ff_1",
          "name": "French Fries",
          "preparation_time": 3,
          "spoilage_time": 15,
          "quantity": 2
        },
        {
          "item_id": "ks_1",
          "name": "Kale Salad",
          "preparation_time": 5,
          "spoilage_time": 30,
          "quantity": 1
        }
      ]
    }
  ],
  "kitchen_params": {
    "num_stations": 3
  }
}
```

### Field Descriptions

- **order_id**: Unique identifier for the order
- **arrival_time**: Time when order arrives (in minutes from start)
- **items**: List of items in the order
  - **item_id**: Unique identifier for the item
  - **name**: Human-readable name
  - **preparation_time**: Time to prepare the item (minutes)
  - **spoilage_time**: Time until item spoils after preparation (minutes)
  - **quantity**: Number of units needed
- **num_stations**: Number of preparation stations available

## Output Format

The system outputs a JSON structure containing:

```json
{
  "schedule": [
    {
      "station_id": 0,
      "order_id": "order_1",
      "item_name": "French Fries",
      "start_time": 0.0,
      "end_time": 3.0
    }
  ],
  "metrics": {
    "total_waste": 0,
    "average_completion_time": 5.0,
    "completed_orders": 3,
    "total_orders": 3,
    "station_utilization": 0.636,
    "total_time": 11.0
  },
  "summary": {
    "success_rate": "3/3",
    "efficiency_score": 63.64
  }
}
```

## Algorithm Details

### Basic Scheduler
- Uses spoilage urgency as primary factor
- Implements FIFO order processing
- Suitable for simple scenarios

### Advanced Scheduler (Default)
- Enhanced priority calculation considering:
  - Effective spoilage window (spoilage_time - prep_time)
  - Time since order arrival
  - Dynamic urgency calculation
- Better handles complex scenarios with mixed spoilage rates
- Optimizes for both waste reduction and order completion

### Priority Calculation

Items are prioritized based on:
1. **Spoilage Urgency**: Items with shorter spoilage times get higher priority
2. **Order Sequence**: Earlier orders are preferred (FIFO)
3. **Preparation Time**: Slight preference for quicker items to fill gaps

## Architecture

```
kitchen_optimizer/
├── src/
│   ├── __init__.py
│   ├── models.py      # Data models (Order, Item, Station, etc.)
│   ├── scheduler.py   # Scheduling algorithms
│   ├── io_handler.py  # Input/output handling
│   └── main.py        # Entry point
├── tests/
│   ├── __init__.py
│   ├── test_models.py    # Unit tests for data models
│   └── test_scheduler.py # Unit tests for scheduling algorithms
├── data/
│   └── example_input.json # Example input file
├── __main__.py           # Package entry point
└── README.md            # This file
```

## Testing

Run all tests:
```bash
python3 -m unittest discover tests -v
```

Run specific test module:
```bash
python3 -m unittest tests.test_scheduler -v
```

## Performance

The system is designed to handle:
- Up to 100 orders with 10 items each
- O(n log n) time complexity for scheduling
- Efficient memory usage with streaming processing

## Development

### Adding New Scheduling Algorithms

1. Create a new class inheriting from `KitchenScheduler`
2. Override the `_calculate_priority` method
3. Add the algorithm to the command-line options

Example:
```python
class CustomScheduler(KitchenScheduler):
    def _calculate_priority(self, item, current_time):
        # Custom priority logic
        return priority_value
```

### Extending the System

The modular design allows easy extension:
- Add new metrics in `_calculate_metrics`
- Implement new spoilage models in `OrderItem`
- Add visualization by processing the schedule output
- Integrate with external systems via the JSON interface

## Trade-offs and Assumptions

1. **Orders must be completed in sequence**: We prioritize FIFO order completion
2. **No preemption**: Once an item starts preparation, it cannot be interrupted
3. **Instant delivery**: Orders are delivered immediately when all items are ready
4. **Perfect timing**: Stations complete items exactly at the calculated time
5. **Single item type per station**: A station can only prepare one item at a time

## Future Enhancements

- Real-time order updates
- Dynamic station allocation
- Machine learning for demand prediction
- Batch preparation optimization
- Integration with kitchen management systems
- Visualization dashboard
- Multi-kitchen coordination

## License

This project is provided as a solution to the CloudKitchens technical challenge.

## Contact

For questions or issues, please contact the development team.