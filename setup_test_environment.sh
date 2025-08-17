#!/bin/bash

# PostgreSQL Table Partitioning ML - Test Environment Setup
# This script sets up the test database and generates sample data

set -e  # Exit on any error

echo "🚀 Setting up PostgreSQL test environment for Table Partitioning ML"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
DB_NAME=${DB_NAME:-partition_test}
DB_USER=${DB_USER:-$USER}
DB_HOST=${DB_HOST:-localhost}
DB_PORT=${DB_PORT:-5432}

echo -e "${YELLOW}Configuration:${NC}"
echo "  Database: $DB_NAME"
echo "  User: $DB_USER"  
echo "  Host: $DB_HOST"
echo "  Port: $DB_PORT"
echo

# Function to check if PostgreSQL is running
check_postgresql() {
    if ! pg_isready -h $DB_HOST -p $DB_PORT -U $DB_USER >/dev/null 2>&1; then
        echo -e "${RED}❌ PostgreSQL is not running or not accessible${NC}"
        echo "Please ensure PostgreSQL is running and accessible with:"
        echo "  Host: $DB_HOST"
        echo "  Port: $DB_PORT"
        echo "  User: $DB_USER"
        exit 1
    fi
    echo -e "${GREEN}✅ PostgreSQL is running${NC}"
}

# Function to create database if it doesn't exist
create_database() {
    echo -e "${YELLOW}📊 Creating database '$DB_NAME'...${NC}"
    
    # Check if database exists
    if psql -h $DB_HOST -p $DB_PORT -U $DB_USER -lqt | cut -d \| -f 1 | grep -qw $DB_NAME; then
        echo -e "${YELLOW}⚠️  Database '$DB_NAME' already exists${NC}"
        read -p "Do you want to drop and recreate it? (y/N): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            psql -h $DB_HOST -p $DB_PORT -U $DB_USER -c "DROP DATABASE $DB_NAME;" 2>/dev/null || true
            echo -e "${YELLOW}🗑️  Dropped existing database${NC}"
        else
            echo -e "${YELLOW}⏭️  Using existing database${NC}"
            return 0
        fi
    fi
    
    # Create database
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -c "CREATE DATABASE $DB_NAME;" 2>/dev/null || {
        echo -e "${RED}❌ Failed to create database. Please check permissions.${NC}"
        exit 1
    }
    
    echo -e "${GREEN}✅ Database '$DB_NAME' created${NC}"
}

# Function to generate test data
generate_data() {
    echo -e "${YELLOW}📝 Generating test data...${NC}"
    echo "This may take several minutes for large datasets..."
    
    # Execute the SQL script
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -f generate_test_data.sql
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Test data generated successfully${NC}"
    else
        echo -e "${RED}❌ Failed to generate test data${NC}"
        exit 1
    fi
}

# Function to verify installation
verify_installation() {
    echo -e "${YELLOW}🔍 Verifying installation...${NC}"
    
    # Check table counts
    echo "Table statistics:"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "
        SELECT 
            schemaname,
            tablename,
            n_live_tup as estimated_rows,
            pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
        FROM pg_stat_user_tables 
        ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
    "
    
    echo
    echo -e "${GREEN}✅ Installation verified${NC}"
}

# Function to show next steps
show_next_steps() {
    echo
    echo -e "${GREEN}🎉 Test environment setup complete!${NC}"
    echo
    echo -e "${YELLOW}Next steps:${NC}"
    echo "1. Activate your virtual environment:"
    echo "   source /home/alepaes/projetos/venv/bin/activate"
    echo
    echo "2. Install Python dependencies if not already installed:"
    echo "   pip install psycopg2-binary numpy pandas scikit-learn"
    echo
    echo "3. Set environment variables for database connection:"
    echo "   export PG_HOST=$DB_HOST"
    echo "   export PG_PORT=$DB_PORT"
    echo "   export PG_DATABASE=$DB_NAME"
    echo "   export PG_USER=$DB_USER"
    echo "   export PG_PASSWORD=your_password_if_needed"
    echo
    echo "4. Test the partitioning optimizer:"
    echo "   python3 tp-ml.py --schema public --table sales"
    echo "   python3 tp-ml.py --schema public --table user_activity"
    echo "   python3 tp-ml.py --schema public --table products"
    echo "   python3 tp-ml.py --schema public --table log_events"
    echo
    echo -e "${YELLOW}Available test tables:${NC}"
    echo "  • sales        - 1M rows, temporal data (good for date partitioning)"
    echo "  • user_activity - 2M rows, numeric ranges (good for range partitioning)"  
    echo "  • products     - 500K rows, categories (good for list partitioning)"
    echo "  • log_events   - 5M rows, large table (good for hash partitioning)"
}

# Main execution
main() {
    echo
    check_postgresql
    create_database
    generate_data
    verify_installation
    show_next_steps
}

# Handle Ctrl+C
trap 'echo -e "\n${RED}❌ Setup interrupted${NC}"; exit 1' INT

# Check if SQL file exists
if [ ! -f "generate_test_data.sql" ]; then
    echo -e "${RED}❌ generate_test_data.sql not found in current directory${NC}"
    exit 1
fi

# Run main function
main

echo -e "${GREEN}✨ Setup complete! Happy testing!${NC}"