#!/bin/bash

# Kitchen Optimizer Run Script
# Usage: ./run.sh <input_file> [options]

if [ $# -eq 0 ]; then
    echo "Kitchen Workflow Optimization System"
    echo "Usage: ./run.sh <input_file> [options]"
    echo ""
    echo "Examples:"
    echo "  ./run.sh data/example_input.json"
    echo "  ./run.sh data/example_input.json -o results.json"
    echo "  ./run.sh data/example_input.json --stations 5 -v"
    echo ""
    echo "Run with -h for more options"
    exit 1
fi

python3 -m kitchen_optimizer "$@"