import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', 'false').lower() == 'true'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///university.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER') or 'uploads'
    FACE_DB_FOLDER = os.environ.get('FACE_DB_FOLDER') or 'face_database'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}
    
    # Face recognition settings
    FACE_RECOGNITION_MODEL = 'VGG-Face'  # Options: VGG-Face, Facenet, OpenFace, DeepFace, DeepID, ArcFace
    FACE_DETECTOR_BACKEND = 'opencv'  # Options: opencv, ssd, dlib, mtcnn, retinaface
    FACE_DISTANCE_METRIC = 'cosine'  # Options: cosine, euclidean, euclidean_l2
    FACE_RECOGNITION_THRESHOLD = 0.50  # Lower cosine distance is stricter and avoids wrong-account login
    FACE_IDENTIFY_MARGIN = 0.08  # Best match must beat the next closest student by this much
    FACE_IDENTIFY_MIN_FRAME_MATCHES = 2  # Burst login needs multiple frames agreeing on the same student
    FACE_SAMPLE_CONSISTENCY_MARGIN = 0.12  # Allows angle/lighting variation while rejecting mixed faces
    FACE_DUPLICATE_MARGIN = 0.04  # Reject new enrollment if it is very close to an existing student
    FACE_MIN_IMAGES = 3
    FACE_MAX_IMAGES = 5
    FACE_BLUR_THRESHOLD = 20.0

    # Admin credentials (change in production via environment variables)
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME') or 'admin'
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD') or 'admin123'
    ADMIN_TOKEN_SECRET = os.environ.get('ADMIN_TOKEN_SECRET') or 'admin-token-secret-2026'
