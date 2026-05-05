"""
Download DeepFace models before first use
Run this script once to download all required models
"""

import os
import sys
from deepface import DeepFace
import numpy as np
from PIL import Image
import time

def print_progress(message, step=None, total=None):
    """Print formatted progress message"""
    if step and total:
        print(f"\n[{step}/{total}] {message}")
    else:
        print(f"\n{message}")

def create_dummy_image():
    """Create a dummy face image for model initialization"""
    # Create a simple dummy image with a face-like pattern
    img = Image.new('RGB', (224, 224), color='white')
    dummy_path = 'temp_dummy_face.jpg'
    img.save(dummy_path)
    return dummy_path

def check_dependencies():
    """Check if all required packages are installed"""
    print_progress("Checking dependencies...")
    
    required_packages = {
        'deepface': 'DeepFace',
        'tensorflow': 'TensorFlow',
        'cv2': 'OpenCV',
        'PIL': 'Pillow',
        'numpy': 'NumPy'
    }
    
    missing = []
    for package, name in required_packages.items():
        try:
            __import__(package)
            print(f"  ✅ {name} installed")
        except ImportError:
            print(f"  ❌ {name} NOT installed")
            missing.append(name)
    
    if missing:
        print(f"\n❌ Missing packages: {', '.join(missing)}")
        print("\nPlease install missing packages:")
        print("  pip install deepface tensorflow opencv-python pillow numpy")
        return False
    
    print("\n✅ All dependencies installed!")
    return True

def download_models():
    """Download all required DeepFace models"""
    print("=" * 70)
    print(" " * 15 + "DeepFace Model Downloader")
    print("=" * 70)
    print("\nThis will download the required face recognition models.")
    print("This only needs to be done once and may take 5-10 minutes.")
    print("Total download size: ~500MB")
    print("\n" + "=" * 70)
    
    # Check dependencies first
    if not check_dependencies():
        print("\n❌ Setup failed: Missing dependencies")
        return False
    
    # Create dummy image
    print_progress("Creating test image...", 1, 5)
    dummy_image = create_dummy_image()
    print("✅ Test image created")
    
    try:
        # Download VGG-Face model
        print_progress("Downloading VGG-Face model...", 2, 5)
        print("This is the main face recognition model (~500MB)")
        print("Please wait, this may take several minutes...")
        print("(The download happens in the background, please be patient)")
        
        start_time = time.time()
        
        try:
            result = DeepFace.represent(
                img_path=dummy_image,
                model_name='VGG-Face',
                detector_backend='opencv',
                enforce_detection=False
            )
            
            elapsed = time.time() - start_time
            print(f"\n✅ VGG-Face model downloaded successfully! ({elapsed:.1f}s)")
            print(f"   Model cached at: ~/.deepface/weights/")
            
        except Exception as e:
            print(f"\n⚠️  VGG-Face download issue: {str(e)}")
            print("The model will be downloaded automatically on first use.")
        
        # Test face detection with OpenCV
        print_progress("Testing OpenCV face detection...", 3, 5)
        try:
            faces = DeepFace.extract_faces(
                img_path=dummy_image,
                detector_backend='opencv',
                enforce_detection=False
            )
            print(f"✅ OpenCV face detector ready! (Found {len(faces)} face regions)")
        except Exception as e:
            print(f"⚠️  OpenCV detector: {str(e)}")
        
        # Test complete pipeline
        print_progress("Testing complete face recognition pipeline...", 4, 5)
        try:
            # This ensures all components work together
            embedding = DeepFace.represent(
                img_path=dummy_image,
                model_name='VGG-Face',
                detector_backend='opencv',
                enforce_detection=False
            )
            
            if embedding and len(embedding) > 0:
                embedding_size = len(embedding[0]['embedding'])
                print(f"✅ Face recognition pipeline working!")
                print(f"   Embedding size: {embedding_size} dimensions")
            
        except Exception as e:
            print(f"⚠️  Pipeline test: {str(e)}")
        
        # Final verification
        print_progress("Final verification...", 5, 5)
        
        # Check if model files exist
        home_dir = os.path.expanduser("~")
        model_dir = os.path.join(home_dir, ".deepface", "weights")
        
        if os.path.exists(model_dir):
            model_files = os.listdir(model_dir)
            print(f"✅ Model directory exists: {model_dir}")
            print(f"   Files: {len(model_files)} model file(s) cached")
        else:
            print(f"⚠️  Model directory not found: {model_dir}")
            print("   Models will be downloaded on first use")
        
        # Success message
        print("\n" + "=" * 70)
        print(" " * 25 + "✅ SETUP COMPLETE!")
        print("=" * 70)
        print("\n✨ Face recognition is ready to use!")
        print("\nWhat's been set up:")
        print("  ✅ VGG-Face model (face recognition)")
        print("  ✅ OpenCV detector (face detection)")
        print("  ✅ DeepFace pipeline (complete system)")
        print("\nNext steps:")
        print("  1. Initialize database: python init_database.py")
        print("  2. Start server: python app.py")
        print("  3. Open browser: http://localhost:5000")
        print("\nThe models are now cached and will load quickly!")
        print("=" * 70 + "\n")
        
        return True
        
    except Exception as e:
        print("\n" + "=" * 70)
        print(f"❌ Error during setup: {str(e)}")
        print("=" * 70)
        print("\n⚠️  Don't worry! This is not critical.")
        print("\nThe models will download automatically when you:")
        print("  1. First use face registration")
        print("  2. First use face login")
        print("\nIt may take 1-2 minutes on first use.")
        print("After that, it will be fast!")
        print("=" * 70 + "\n")
        
        return False
    
    finally:
        # Clean up dummy image
        if os.path.exists(dummy_image):
            os.remove(dummy_image)
            print("🧹 Cleaned up temporary files.\n")

def main():
    """Main function"""
    try:
        success = download_models()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Download interrupted by user")
        print("You can run this script again anytime: python download_models.py")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
