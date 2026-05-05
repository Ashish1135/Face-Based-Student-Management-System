# University Student Portal

A comprehensive university management system with real AI-powered face recognition for student authentication and attendance tracking.

## Features

### For Students:
- **Multi-method Login**: Email/Roll Number + Password, Face Recognition, or Admin Access
- **Face Recognition**: Real AI-powered face verification using DeepFace and VGG-Face model
- **Personalized Dashboard**: View courses, attendance, fees, and academic calendar
- **Attendance Tracking**: Mark attendance via face recognition
- **Fee Management**: View and track fee payments
- **Course Enrollment**: Automatic enrollment based on department and semester

### For Administrators:
- **Admin Dashboard**: View system statistics and recent activities
- **Student Management**: Search, filter, view, and delete students
- **Face Verification Control**: Enable/disable face verification for students
- **Bulk Operations**: Manage multiple students efficiently

## Technology Stack

- **Backend**: Flask (Python)
- **Database**: SQLAlchemy with SQLite (production-ready for PostgreSQL/MySQL)
- **Face Recognition**: DeepFace with VGG-Face model, TensorFlow, OpenCV
- **Frontend**: HTML5, CSS3, JavaScript (Vanilla)
- **UI Design**: Glassmorphism with responsive design

## Installation

### Prerequisites
- Python 3.8 or higher
- pip (Python package manager)
- Webcam (for face recognition features)

### Step 1: Install Dependencies

```bash
cd university-dashboard
pip install -r requirements.txt
```

### Step 2: Download Face Recognition Models

```bash
python download_models.py
```

This will download the VGG-Face model (~500MB) required for face recognition.

### Step 3: Initialize Database

```bash
python app.py
```

In another terminal:
```bash
flask seed-db
```

This creates the academic catalog. Student accounts are generated from `/register`.

### Step 4: Start the Server

```bash
python app.py
```

The server will start at `http://localhost:5000`

## Quick Start

### For Students:

1. **Register**: Go to `http://localhost:5000/register`
   - Fill in your details
   - Optionally upload 3 face photos for face recognition
   - If face verification fails, you can enable it later

2. **Login**: Go to `http://localhost:5000`
   - Use Email/Roll Number + Password
   - OR use Face Recognition (if enabled)
   - Access your personalized dashboard

3. **Enable Face Verification**: If not enabled during registration
   - Go to `http://localhost:5000/face-verify`
   - Follow the 3-step guided process
   - Capture photos from different angles

### For Administrators:

1. **Login**: Go to `http://localhost:5000`
   - Click "Admin" tab
   - Username: `admin`
   - Password: `admin123`

2. **Manage Students**:
   - View all students
   - Search by name/email/roll number
   - Filter by face verification status
   - Enable/disable face verification
   - Delete students

## Project Structure

```
university-dashboard/
├── app.py                      # Main Flask application
├── models.py                   # Database models
├── config.py                   # Configuration settings
├── face_recognition_service.py # Face recognition logic
├── download_models.py          # Model downloader
├── requirements.txt            # Python dependencies
├── install.bat                 # Windows installation script
├── login-new.html              # Premium login page
├── register.html               # Student registration
├── register.js                 # Registration logic
├── admin.html                  # Admin panel
├── index.html                  # Student dashboard
├── dashboard-loader.js         # Dashboard data loader
├── face-reverify-new.html      # Face re-verification
├── instance/
│   └── university.db           # SQLite database
├── face_database/              # Face encodings storage
└── uploads/                    # Temporary file uploads
```

## API Endpoints

### Student Endpoints:
- `POST /api/students/register` - Register new student
- `POST /api/students/login` - Student login
- `GET /api/students/<id>` - Get student details
- `GET /api/students/<id>/dashboard` - Dashboard data
- `POST /api/students/<id>/face/register` - Register/update face data

### Face Recognition Endpoints:
- `POST /api/face/identify` - Identify student from photo
- `POST /api/face/verify` - Verify face matches student
- `POST /api/face/mark-attendance` - Mark attendance via face

### Admin Endpoints:
- `POST /api/admin/login` - Admin authentication
- `GET /api/admin/stats` - Dashboard statistics
- `GET /api/admin/students` - List students (with search/filter)
- `GET /api/admin/students/<id>` - Get student details
- `PUT /api/admin/students/<id>` - Update student
- `DELETE /api/admin/students/<id>` - Delete student
- `POST /api/admin/students/<id>/disable-face` - Disable face verification
- `POST /api/admin/students/<id>/enable-face` - Enable face verification

## Configuration

Edit `config.py` to customize:

```python
# Admin credentials (change in production!)
ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = 'admin123'

# Face recognition settings
FACE_RECOGNITION_MODEL = 'VGG-Face'
FACE_DETECTOR_BACKEND = 'opencv'
FACE_RECOGNITION_THRESHOLD = 0.65
```

## Features Explained

### Face Recognition System:
- Uses DeepFace library with VGG-Face model
- Accepts 1-5 photos for registration
- Compares login images against all stored embeddings for the student
- Stores aggregated face embeddings in a per-student pickle file with JSON metadata
- Confidence-based matching with configurable threshold

### Student-Specific Data:
- Each student gets courses based on their department and semester
- Attendance records are student-specific
- Fee transactions are randomly generated per student
- Timetable shows only enrolled courses

### Security:
- Passwords are hashed using Werkzeug (bcrypt)
- Face data stored as encrypted embeddings
- Admin authentication with token-based system
- Input validation on frontend and backend

## Troubleshooting

### Camera Not Working:
1. Check browser permissions (Settings → Privacy → Camera)
2. Use Chrome/Edge for best compatibility
3. Ensure no other app is using the camera
4. HTTPS required in production for camera access

### Face Not Recognized:
1. Ensure good lighting
2. Face the camera directly
3. Remove glasses/mask if different from registration
4. Try face re-verification at `/face-verify`

### Wrong Student Data:
1. Clear browser cache: `localStorage.clear()` in console
2. Logout and login again

### Installation Issues:
1. Ensure Python 3.8+ is installed
2. Try: `pip install --upgrade pip`
3. Install dependencies one by one if batch fails
4. Check internet connection for model download

## Production Deployment

Before deploying to production:

1. **Change Admin Credentials**:
   ```python
   # In config.py or use environment variables
   ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME')
   ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD')
   ```

2. **Use Production Database**:
   ```python
   SQLALCHEMY_DATABASE_URI = 'postgresql://user:pass@localhost/dbname'
   ```

3. **Enable HTTPS**: Required for camera access

4. **Set Secret Key**:
   ```python
   SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key-here'
   ```

5. **Disable Debug Mode**:
   ```python
   app.run(debug=False)
   ```

## Browser Compatibility

| Feature | Chrome | Edge | Firefox | Safari |
|---------|--------|------|---------|--------|
| Login | ✅ | ✅ | ✅ | ✅ |
| Face ID | ✅ | ✅ | ✅ | ✅* |
| Admin Panel | ✅ | ✅ | ✅ | ✅ |
| Mobile | ✅ | ✅ | ✅ | ✅ |

*Safari requires HTTPS for camera access

## License

This project is for educational purposes.

## Support

For issues or questions:
1. Check this README
2. Review error messages in browser console (F12)
3. Verify Flask server is running
4. Check database initialization

## Credits

- **Face Recognition**: DeepFace library
- **UI Design**: Custom glassmorphism design
- **Icons**: Font Awesome
- **Fonts**: Inter (Google Fonts)

---

**Version**: 1.0.0
**Last Updated**: 2026
