@echo off
echo Installing University Portal Dependencies...
echo.

echo Step 1: Installing Python packages...
pip install -r requirements.txt

echo.
echo Step 2: Downloading DeepFace models...
python download_models.py

echo.
echo Installation complete!
echo.
echo To start the server, run: python app.py
pause
