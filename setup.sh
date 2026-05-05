#!/bin/bash

echo "========================================"
echo "University Portal Setup Script"
echo "========================================"
echo ""

echo "Step 1: Creating virtual environment..."
python3 -m venv venv
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to create virtual environment"
    echo "Please ensure Python 3.8+ is installed"
    exit 1
fi
echo "Virtual environment created successfully!"
echo ""

echo "Step 2: Activating virtual environment..."
source venv/bin/activate
echo ""

echo "Step 3: Upgrading pip..."
python -m pip install --upgrade pip
echo ""

echo "Step 4: Installing dependencies..."
echo "This may take 5-10 minutes for first-time installation..."
pip install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to install dependencies"
    exit 1
fi
echo "Dependencies installed successfully!"
echo ""

echo "Step 5: Creating .env file..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo ".env file created"
else
    echo ".env file already exists"
fi
echo ""

echo "Step 6: Creating directories..."
mkdir -p uploads
mkdir -p face_database
echo "Directories created"
echo ""

echo "Step 7: Initializing database..."
flask init-db
echo ""

echo "Step 8: Seeding database with sample data..."
flask seed-db
echo ""

echo "========================================"
echo "Setup Complete!"
echo "========================================"
echo ""
echo "To start the application:"
echo "  1. Activate virtual environment: source venv/bin/activate"
echo "  2. Run: python app.py"
echo "  3. Open browser: http://localhost:5000"
echo ""
echo "Sample Login:"
echo "  Email: rahul.sharma@university.edu"
echo "  Password: password123"
echo "  Roll No: CS2021045"
echo ""
