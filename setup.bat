@echo off
echo ========================================
echo University Portal Setup Script
echo ========================================
echo.

echo Step 1: Creating virtual environment...
python -m venv venv
if errorlevel 1 (
    echo ERROR: Failed to create virtual environment
    echo Please ensure Python 3.8+ is installed
    pause
    exit /b 1
)
echo Virtual environment created successfully!
echo.

echo Step 2: Activating virtual environment...
call venv\Scripts\activate.bat
echo.

echo Step 3: Upgrading pip...
python -m pip install --upgrade pip
echo.

echo Step 4: Installing dependencies...
echo This may take 5-10 minutes for first-time installation...
pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)
echo Dependencies installed successfully!
echo.

echo Step 5: Creating .env file...
if not exist .env (
    copy .env.example .env
    echo .env file created
) else (
    echo .env file already exists
)
echo.

echo Step 6: Creating directories...
if not exist uploads mkdir uploads
if not exist face_database mkdir face_database
echo Directories created
echo.

echo Step 7: Initializing database...
flask init-db
echo.

echo Step 8: Seeding database with sample data...
flask seed-db
echo.

echo ========================================
echo Setup Complete!
echo ========================================
echo.
echo To start the application:
echo   1. Activate virtual environment: venv\Scripts\activate
echo   2. Run: python app.py
echo   3. Open browser: http://localhost:5000
echo.
echo Sample Login:
echo   Email: rahul.sharma@university.edu
echo   Password: password123
echo   Roll No: CS2021045
echo.
pause
