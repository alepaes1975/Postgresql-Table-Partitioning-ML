#!/bin/bash

# Start PostgreSQL with Docker for Table Partitioning ML Testing

set -e

echo "🐳 Starting PostgreSQL with Docker..."

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# Check if Docker is running
if ! docker info >/dev/null 2>&1; then
    echo -e "${RED}❌ Docker is not running. Please start Docker first.${NC}"
    exit 1
fi

# Load environment variables
if [ -f .env ]; then
    export $(cat .env | grep -v '^#' | xargs)
    echo -e "${GREEN}✅ Loaded environment variables from .env${NC}"
fi

# Start PostgreSQL with docker-compose
echo -e "${YELLOW}🚀 Starting PostgreSQL container...${NC}"
docker-compose up -d

# Wait for PostgreSQL to be ready
echo -e "${YELLOW}⏳ Waiting for PostgreSQL to be ready...${NC}"
sleep 5

# Check if PostgreSQL is ready
max_attempts=30
attempt=1
while [ $attempt -le $max_attempts ]; do
    if docker exec partition-postgres pg_isready -U alepaes -d partition_test >/dev/null 2>&1; then
        echo -e "${GREEN}✅ PostgreSQL is ready!${NC}"
        break
    fi
    echo -n "."
    sleep 2
    attempt=$((attempt + 1))
done

if [ $attempt -gt $max_attempts ]; then
    echo -e "${RED}❌ PostgreSQL failed to start within expected time${NC}"
    docker-compose logs postgres
    exit 1
fi

# Show connection info
echo
echo -e "${GREEN}🎉 PostgreSQL is running!${NC}"
echo
echo -e "${YELLOW}Connection Details:${NC}"
echo "  Host: $PG_HOST"
echo "  Port: $PG_PORT"
echo "  Database: $PG_DATABASE" 
echo "  User: $PG_USER"
echo "  Password: $PG_PASSWORD"
echo
echo -e "${YELLOW}Test the connection:${NC}"
echo "  psql -h $PG_HOST -p $PG_PORT -U $PG_USER -d $PG_DATABASE"
echo
echo -e "${YELLOW}Run the partitioning tool:${NC}"
echo "  source /home/alepaes/projetos/venv/bin/activate"
echo "  python3 tp-ml.py --schema public --table sales"
echo
echo -e "${YELLOW}Stop PostgreSQL:${NC}"
echo "  docker-compose down"
echo
echo -e "${YELLOW}View logs:${NC}"
echo "  docker-compose logs -f postgres"