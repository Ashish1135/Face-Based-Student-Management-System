# 🔧 Face Recognition Setup & Troubleshooting

## Quick Fix for Registration Errors

### Error: "VGG-Face weights downloading"

This happens on **first use** when DeepFace needs to download the face recognition model.

**Solution 1: Pre-download the model (Recommended)**

```bash
cd university-dashboard
python download_models.py
```

This will download the VGG-Face model (~500MB) once. After this, registration will work smoothly.

**Solution 2: Wait and retry**

The model downloads automatically on first use. Just wait 2-3 minutes and try registering again.

---

### Error: "Face could not be detected"

This means the camera photo doesn't show a clear face.

**Solutions:**

1. **Better Lighting**
   - Use natural daylight or bright room lighting
   - Avoid backlighting (don't sit in front of window)
   - Face should be evenly lit

2. **Camera Position**
   - Look directly at camera
   - Keep face centered in the guide
   - Move closer if too far
   - Ensure face fills the oval guide

3. **Remove Obstructions**
   - Remove glasses (if possible)
   - Move hair away from face
   - No masks or face coverings
   - No hands in front of face

4. **Photo Quality**
   - Use a good quality camera
   - Keep still when capturing
   - Avoid blurry photos
   - Ensure camera is in focus

---

## Setup Instructions

### First Time Setup

1. **Install Dependencies** (if not done)
   ```bash
   cd university-dashboard
   pip install -r requirements.txt
   ```

2. **Download Face Recognition Models**
   ```bash
   python download_models.py
   ```
   
   This downloads:
   - VGG-Face model (~500MB)
   - OpenCV face detector
   
   **Note:** This only needs to be done once!

3. **Start the Server**
   ```bash
   python app.py
   ```

4. **Test Registration**
   - Go to `http://localhost:5000/register`
   - Fill in details
   - Capture 3 face photos
   - Complete registration

---

## Common Issues & Solutions

### Issue 1: Model Download Fails

**Symptoms:**
- "An exception occurred while downloading vgg_face_weights.h5"
- Registration fails on face capture

**Solutions:**

**A. Manual Download:**
1. Download the model manually from:
   ```
   https://github.com/serengil/deepface_models/releases/download/v1.0/vgg_face_weights.h5
   ```

2. Create the directory:
   ```bash
   mkdir -p C:\Users\YourUsername\.deepface\weights
   ```

3. Move the downloaded file to:
   ```
   C:\Users\YourUsername\.deepface\weights\vgg_face_weights.h5
   ```

**B. Use Different Model:**

Edit `config.py`:
```python
FACE_RECOGNITION_MODEL = 'Facenet'  # Smaller, faster model
```

**C. Check Internet Connection:**
- Ensure stable internet connection
- Try again after a few minutes
- Check firewall settings

### Issue 2: Face Detection Fails

**Symptoms:**
- "Face could not be detected"
- "No face detected in the image"

**Solutions:**

**A. Improve Photo Quality:**
```
✅ Good lighting
✅ Face clearly visible
✅ Look at camera
✅ Remove glasses
✅ Neutral expression
```

**B. Adjust Detection Settings:**

Edit `config.py`:
```python
FACE_DETECTOR_BACKEND = 'opencv'  # Try: opencv, ssd, mtcnn
```

**C. Use Test Mode:**

Face validation is intentionally relaxed:
- Images are sent to the backend, but low-light and slightly blurred images are accepted.
- Registration succeeds when at least one embedding can be extracted.
- Adding more images improves real-world login accuracy.

### Issue 3: "Multiple faces detected"

**Symptoms:**
- Error when capturing photo
- More than one person in frame

**Solutions:**
- Ensure only YOU are in the camera view
- No other people in background
- No photos/posters with faces visible
- Close other applications using camera

### Issue 4: "All images must be of same person"

**Symptoms:**
- First 2 photos accepted
- Third photo rejected
- Verification fails

**Solutions:**

**A. Consistent Conditions:**
- Capture 1-5 photos in the same session
- Same lighting for all photos
- Same distance from camera
- Don't change appearance between photos

**B. Slight Angle Variations:**
```
Photo 1: Face forward
Photo 2: Slight left turn (5-10 degrees)
Photo 3: Slight right turn (5-10 degrees)
```

**C. Adjust Threshold:**

Edit `config.py` for less strict matching:
```python
FACE_RECOGNITION_THRESHOLD = 0.65
```

### Issue 5: Camera Not Working

**Symptoms:**
- Black screen
- "Camera access denied"
- No video feed

**Solutions:**

**A. Browser Permissions:**
1. Click lock icon in address bar
2. Allow camera access
3. Refresh page

**B. Try Different Browser:**
- Chrome (recommended)
- Firefox (recommended)
- Edge

**C. Check Camera:**
- Close other apps using camera
- Test camera in other applications
- Restart browser
- Restart computer

### Issue 6: Slow Performance

**Symptoms:**
- Long wait times
- "Processing..." for minutes
- Timeout errors

**Solutions:**

**A. First Use:**
- Model downloads on first use (~500MB)
- Wait 3-5 minutes
- Subsequent uses will be fast

**B. Use Lighter Model:**

Edit `config.py`:
```python
FACE_RECOGNITION_MODEL = 'Facenet'  # Faster than VGG-Face
FACE_DETECTOR_BACKEND = 'opencv'    # Fastest detector
```

**C. Hardware:**
- Close other applications
- Ensure sufficient RAM (4GB+ recommended)
- Use SSD if available

---

## Testing Face Recognition

### Test 1: Model Download
```bash
python download_models.py
```

Expected: "✅ Setup Complete!"

### Test 2: Face Detection
```bash
python
>>> from face_recognition_service import FaceRecognitionService
>>> service = FaceRecognitionService()
>>> # Take a photo and save as test.jpg
>>> success, count, msg = service.detect_face('test.jpg')
>>> print(f"Success: {success}, Message: {msg}")
```

Expected: "Success: True, Message: Face detected successfully"

### Test 3: Registration
1. Go to `http://localhost:5000/register`
2. Fill all fields
3. Capture 1-5 photos
4. Check for success message

Expected: "Student registered successfully"

### Test 4: Login with Face
1. Go to `http://localhost:5000/`
2. Click "Face ID" tab
3. Click "Start Scan"
4. Look at camera

Expected: Successful login

---

## Configuration Options

### Face Recognition Models

Edit `config.py`:

```python
# Accuracy vs Speed tradeoff

# High Accuracy (Slower)
FACE_RECOGNITION_MODEL = 'VGG-Face'      # Best accuracy
FACE_RECOGNITION_MODEL = 'ArcFace'       # Very good
FACE_RECOGNITION_MODEL = 'Facenet'       # Good

# Fast (Lower Accuracy)
FACE_RECOGNITION_MODEL = 'OpenFace'      # Fast
FACE_RECOGNITION_MODEL = 'DeepFace'      # Fastest
```

### Face Detectors

```python
# Accuracy vs Speed tradeoff

# High Accuracy (Slower)
FACE_DETECTOR_BACKEND = 'retinaface'     # Best accuracy
FACE_DETECTOR_BACKEND = 'mtcnn'          # Very good
FACE_DETECTOR_BACKEND = 'ssd'            # Good

# Fast (Lower Accuracy)
FACE_DETECTOR_BACKEND = 'opencv'         # Fast (default)
FACE_DETECTOR_BACKEND = 'dlib'           # Fast
```

### Matching Threshold

```python
# Stricter matching
FACE_RECOGNITION_THRESHOLD = 0.55

# Balanced (default)
FACE_RECOGNITION_THRESHOLD = 0.65

# More lenient
FACE_RECOGNITION_THRESHOLD = 0.7
```

---

## Best Practices

### For Students

1. **Good Environment**
   - Bright, even lighting
   - Quiet, stable location
   - Good internet connection

2. **Photo Quality**
   - Look directly at camera
   - Neutral expression
   - Remove glasses if possible
   - Keep still during capture

3. **Consistency**
   - Capture 1-5 photos in one session
   - Same lighting conditions
   - Same distance from camera

### For Administrators

1. **Pre-download Models**
   ```bash
   python download_models.py
   ```

2. **Test Before Deployment**
   - Test registration flow
   - Test face login
   - Test with different lighting
   - Test with different cameras

3. **Monitor Performance**
   - Check server logs
   - Monitor registration success rate
   - Gather user feedback

4. **Backup Data**
   - Regular database backups
   - Backup face_database folder
   - Keep model files cached

---

## Performance Optimization

### Speed Up Face Recognition

1. **Use Faster Model:**
   ```python
   FACE_RECOGNITION_MODEL = 'Facenet'
   ```

2. **Use Faster Detector:**
   ```python
   FACE_DETECTOR_BACKEND = 'opencv'
   ```

3. **Reduce Image Size:**
   - Images are resized to 224x224
   - Already optimized

4. **Cache Models:**
   - Models cached after first download
   - Stored in `~/.deepface/weights/`

### Reduce Memory Usage

1. **Use Lighter Model:**
   ```python
   FACE_RECOGNITION_MODEL = 'OpenFace'  # Smallest
   ```

2. **Close Other Applications:**
   - Free up RAM
   - Close unused browser tabs

---

## Troubleshooting Checklist

Before asking for help, check:

- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] Models downloaded (`python download_models.py`)
- [ ] Server running (`python app.py`)
- [ ] Camera working (test in other apps)
- [ ] Browser permissions allowed
- [ ] Good lighting conditions
- [ ] Face clearly visible
- [ ] Only one person in frame
- [ ] Internet connection stable
- [ ] Sufficient disk space (1GB+)
- [ ] Sufficient RAM (4GB+)

---

## Getting Help

### Check Logs

**Server Logs:**
```bash
# Check terminal where app.py is running
# Look for error messages
```

**Browser Console:**
```
1. Press F12
2. Go to Console tab
3. Look for errors (red text)
```

### Common Error Messages

| Error | Meaning | Solution |
|-------|---------|----------|
| "vgg_face_weights" | Model downloading | Wait or run download_models.py |
| "No face detected" | Face not visible | Better lighting, position |
| "Multiple faces" | >1 person in frame | Ensure only you visible |
| "Camera access denied" | No permission | Allow camera in browser |
| "No usable face embedding" | Face not visible enough | Capture another clearer photo |

---

## Alternative: Register Without Face Verification

If face recognition continues to fail, you can:

1. **Register with Email/Password Only:**
   - Fill personal and academic info
   - Skip face capture (don't upload photos)
   - Complete registration
   - Login with email/password

2. **Add Face Verification Later:**
   - Login to dashboard
   - Go to Face ID page
   - Register face from there
   - (Feature to be added)

---

## System Requirements

### Minimum:
- Python 3.8+
- 4GB RAM
- 2GB free disk space
- Webcam (for face capture)
- Internet connection (first time)

### Recommended:
- Python 3.9+
- 8GB RAM
- 5GB free disk space
- HD webcam
- Fast internet connection

---

**Need more help?** Check the full documentation or contact support.

**Last Updated:** May 1, 2026
