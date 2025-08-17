# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

This is a Python-based PostgreSQL table partitioning optimizer that uses machine learning to analyze database tables and suggest optimal partitioning strategies. The tool is contained in a single Python file (`tp-ml.py`) that provides comprehensive table analysis and partition recommendations.

## Dependencies and Environment

- **Python**: Python 3.12+ required
- **Virtual Environment**: Project uses venv located at `/home/alepaes/projetos/venv`
- **Dependencies**: The script requires several Python packages:
  - `psycopg2` - PostgreSQL database adapter
  - `numpy` - Numerical computing
  - `pandas` - Data analysis
  - `scikit-learn` - Machine learning algorithms
  - Standard library: `os`, `sys`, `json`, `logging`, `argparse`, `datetime`, `typing`, `dataclasses`, `collections`

**Setup and Installation**:
```bash
# Activate virtual environment
source /home/alepaes/projetos/venv/bin/activate

# Install dependencies
pip install psycopg2-binary numpy pandas scikit-learn
```

## Running the Tool

**Basic usage**:
```bash
# Activate virtual environment first
source /home/alepaes/projetos/venv/bin/activate

# Run the tool
python3 tp-ml.py --schema public --table your_table_name
```

**Key parameters**:
- `--schema`: Database schema (default: public)
- `--table`: Table name to analyze (required)
- `--output`: Output file for report (default: partition_report.json)
- `--apply`: Apply best strategy (currently dry-run only)

**Environment variables for database connection**:
- `PG_HOST` (default: localhost)
- `PG_PORT` (default: 5432)
- `PG_DATABASE` (default: postgres)
- `PG_USER` (default: postgres)
- `PG_PASSWORD` (default: empty)

## Architecture

The codebase follows a modular class-based architecture:

### Core Classes

1. **`DatabaseConnection`** - Manages PostgreSQL connections with environment-based configuration
2. **`TableAnalyzer`** - Performs comprehensive table analysis including:
   - Table metrics (size, row count, columns, indexes)
   - Data distribution analysis (temporal, numeric, categorical)
   - Access patterns from pg_stat_user_tables
3. **`PartitionOptimizer`** - ML-based optimization engine that:
   - Generates partition strategies (RANGE, LIST, HASH)
   - Scores strategies using multiple factors
   - Creates SQL commands for implementation
4. **`PerformanceSimulator`** - Simulates performance improvements for different query patterns

### Data Models

- **`TableMetrics`** - Complete table analysis data
- **`PartitionStrategy`** - Partition recommendation with SQL commands

### Analysis Features

- **Temporal partitioning**: Monthly, yearly, quarterly strategies for date/time columns
- **Numeric partitioning**: ML-based range detection using quartiles and clustering
- **Categorical partitioning**: Frequency-based LIST partitioning
- **Performance estimation**: Simulates full scans, range queries, point lookups, joins, and maintenance operations

## Output

The tool generates a comprehensive JSON report containing:
- Table analysis metrics
- All generated strategies ranked by recommendation score
- Best strategy with detailed SQL implementation commands
- Performance simulation results

## Development Notes

- The codebase is contained in a single file for simplicity
- Uses defensive programming with comprehensive error handling
- ML algorithms are simplified but effective for partitioning decisions
- SQL generation includes migration steps and verification queries
- Performance simulation uses heuristic-based estimates rather than actual execution