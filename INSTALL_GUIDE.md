# Installation Guide

## Quick Install (Windows)

Simply run the installation script:

```bash
cd university-dashboard
install.bat
```

This will:
1. Install all Python packages
2. Download face recognition models (~500MB)
3. Set up everything automatically

## Manual Installation

### Step 1: Install Python Packages

```bash
cd university-dashboard
pip install -r requirements.txt
```

### Step 2: Download Face Recognition Models

```bash
python download_models.py
```

Wait for the VGG-Face model to download (~500MB).

### Step 3: Initialize Database

```bash
python app.py
```

In another terminal:
```bash
flask seed-db
```

### Step 4: Start the Server

```bash
python app.py
```

Open your browser and go to: `http://localhost:5000`

## Test Credentials

**Student Login:**
- Register a new student at `/register`.
- The backend will generate the roll number and email after successful registration.

**Admin Login:**
- Username: `admin`
- Password: `admin123`

## Troubleshooting

### Issue: "ModuleNotFoundError"
**Solution**: Install dependencies
```bash
pip install -r requirements.txt
```

### Issue: "Model download failed"
**Solution**: Check internet connection and try again
```bash
python download_models.py
```

### Issue: "Database not found"
**Solution**: Initialize database
```bash
flask seed-db
```

### Issue: "Port 5000 already in use"
**Solution**: Change port in app.py
```python
app.run(debug=True, host='0.0.0.0', port=5001)
```

## Next Steps

1. Register a new student at `/register`
2. Login and explore the dashboard
3. Try face recognition features
4. Access admin panel at `/admin`

For more details, see README.md
