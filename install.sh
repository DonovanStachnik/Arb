#!/bin/bash

# Installation script for Arbitrage Scanner

echo "=================================="
echo "Arbitrage Scanner Installation"
echo "=================================="
echo ""

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Found Python $python_version"

# Create virtual environment
echo ""
echo "Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Create necessary directories
echo ""
echo "Creating directories..."
mkdir -p data logs

# Copy config file if it doesn't exist
if [ ! -f config/config.yaml ]; then
    echo ""
    echo "Config file already exists in config/config.yaml"
fi

# Create .env from example if it doesn't exist
if [ ! -f .env ]; then
    echo ""
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "Please edit .env with your credentials:"
    echo "  - KALSHI_EMAIL"
    echo "  - KALSHI_PASSWORD"
    echo "  - DISCORD_WEBHOOK_URL (optional)"
fi

# Initialize database
echo ""
echo "Initializing database..."
python3 -c "from src.database.db_manager import DatabaseManager; DatabaseManager()"

echo ""
echo "=================================="
echo "Installation Complete!"
echo "=================================="
echo ""
echo "Next steps:"
echo "1. Edit .env with your Kalshi credentials"
echo "2. Review config/config.yaml for settings"
echo "3. Run the scanner with: python3 main.py"
echo ""
echo "For more information, see README.md"
echo ""
