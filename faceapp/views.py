from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib import messages
from django.utils import timezone
from .models import Student, Attendance
from .forms import StudentForm
from django.core.mail import send_mail
from django.conf import settings
import face_recognition, pickle, os
from PIL import Image
import numpy as np
import base64
from io import BytesIO
import logging
from datetime import date

# Set up logging
logger = logging.getLogger(__name__)

def load_encodings():
    """Load face encodings from pickle file"""
    try:
        if os.path.exists('faceapp/ml/encodings.pkl'):
            with open('faceapp/ml/encodings.pkl', 'rb') as f:
                return pickle.load(f)
    except Exception as e:
        logger.error(f"Error loading encodings: {e}")
    return {}

def save_encodings(encodings):
    """Save face encodings to pickle file"""
    try:
        # Ensure directory exists
        os.makedirs('faceapp/ml', exist_ok=True)
        with open('faceapp/ml/encodings.pkl', 'wb') as f:
            pickle.dump(encodings, f)
        return True
    except Exception as e:
        logger.error(f"Error saving encodings: {e}")
        return False

def register(request):
    """Register a new student with face encoding"""
    if request.method == 'POST':
        form = StudentForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                student = form.save()
                logger.info(f"Student saved: {student.roll_no}")
                
                # Check if photo exists and is accessible
                if not student.photo or not os.path.exists(student.photo.path):
                    messages.error(request, "Photo file not found or not uploaded properly.")
                    student.delete()
                    return render(request, 'register.html', {'form': form})
                
                # Load and process the image
                try:
                    image = face_recognition.load_image_file(student.photo.path)
                    logger.info(f"Image loaded successfully for {student.roll_no}")
                except Exception as e:
                    messages.error(request, f"Error loading image: {str(e)}")
                    student.delete()
                    return render(request, 'register.html', {'form': form})
                
                # Get face encodings
                try:
                    face_encodings = face_recognition.face_encodings(image)
                    if not face_encodings:
                        messages.error(request, "No face detected in the uploaded image. Please upload a clear photo with a visible face.")
                        student.delete()
                        return render(request, 'register.html', {'form': form})
                    
                    encoding = face_encodings[0]
                    logger.info(f"Face encoding generated for {student.roll_no}")
                except Exception as e:
                    messages.error(request, f"Error processing face: {str(e)}")
                    student.delete()
                    return render(request, 'register.html', {'form': form})
                
                # Save encodings
                try:
                    encodings = load_encodings()
                    encodings[student.roll_no] = encoding
                    
                    if save_encodings(encodings):
                        messages.success(request, f"Student {student.name} registered successfully!")
                        logger.info(f"Encodings saved for {student.roll_no}")
                        return redirect('mark_attendance')
                    else:
                        messages.error(request, "Error saving face encoding. Please try again.")
                        student.delete()
                        return render(request, 'register.html', {'form': form})
                        
                except Exception as e:
                    messages.error(request, f"Error saving face data: {str(e)}")
                    student.delete()
                    return render(request, 'register.html', {'form': form})
                    
            except Exception as e:
                messages.error(request, f"Registration failed: {str(e)}")
                logger.error(f"Registration error: {e}")
                return render(request, 'register.html', {'form': form})
        else:
            # Form validation errors
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field.title()}: {error}")
            logger.error(f"Form validation errors: {form.errors}")
    else:
        form = StudentForm()
    
    return render(request, 'register.html', {'form': form})

def is_live_face(img):
    """Placeholder for anti-spoofing logic"""
    # You should implement proper liveness detection here
    return True

def mark_attendance(request):
    """Mark attendance using face recognition"""
    if request.method == 'POST':
        image_data = request.POST.get('image_data')
        if image_data:
            try:
                # Decode base64 image
                format, imgstr = image_data.split(';base64,') 
                img_bytes = base64.b64decode(imgstr)
                img = Image.open(BytesIO(img_bytes)).convert('RGB')

                if not is_live_face(img):
                    return JsonResponse({'error': 'Spoofing detected'})

                current_encoding = face_recognition.face_encodings(np.array(img))
                if not current_encoding:
                    return JsonResponse({'error': 'No face detected in the image'})
                current_encoding = current_encoding[0]

                # Compare with known students
                known_encodings = load_encodings()
                if not known_encodings:
                    return JsonResponse({'error': 'No registered students found. Please register first.'})
                
                for roll_no, known_encoding in known_encodings.items():
                    try:
                        match = face_recognition.compare_faces([known_encoding], current_encoding, tolerance=0.6)[0]
                        if match:
                            student = Student.objects.get(roll_no=roll_no)

                            # Avoid duplicate attendance
                            attendance, created = Attendance.objects.get_or_create(
                                student=student, 
                                date=timezone.now().date()
                            )

                            # Email confirmation
                            try:
                                send_mail(
                                    subject="Attendance Confirmed",
                                    message=f"Hi {student.name},\n\nYour attendance has been marked for {timezone.now().date()}.\n\nThank you!",
                                    from_email=settings.EMAIL_HOST_USER,
                                    recipient_list=[student.email],
                                    fail_silently=True,
                                )
                            except Exception as e:
                                logger.error(f"Email sending failed: {e}")
                            
                            return JsonResponse({
                                'success': True, 
                                'roll_no': roll_no,
                                'name': student.name,
                                'already_marked': not created
                            })
                    except Student.DoesNotExist:
                        logger.error(f"Student with roll_no {roll_no} not found in database")
                        continue
                
                return JsonResponse({'error': 'Face not recognized. Please ensure you are registered.'})
            
            except Exception as e:
                logger.error(f"Attendance marking error: {e}")
                return JsonResponse({'error': f'Processing error: {str(e)}'})

        return JsonResponse({'error': 'No image data received'})
    
    return render(request, 'attendance.html')

def admin_dashboard(request):
    """Admin dashboard showing all attendance records"""
    records = Attendance.objects.select_related('student').order_by('-timestamp')
    
    # Calculate statistics properly
    total_records = records.count()
    unique_students = records.values('student').distinct().count()
    unique_dates = records.values('date').distinct().count()
    
    context = {
        'records': records,
        'total_records': total_records,
        'unique_students': unique_students,
        'unique_dates': unique_dates,
    }
    
    return render(request, 'dashboard.html', context)