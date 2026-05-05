"""
Test script for face recognition functionality
"""
import os
import sys
from face_recognition_service import FaceRecognitionService
from config import Config

def test_face_detection():
    """Test face detection on sample images"""
    print("=" * 50)
    print("Testing Face Recognition Service")
    print("=" * 50)
    print()
    
    service = FaceRecognitionService()
    
    print(f"Configuration:")
    print(f"  Model: {Config.FACE_RECOGNITION_MODEL}")
    print(f"  Detector: {Config.FACE_DETECTOR_BACKEND}")
    print(f"  Distance Metric: {Config.FACE_DISTANCE_METRIC}")
    print(f"  Threshold: {Config.FACE_RECOGNITION_THRESHOLD}")
    print()
    
    # Check if test image exists
    test_image = "test_face.jpg"
    
    if not os.path.exists(test_image):
        print("⚠️  No test image found!")
        print()
        print("To test face recognition:")
        print("  1. Place a photo named 'test_face.jpg' in this directory")
        print("  2. Run this script again")
        print()
        print("Or use the web interface:")
        print("  1. Start the app: python app.py")
        print("  2. Go to Face ID page")
        print("  3. Use your webcam to test")
        return
    
    print(f"Testing with image: {test_image}")
    print()
    
    # Test 1: Face Detection
    print("Test 1: Face Detection")
    print("-" * 30)
    success, count, message = service.detect_face(test_image)
    print(f"Result: {'✓ PASS' if success else '✗ FAIL'}")
    print(f"Faces detected: {count}")
    print(f"Message: {message}")
    print()
    
    if not success:
        print("Face detection failed. Please use a clear photo with one face.")
        return
    
    # Test 2: Face Registration
    print("Test 2: Face Registration")
    print("-" * 30)
    test_student_id = 999
    success, encoding_path, message = service.register_face(test_student_id, test_image)
    print(f"Result: {'✓ PASS' if success else '✗ FAIL'}")
    print(f"Message: {message}")
    if encoding_path:
        print(f"Encoding saved to: {encoding_path}")
    print()
    
    if not success:
        return
    
    # Test 3: Face Verification
    print("Test 3: Face Verification")
    print("-" * 30)
    success, confidence, message = service.verify_face(test_student_id, test_image)
    print(f"Result: {'✓ PASS' if success else '✗ FAIL'}")
    print(f"Confidence: {confidence:.2%}")
    print(f"Message: {message}")
    print()
    
    # Test 4: Face Identification
    print("Test 4: Face Identification")
    print("-" * 30)
    success, student_id, confidence, message = service.identify_face(test_image)
    print(f"Result: {'✓ PASS' if success else '✗ FAIL'}")
    if student_id:
        print(f"Identified Student ID: {student_id}")
    print(f"Confidence: {confidence:.2%}")
    print(f"Message: {message}")
    print()
    
    # Cleanup
    print("Cleaning up test data...")
    service.delete_face_data(test_student_id)
    print("Test data removed")
    print()
    
    print("=" * 50)
    print("All tests completed!")
    print("=" * 50)

if __name__ == "__main__":
    try:
        test_face_detection()
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        print("\nMake sure all dependencies are installed:")
        print("  pip install -r requirements.txt")
        sys.exit(1)
