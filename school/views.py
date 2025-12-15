from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Avg, Count, Sum
from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
import json
import csv
from datetime import datetime

from .models import (
    UserProfile, Student, Teacher, Classroom, Subject,
    Mark, Payment, Enrollment, UserRole, PaymentStatus
)
from .forms import (
    UserRegistrationForm, StudentForm, TeacherForm, MarkEntryForm,
    PaymentInitiateForm, ClassroomForm, SubjectForm
)
from .serializers import (
    StudentSerializer, TeacherSerializer, MarkSerializer,
    PaymentSerializer, ClassroomSerializer, SubjectSerializer,
    MarkCreateSerializer
)
from .decorators import admin_required, teacher_required, student_required, admin_or_teacher_required
from .permissions import IsAdmin, IsTeacher, IsStudent, IsAdminOrTeacher
from .payments import DarajaAPI
from django.views.decorators.csrf import csrf_exempt

# ==================== Authentication Views ====================

@csrf_exempt
def login_view(request):
    """User login view"""
    if request.user.is_authenticated:
        return redirect('school:dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)

            # Create profile only if missing (avoid UNIQUE constraint failures)
            default_role = UserRole.ADMIN if (user.is_superuser or user.is_staff) else UserRole.STUDENT
            profile, created = UserProfile.objects.get_or_create(
                user=user,
                defaults={'role': default_role}
            )
            if created:
                messages.info(request, 'Profile created. Please complete your profile setup.')

            messages.success(request, f'Welcome back, {user.get_full_name()}!')
            return redirect('school:dashboard')
        else:
            messages.error(request, 'Invalid username or password')
    
    return render(request, 'school/login.html')

@login_required
def register_view(request):
    """Admin-only user registration view. Self-registration disabled."""
    if not (request.user.is_staff or request.user.is_superuser):
        messages.error(request, 'Self-registration is disabled. Please contact the administrator.')
        return redirect('school:login')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'User {user.username} created successfully!')
            return redirect('school:dashboard')
    else:
        form = UserRegistrationForm()
    
    return render(request, 'school/register.html', {'form': form})

def logout_view(request):
    """User logout view"""
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('school:login')

# ==================== Dashboard Views ====================

@login_required
def dashboard_view(request):
    """Main dashboard - redirects based on user role"""
    
    # Ensure a profile exists (idempotent)
    default_role = UserRole.ADMIN if (request.user.is_superuser or request.user.is_staff) else UserRole.STUDENT
    profile, _ = UserProfile.objects.get_or_create(
        user=request.user,
        defaults={'role': default_role}
    )
    
    # Rest of your existing code...
    # Auto-correct role based on linked records
    if hasattr(profile, 'teacher') and profile.role != UserRole.TEACHER:
        profile.role = UserRole.TEACHER
        profile.save(update_fields=['role'])
    elif hasattr(profile, 'student') and profile.role != UserRole.STUDENT:
        profile.role = UserRole.STUDENT
        profile.save(update_fields=['role'])

    role = profile.role
    
    if role == UserRole.ADMIN:
        return redirect('school:admin_dashboard')
    elif role == UserRole.TEACHER:
        if not hasattr(profile, 'teacher'):
            messages.error(request, 'Your account is missing a teacher record. Please contact the administrator.')
            logout(request)
            return redirect('school:login')
        return redirect('school:teacher_dashboard')
    elif role == UserRole.STUDENT:
        if not hasattr(profile, 'student'):
            messages.error(request, 'Your account is missing a student record. Please contact the administrator.')
            logout(request)
            return redirect('school:login')
        return redirect('school:student_dashboard')
    else:
        messages.error(request, 'Invalid user role')
        logout(request)
        return redirect('school:login')

@login_required
@admin_required
def admin_dashboard(request):
    """Administrator dashboard"""
    context = {
        'total_students': Student.objects.filter(is_active=True).count(),
        'total_teachers': Teacher.objects.filter(is_active=True).count(),
        'total_classrooms': Classroom.objects.count(),
        'total_subjects': Subject.objects.count(),
        'recent_payments': Payment.objects.select_related('student').order_by('-created_at')[:10],
        'total_revenue': Payment.objects.filter(status=PaymentStatus.SUCCESS).aggregate(Sum('amount'))['amount__sum'] or 0,
    }
    return render(request, 'school/admin_dashboard.html', context)

@login_required
@teacher_required
def teacher_dashboard(request):
    """Teacher dashboard"""
    # Guard: ensure teacher profile exists
    if not hasattr(request.user.profile, 'teacher'):
        messages.error(request, 'Your account is missing a teacher record. Please contact the administrator to link your teacher profile.')
        return redirect('school:logout')

    teacher = request.user.profile.teacher
    
    context = {
        'teacher': teacher,
        'subjects': teacher.subjects.all(),
        'recent_marks': Mark.objects.filter(teacher=teacher).select_related('student', 'subject').order_by('-created_at')[:10],
        'total_marks_entered': Mark.objects.filter(teacher=teacher).count(),
    }
    return render(request, 'school/teacher_dashboard.html', context)

@login_required
@student_required
def student_dashboard(request):
    """Student dashboard"""
    # Guard: ensure student profile exists
    if not hasattr(request.user.profile, 'student'):
        messages.error(request, 'Your account is missing a student record. Please contact the administrator.')
        return redirect('school:logout')

    student = request.user.profile.student
    
    # Get student's marks
    marks = Mark.objects.filter(student=student).select_related('subject', 'teacher')
    
    # Calculate average
    total_percentage = sum([mark.get_percentage() for mark in marks])
    average = total_percentage / marks.count() if marks.count() > 0 else 0
    
    # Get payment summary
    total_paid = Payment.objects.filter(student=student, status=PaymentStatus.SUCCESS).aggregate(Sum('amount'))['amount__sum'] or 0
    pending_payments = Payment.objects.filter(student=student, status=PaymentStatus.PENDING).count()
    
    context = {
        'student': student,
        'marks': marks,
        'average': average,
        'total_paid': total_paid,
        'pending_payments': pending_payments,
        'recent_payments': Payment.objects.filter(student=student).order_by('-created_at')[:5],
    }
    return render(request, 'school/student_dashboard.html', context)

# ==================== Student Management ====================

@login_required
@admin_required
def student_list(request):
    """List all students"""
    students = Student.objects.select_related('user_profile__user', 'classroom').filter(is_active=True)
    return render(request, 'school/student_list.html', {'students': students})

@login_required
@admin_required
def student_create(request):
    """Create new student"""
    if request.method == 'POST':
        form = StudentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Student created successfully!')
            return redirect('school:student_list')
    else:
        form = StudentForm()
    
    return render(request, 'school/student_form.html', {'form': form, 'action': 'Create'})

# ==================== Teacher Management ====================

@login_required
@admin_required
def teacher_list(request):
    """List all teachers"""
    teachers = Teacher.objects.select_related('user_profile__user').prefetch_related('subjects').filter(is_active=True)
    return render(request, 'school/teacher_list.html', {'teachers': teachers})

# ==================== Marks Management ====================

@login_required
@admin_or_teacher_required
def mark_entry(request):
    """Enter marks for students"""
    if request.method == 'POST':
        form = MarkEntryForm(request.POST)
        if form.is_valid():
            mark = form.save(commit=False)
            if hasattr(request.user.profile, 'teacher'):
                mark.teacher = request.user.profile.teacher
            mark.save()
            messages.success(request, 'Mark entered successfully!')
            return redirect('school:mark_entry')
    else:
        form = MarkEntryForm()
    
    recent_marks = Mark.objects.select_related('student', 'subject', 'teacher').order_by('-created_at')[:20]
    
    return render(request, 'school/enter_marks.html', {'form': form, 'recent_marks': recent_marks})

@login_required
def view_marks(request):
    """View marks based on user role"""
    if request.user.profile.role == UserRole.STUDENT:
        student = request.user.profile.student
        marks = Mark.objects.filter(student=student).select_related('subject', 'teacher')
    else:
        marks = Mark.objects.select_related('student', 'subject', 'teacher').order_by('-created_at')
    
    return render(request, 'school/view_marks.html', {'marks': marks})

@login_required
@teacher_required
def export_marks_csv(request):
    """Export marks to CSV"""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="marks_export.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Admission No', 'Student Name', 'Subject', 'Term', 'Score', 'Max Score', 'Percentage', 'Grade'])
    
    teacher = request.user.profile.teacher
    marks = Mark.objects.filter(teacher=teacher).select_related('student', 'subject')
    
    for mark in marks:
        writer.writerow([
            mark.student.admission_number,
            mark.student.user_profile.user.get_full_name(),
            mark.subject.name,
            mark.get_term_display(),
            mark.score,
            mark.max_score,
            f"{mark.get_percentage():.2f}%",
            mark.get_grade()
        ])
    
    return response

# ==================== Payment Views ====================

@login_required
@student_required
def payment_page(request):
    """Student payment page"""
    student = request.user.profile.student
    
    if request.method == 'POST':
        form = PaymentInitiateForm(request.POST, student=student)
        if form.is_valid():
            amount = form.cleaned_data['amount']
            phone_number = form.cleaned_data['phone_number']
            reference = form.cleaned_data.get('reference', 'School Fees')
            
            # Create payment record
            payment = Payment.objects.create(
                student=student,
                amount=amount,
                phone_number=phone_number,
                reference=reference,
                status=PaymentStatus.PENDING
            )
            
            # Initiate STK Push
            daraja = DarajaAPI()
            result = daraja.initiate_stk_push(
                phone_number=phone_number,
                amount=amount,
                account_reference=f"STUDENT-{student.admission_number}",
                transaction_desc=reference
            )
            
            if result.get('success'):
                payment.checkout_request_id = result.get('checkout_request_id')
                payment.merchant_request_id = result.get('merchant_request_id')
                payment.save()
                
                messages.success(request, 'Payment initiated! Please enter your M-Pesa PIN.')
                return redirect('school:payment_status', payment_id=payment.id)
            else:
                payment.status = PaymentStatus.FAILED
                payment.save()
                messages.error(request, f"Payment failed: {result.get('message')}")
    else:
        form = PaymentInitiateForm(student=student)
    
    payments = Payment.objects.filter(student=student).order_by('-created_at')
    
    # Calculate fee summary
    total_fee = student.fee_amount
    total_paid = student.get_total_paid()
    balance = student.get_balance()
    
    context = {
        'form': form,
        'payments': payments,
        'student': student,
        'total_fee': total_fee,
        'total_paid': total_paid,
        'balance': balance,
    }
    
    return render(request, 'school/payment_page.html', context)

@login_required
@student_required
def payment_status(request, payment_id):
    """Check payment status"""
    payment = get_object_or_404(Payment, id=payment_id, student=request.user.profile.student)
    return render(request, 'school/payment_status.html', {'payment': payment})

@csrf_exempt
def daraja_callback(request):
    """Daraja API callback endpoint"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            
            # Extract callback data
            result_code = data['Body']['stkCallback']['ResultCode']
            result_desc = data['Body']['stkCallback']['ResultDesc']
            checkout_request_id = data['Body']['stkCallback']['CheckoutRequestID']
            
            # Find the payment
            try:
                payment = Payment.objects.get(checkout_request_id=checkout_request_id)
                
                if result_code == 0:  # Success
                    # Extract M-Pesa receipt number
                    callback_metadata = data['Body']['stkCallback'].get('CallbackMetadata', {})
                    items = callback_metadata.get('Item', [])
                    
                    for item in items:
                        if item['Name'] == 'MpesaReceiptNumber':
                            payment.mpesa_receipt_number = item['Value']
                        elif item['Name'] == 'TransactionDate':
                            payment.transaction_date = datetime.strptime(str(item['Value']), '%Y%m%d%H%M%S')
                    
                    payment.status = PaymentStatus.SUCCESS
                else:
                    payment.status = PaymentStatus.FAILED
                
                payment.save()
                
            except Payment.DoesNotExist:
                pass
            
            return JsonResponse({'ResultCode': 0, 'ResultDesc': 'Success'})
            
        except Exception as e:
            return JsonResponse({'ResultCode': 1, 'ResultDesc': str(e)})
    
    return JsonResponse({'ResultCode': 1, 'ResultDesc': 'Invalid request method'})

# ==================== Classroom Management ====================

@login_required
@admin_required
def classroom_list(request):
    """List all classrooms"""
    classrooms = Classroom.objects.annotate(student_count=Count('students'))
    return render(request, 'school/classroom_list.html', {'classrooms': classrooms})

@login_required
@admin_required
def classroom_create(request):
    """Create new classroom"""
    if request.method == 'POST':
        form = ClassroomForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Classroom created successfully!')
            return redirect('school:classroom_list')
    else:
        form = ClassroomForm()
    
    return render(request, 'school/classroom_form.html', {'form': form, 'action': 'Create'})

# ==================== Subject Management ====================

@login_required
@admin_required
def subject_list(request):
    """List all subjects"""
    subjects = Subject.objects.all()
    return render(request, 'school/subject_list.html', {'subjects': subjects})

@login_required
@admin_required
def subject_create(request):
    """Create new subject"""
    if request.method == 'POST':
        form = SubjectForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Subject created successfully!')
            return redirect('school:subject_list')
    else:
        form = SubjectForm()
    
    return render(request, 'school/subject_form.html', {'form': form, 'action': 'Create'})

# ==================== API Views (Django REST Framework) ====================

@api_view(['GET'])
@permission_classes([IsAuthenticated, IsStudent])
def api_student_marks(request, student_id):
    """API endpoint to get student marks"""
    try:
        student = Student.objects.get(id=student_id)
        
        # Check if requesting user is the student or admin
        if request.user.profile.role == UserRole.STUDENT:
            if student.user_profile != request.user.profile:
                return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)
        
        marks = Mark.objects.filter(student=student)
        serializer = MarkSerializer(marks, many=True)
        return Response(serializer.data)
    
    except Student.DoesNotExist:
        return Response({'error': 'Student not found'}, status=status.HTTP_404_NOT_FOUND)

@api_view(['POST'])
@permission_classes([IsAuthenticated, IsAdminOrTeacher])
def api_create_mark(request):
    """API endpoint to create a mark"""
    serializer = MarkCreateSerializer(data=request.data, context={'request': request})
    
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@permission_classes([IsAuthenticated, IsStudent])
def api_initiate_payment(request):
    """API endpoint to initiate STK push"""
    student = request.user.profile.student
    
    amount = request.data.get('amount')
    phone_number = request.data.get('phone_number')
    reference = request.data.get('reference', 'School Fees')
    
    if not amount or not phone_number:
        return Response({'error': 'Amount and phone number are required'}, status=status.HTTP_400_BAD_REQUEST)
    
    # Create payment record
    payment = Payment.objects.create(
        student=student,
        amount=amount,
        phone_number=phone_number,
        reference=reference,
        status=PaymentStatus.PENDING
    )
    
    # Initiate STK Push
    daraja = DarajaAPI()
    result = daraja.initiate_stk_push(
        phone_number=phone_number,
        amount=amount,
        account_reference=f"STUDENT-{student.admission_number}",
        transaction_desc=reference
    )
    
    if result.get('success'):
        payment.checkout_request_id = result.get('checkout_request_id')
        payment.merchant_request_id = result.get('merchant_request_id')
        payment.save()
        
        serializer = PaymentSerializer(payment)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    else:
        payment.status = PaymentStatus.FAILED
        payment.save()
        return Response({'error': result.get('message')}, status=status.HTTP_400_BAD_REQUEST)