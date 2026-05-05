#!/bin/bash
# ============================================
# University Portal - Installation Script
# For Linux/Mac Systems
# ============================================

echo ""
echo "============================================"
echo "University Portal - Installation"
echo "============================================"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}[ERROR] Python 3 is not installed${NC}"
    echo "Please install Python 3.8 or higher"
    echo "  Ubuntu/Debian: sudo apt-get install python3 python3-pip"
    echo "  macOS: brew install python3"
    exit 1
fi

echo -e "${GREEN}[1/6] Python detected${NC}"
python3 --version
echo ""

# Check Python version
python3 -c "import sys; exit(0 if sys.version_info >= (3, 8) else 1)"
if [ $? -ne 0 ]; then
    echo -e "${RED}[ERROR] Python 3.8 or higher is required${NC}"
    exit 1
fi

echo -e "${GREEN}[2/6] Python version is compatible${NC}"
echo ""

# Create virtual environment (optional but recommended)
read -p "Create virtual environment? (recommended) [Y/n]: " create_venv
create_venv=${create_venv:-Y}

if [[ $create_venv =~ ^[Yy]$ ]]; then
    echo -e "${GREEN}Creating virtual environment...${NC}"
    python3 -m venv venv
    
    # Activate virtual environment
    if [ -f "venv/bin/activate" ]; then
        source venv/bin/activate
        echo -e "${GREEN}Virtual environment activated${NC}"
    else
        echo -e "${YELLOW}[WARNING] Failed to create virtual environment, continuing without it${NC}"
    fi
    echo ""
fi

# Upgrade pip
echo -e "${GREEN}[3/6] Upgrading pip...${NC}"
python3 -m pip install --upgrade pip
echo ""

# Install required packages
echo -e "${GREEN}[4/6] Installing required packages...${NC}"
echo "This may take 5-10 minutes depending on your internet speed..."
echo ""

pip3 install flask>=3.0.0
pip3 install flask-cors>=4.0.0
pip3 install flask-sqlalchemy>=3.1.1
pip3 install python-dotenv>=1.0.0
pip3 install werkzeug>=3.0.0
pip3 install pillow>=10.0.0
pip3 install numpy>=1.26.0

echo ""
echo -e "${GREEN}[5/6] Installing AI/ML packages (this may take longer)...${NC}"
echo ""

# Install TensorFlow
pip3 install tensorflow>=2.16.0
if [ $? -ne 0 ]; then
    echo -e "${YELLOW}[WARNING] TensorFlow installation failed. Trying CPU-only version...${NC}"
    pip3 install tensorflow-cpu>=2.16.0
fi

# Install OpenCV
pip3 install opencv-python>=4.5.5

# Install DeepFace
pip3 install deepface>=0.0.99

echo ""
echo -e "${GREEN}[6/6] Downloading face recognition models...${NC}"
echo ""

# Run model download script
python3 download_models.py
if [ $? -ne 0 ]; then
    echo -e "${YELLOW}[WARNING] Model download script failed. Models will be downloaded on first use.${NC}"
fi

echo ""
echo "============================================"
echo -e "${GREEN}Installation Complete!${NC}"
echo "============================================"
echo ""
echo "Next steps:"
echo "  1. Initialize database: python3 init_database.py"
echo "  2. Start server: python3 app.py"
echo "  3. Open browser: http://localhost:5000"
echo ""
echo "Test credentials:"
echo "  Student: rahul.sharma@university.edu / password123"
echo "  Admin: admin / admin123"
echo ""

# If virtual environment was created, show activation command
if [[ $create_venv =~ ^[Yy]$ ]]; then
    echo -e "${YELLOW}Note: To activate virtual environment in future sessions:${NC}"
    echo "  source venv/bin/activate"
    echo ""
fi
