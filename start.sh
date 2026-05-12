#!/bin/bash

# Startup script for the Kaash webapp
# This script starts the Flask webapp for comparing Etsy listings and creating Shopify import files

echo "Starting Kaash webapp..."

# Navigate to the script directory
cd "$(dirname "$0")"

# Activate virtual environment
source venv/bin/activate

# Run the webapp
python3 webapp.py