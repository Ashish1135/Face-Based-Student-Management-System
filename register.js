let currentStep = 1;
const totalSteps = 4;
const minFaceImages = 3;
const maxFaceImages = 5;
let capturedImages = [];
let videoStream = null;

const formData = {
  fullName: '',
  password: '',
  department: '',
  semester: '',
  batch: ''
};

document.addEventListener('DOMContentLoaded', () => {
  updateStepUI();
  setupFormValidation();

  const captureBtn = document.getElementById('captureBtn');
  if (captureBtn) {
    captureBtn.addEventListener('click', capturePhoto);
  }
});

function nextStep() {
  if (!validateCurrentStep()) return;

  if (currentStep === 2) {
    saveFormData();
  }

  if (currentStep === 3) {
    submitRegistration();
    return;
  }

  if (currentStep < totalSteps) {
    currentStep++;
    updateStepUI();
    if (currentStep === 3) {
      setTimeout(startCamera, 300);
    }
  }
}

function previousStep() {
  if (currentStep <= 1) return;

  if (currentStep === 3) {
    stopCamera();
  }

  currentStep--;
  updateStepUI();
}

function updateStepUI() {
  document.querySelectorAll('.step').forEach((step, index) => {
    const stepNum = index + 1;
    step.classList.remove('active', 'completed');

    const circle = step.querySelector('.step-circle');
    if (stepNum < currentStep) {
      step.classList.add('completed');
      circle.innerHTML = '<i class="fas fa-check"></i>';
    } else if (stepNum === currentStep) {
      step.classList.add('active');
      circle.textContent = stepNum;
    } else {
      circle.textContent = stepNum;
    }
  });

  const progressLine = document.getElementById('progressLine');
  if (progressLine) {
    progressLine.style.width = ((currentStep - 1) / (totalSteps - 1)) * 100 + '%';
  }

  document.querySelectorAll('.form-step').forEach((step, index) => {
    step.classList.toggle('active', index + 1 === currentStep);
  });

  const prevBtn = document.getElementById('prevBtn');
  const nextBtn = document.getElementById('nextBtn');
  const formActions = document.getElementById('formActions');
  const captureBtn = document.getElementById('captureBtn');

  if (prevBtn) prevBtn.style.display = currentStep === 1 ? 'none' : 'flex';

  if (currentStep === 3) {
    nextBtn.innerHTML = '<i class="fas fa-check"></i> Complete Registration';
    nextBtn.disabled = capturedImages.length < minFaceImages;
    if (captureBtn) {
      captureBtn.disabled = capturedImages.length >= maxFaceImages || !videoStream;
    }
  } else if (currentStep === 4) {
    if (formActions) formActions.style.display = 'none';
  } else {
    nextBtn.innerHTML = 'Next <i class="fas fa-arrow-right"></i>';
    nextBtn.disabled = false;
  }
}

function setupFormValidation() {
  document.querySelectorAll('.form-control').forEach(input => {
    input.addEventListener('blur', () => validateField(input));
    input.addEventListener('input', () => {
      if (input.classList.contains('error')) {
        validateField(input);
      }
    });
  });
}

function validateField(field) {
  const value = field.value.trim();
  const fieldName = field.name;
  let isValid = true;
  let errorMessage = '';

  if (!value) {
    isValid = false;
    errorMessage = 'This field is required';
  }

  switch (fieldName) {
    case 'fullName':
      if (value && value.length < 3) {
        isValid = false;
        errorMessage = 'Name must be at least 3 characters';
      }
      break;
    case 'password':
      if (value && value.length < 6) {
        isValid = false;
        errorMessage = 'Password must be at least 6 characters';
      }
      break;
    case 'confirmPassword': {
      const password = document.getElementById('password').value;
      if (value && value !== password) {
        isValid = false;
        errorMessage = 'Passwords do not match';
      }
      break;
    }
  }

  const errorElement = document.getElementById(fieldName + 'Error');
  if (errorElement) {
    field.classList.toggle('error', !isValid);
    errorElement.classList.toggle('show', !isValid);
    errorElement.textContent = isValid ? '' : errorMessage;
  }

  return isValid;
}

function validateCurrentStep() {
  const currentStepElement = document.querySelector(`.form-step[data-step="${currentStep}"]`);
  const inputs = currentStepElement.querySelectorAll('.form-control[required]');
  let isValid = true;

  inputs.forEach(input => {
    if (!validateField(input)) isValid = false;
  });

  if (currentStep === 3 && capturedImages.length < minFaceImages) {
    showStatus('error', `Capture at least ${minFaceImages} face photos to continue. Use slight angle changes for safer login.`);
    isValid = false;
  }

  return isValid;
}

function saveFormData() {
  formData.fullName = document.getElementById('fullName').value.trim();
  formData.password = document.getElementById('password').value;
  formData.department = document.getElementById('department').value;
  formData.semester = document.getElementById('semester').value;
  formData.batch = document.getElementById('batch').value;
}

async function startCamera() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showStatus('error', 'Camera is not available in this browser.');
    return;
  }

  try {
    videoStream = await navigator.mediaDevices.getUserMedia({
      video: {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        facingMode: 'user'
      },
      audio: false
    });

    const video = document.getElementById('registerVideo');
    video.srcObject = videoStream;
    await video.play();

    const canvas = document.getElementById('registerCanvas');
    if (canvas) {
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      canvas.getContext('2d').clearRect(0, 0, canvas.width, canvas.height);
    }

    showStatus('waiting', `Camera ready. Capture at least ${minFaceImages} and up to ${maxFaceImages} images from slight angle changes.`);
  } catch (error) {
    console.error('Camera error:', error);
    showStatus('error', cameraErrorMessage(error));
  } finally {
    updateStepUI();
  }
}

function stopCamera() {
  if (videoStream) {
    videoStream.getTracks().forEach(track => track.stop());
    videoStream = null;
  }

  const video = document.getElementById('registerVideo');
  if (video) video.srcObject = null;
  updateStepUI();
}

async function capturePhoto() {
  if (capturedImages.length >= maxFaceImages) {
    showStatus('success', 'Maximum face photos captured. Complete registration.');
    return;
  }

  const video = document.getElementById('registerVideo');
  if (!videoStream || !video.videoWidth || !video.videoHeight) {
    showStatus('error', 'Camera is not ready yet.');
    return;
  }

  const captureBtn = document.getElementById('captureBtn');
  const wrapper = document.getElementById('videoWrapper');
  captureBtn.disabled = true;
  wrapper.classList.add('capturing');
  showStatus('detecting', 'Sending photo to backend...');

  try {
    const blob = await captureVideoBlob(video);
    let validation;
    try {
      validation = await validateFaceBlob(blob);
    } catch (validationError) {
      validation = {
        success: true,
        accepted: true,
        warnings: [validationError.message],
        message: 'Photo captured; backend will use it during registration.'
      };
    }

    const imageUrl = URL.createObjectURL(blob);
    capturedImages.push({
      blob,
      url: imageUrl,
      validation
    });

    updateCapturedImagesUI();

    if (capturedImages.length < maxFaceImages) {
      showStatus(
        'success',
        capturedImages.length >= minFaceImages
          ? `Photo ${capturedImages.length}/${maxFaceImages} captured. Add more or complete registration.`
          : `Photo ${capturedImages.length}/${maxFaceImages} captured. Add ${minFaceImages - capturedImages.length} more.`
      );
    } else {
      showStatus('success', 'Maximum face photos captured. Complete registration.');
    }
  } catch (error) {
    console.error('Capture validation error:', error);
    showStatus('error', error.message);
  } finally {
    wrapper.classList.remove('capturing');
    updateStepUI();
  }
}

function captureVideoBlob(video) {
  return new Promise((resolve, reject) => {
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0);

    canvas.toBlob(blob => {
      if (blob) resolve(blob);
      else reject(new Error('Unable to capture photo.'));
    }, 'image/jpeg', 0.95);
  });
}

async function validateFaceBlob(blob) {
  const data = new FormData();
  data.append('image', blob, 'face.jpg');

  const response = await fetch('/api/face/validate', {
    method: 'POST',
    body: data,
    credentials: 'same-origin'
  });
  const result = await response.json();
  if (!response.ok) {
    return { success: false, message: result.message || 'Face validation failed' };
  }
  return result;
}

function updateCapturedImagesUI() {
  for (let index = 1; index <= maxFaceImages; index++) {
    const captureDiv = document.getElementById(`capture${index}`);
    const image = capturedImages[index - 1];

    if (image) {
      captureDiv.innerHTML = `
        <img src="${image.url}" alt="Captured face photo ${index}">
        <button type="button" class="remove-btn" onclick="removeCapture(${index})">
          <i class="fas fa-times"></i>
        </button>
      `;
      captureDiv.classList.add('filled');
    } else {
      captureDiv.innerHTML = `
        <div class="placeholder"><i class="fas fa-user"></i></div>
        <button type="button" class="remove-btn" onclick="removeCapture(${index})">
          <i class="fas fa-times"></i>
        </button>
      `;
      captureDiv.classList.remove('filled');
    }
  }
}

function removeCapture(index) {
  const arrayIndex = index - 1;
  const image = capturedImages[arrayIndex];
  if (!image) return;

  URL.revokeObjectURL(image.url);
  capturedImages.splice(arrayIndex, 1);
  updateCapturedImagesUI();
  showStatus('waiting', `${capturedImages.length}/${maxFaceImages} photos captured. Minimum required: ${minFaceImages}.`);
  updateStepUI();
}

function showStatus(type, message) {
  const statusElement = document.getElementById('captureStatus');
  statusElement.className = `capture-status ${type}`;

  const icons = {
    waiting: 'fa-camera',
    detecting: 'fa-spinner fa-spin',
    success: 'fa-check-circle',
    error: 'fa-exclamation-circle'
  };

  statusElement.innerHTML = `<i class="fas ${icons[type] || icons.waiting}"></i> ${escapeHtml(message)}`;
}

async function submitRegistration() {
  if (capturedImages.length < minFaceImages) {
    showStatus('error', `Capture at least ${minFaceImages} face photos first.`);
    return;
  }

  const nextBtn = document.getElementById('nextBtn');
  nextBtn.disabled = true;
  nextBtn.innerHTML = '<span class="spinner"></span> Registering...';

  try {
    const submitData = new FormData();
    submitData.append('name', formData.fullName);
    submitData.append('password', formData.password);
    submitData.append('department', formData.department);
    submitData.append('semester', formData.semester);
    submitData.append('batch', formData.batch);

    capturedImages.forEach((img, index) => {
      submitData.append(`face_image_${index + 1}`, img.blob, `face_${index + 1}.jpg`);
    });

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 120000);

    const response = await fetch('/api/students/register', {
      method: 'POST',
      body: submitData,
      credentials: 'same-origin',
      signal: controller.signal
    });

    clearTimeout(timeoutId);
    const result = await response.json();

    if (!response.ok || !result.success) {
      throw new Error(result.message || 'Registration failed');
    }

    stopCamera();
    currentStep = 4;
    updateStepUI();
    showSuccessScreen(result.student, result.face_verification_message);
  } catch (error) {
    console.error('Registration error:', error);
    alert('Registration failed: ' + (error.name === 'AbortError' ? 'Request timed out.' : error.message));
    nextBtn.disabled = false;
    nextBtn.innerHTML = '<i class="fas fa-check"></i> Complete Registration';
  }
}

function showSuccessScreen(student, faceMessage) {
  const successScreen = document.getElementById('successScreen');
  const studentInfo = document.getElementById('studentInfo');

  studentInfo.innerHTML = `
    ${studentInfoItem('Name', student.name)}
    ${studentInfoItem('Roll Number', student.roll_no)}
    ${studentInfoItem('Email', student.email)}
    ${studentInfoItem('Department', student.department)}
    ${studentInfoItem('Semester', 'Semester ' + student.semester)}
    ${studentInfoItem('Batch', student.batch)}
    ${studentInfoItem('Face Verification', '<span style="color:#48bb78"><i class="fas fa-check-circle"></i> Enabled</span>', true)}
    ${faceMessage ? `<div style="margin-top:12px;padding:12px;background:rgba(72,187,120,0.1);border-radius:8px;font-size:13px;color:#2f855a;">${escapeHtml(faceMessage)}</div>` : ''}
    <div style="margin-top:16px;">
      <button type="button" class="btn btn-success" onclick="window.location.href='/dashboard'" style="width:100%;">
        <i class="fas fa-th-large"></i> Go to Dashboard
      </button>
    </div>
  `;

  successScreen.classList.add('show');
}

function studentInfoItem(label, value, trustedHtml = false) {
  return `
    <div class="student-info-item">
      <span class="student-info-label">${escapeHtml(label)}</span>
      <span class="student-info-value">${trustedHtml ? value : escapeHtml(String(value ?? ''))}</span>
    </div>
  `;
}

function cameraErrorMessage(error) {
  if (error && error.name === 'NotAllowedError') {
    return 'Camera access was denied. Allow camera permission and try again.';
  }
  if (error && error.name === 'NotFoundError') {
    return 'No camera was found on this device.';
  }
  return 'Unable to start the camera. Please try again.';
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

window.addEventListener('beforeunload', () => {
  stopCamera();
  capturedImages.forEach(img => URL.revokeObjectURL(img.url));
});
