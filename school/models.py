from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db.models.signals import post_save
from django.dispatch import receiver

# User Roles
class UserRole(models.TextChoices):
    ADMIN = 'ADMIN', 'Administrator'
    TEACHER = 'TEACHER', 'Teacher'
    STUDENT = 'STUDENT', 'Student'

# Extended User Profile
class UserProfile(models.Model):
    class UserRole(models.TextChoices):
        STUDENT = 'STUDENT', 'Student'
        TEACHER = 'TEACHER', 'Teacher'
        ADMIN = 'ADMIN', 'Administrator'
        PARENT = 'PARENT', 'Parent'

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=10, choices=UserRole.choices, default=UserRole.STUDENT)
    phone = models.CharField(max_length=15, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    def __str__(self):
        return f"{self.user.username} - {self.role}"

    class Meta:
        verbose_name = "User Profile"
        verbose_name_plural = "User Profiles"

# Classroom
class Classroom(models.Model):
    name = models.CharField(max_length=100, unique=True)  # e.g., "Form 1A", "Grade 5B"
    level = models.CharField(max_length=50)  # e.g., "Primary", "Secondary", "Form 1"
    capacity = models.PositiveIntegerField(default=40)
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.level})"

    class Meta:
        verbose_name = "Classroom"
        verbose_name_plural = "Classrooms"
        ordering = ['level', 'name']

# Subject
class Subject(models.Model):
    name = models.CharField(max_length=100, unique=True)  # e.g., "Mathematics", "English"
    code = models.CharField(max_length=10, unique=True)  # e.g., "MATH101"
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.code} - {self.name}"

    class Meta:
        verbose_name = "Subject"
        verbose_name_plural = "Subjects"
        ordering = ['name']

# Student
class Student(models.Model):
    user_profile = models.OneToOneField(UserProfile, on_delete=models.CASCADE, related_name='student')
    admission_number = models.CharField(max_length=20, unique=True)
    classroom = models.ForeignKey(Classroom, on_delete=models.SET_NULL, null=True, related_name='students')
    parent_name = models.CharField(max_length=200, blank=True, null=True)
    parent_phone = models.CharField(max_length=15, blank=True, null=True)
    parent_email = models.EmailField(blank=True, null=True)
    enrollment_date = models.DateField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    # Fee management - set by admin
    fee_amount = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=0,
        validators=[MinValueValidator(0)],
        help_text="Total fee amount set by admin for this student"
    )

    def get_total_paid(self):
        """Calculate total amount paid by this student"""
        from django.db.models import Sum
        total = self.payments.filter(status=PaymentStatus.SUCCESS).aggregate(Sum('amount'))['amount__sum']
        return total or 0
    
    def get_balance(self):
        """Calculate remaining balance (fee_amount - total_paid)"""
        return self.fee_amount - self.get_total_paid()

    def __str__(self):
        return f"{self.admission_number} - {self.user_profile.user.get_full_name()}"

    class Meta:
        verbose_name = "Student"
        verbose_name_plural = "Students"
        ordering = ['admission_number']

# Teacher
class Teacher(models.Model):
    user_profile = models.OneToOneField(UserProfile, on_delete=models.CASCADE, related_name='teacher')
    employee_number = models.CharField(max_length=20, unique=True)
    subjects = models.ManyToManyField(Subject, related_name='teachers')
    qualification = models.CharField(max_length=200, blank=True, null=True)
    hire_date = models.DateField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.employee_number} - {self.user_profile.user.get_full_name()}"

    class Meta:
        verbose_name = "Teacher"
        verbose_name_plural = "Teachers"
        ordering = ['employee_number']

# Enrollment (Student to Classroom per Academic Year)
class Enrollment(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='enrollments')
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name='enrollments')
    academic_year = models.CharField(max_length=9)  # e.g., "2024/2025"
    enrollment_date = models.DateField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.student.admission_number} - {self.classroom.name} ({self.academic_year})"

    class Meta:
        verbose_name = "Enrollment"
        verbose_name_plural = "Enrollments"
        unique_together = ['student', 'classroom', 'academic_year']
        ordering = ['-academic_year']

# Term
class Term(models.TextChoices):
    TERM_1 = 'TERM_1', 'Term 1'
    TERM_2 = 'TERM_2', 'Term 2'
    TERM_3 = 'TERM_3', 'Term 3'

# Mark/Grade
class Mark(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='marks')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='marks')
    teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, related_name='marks_entered')
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name='marks')
    term = models.CharField(max_length=10, choices=Term.choices)
    academic_year = models.CharField(max_length=9)  # e.g., "2024/2025"
    score = models.DecimalField(
        max_digits=5, 
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    max_score = models.DecimalField(
        max_digits=5, 
        decimal_places=2,
        default=100,
        validators=[MinValueValidator(0)]
    )
    remarks = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.student.admission_number} - {self.subject.code} - {self.term} ({self.score}/{self.max_score})"

    def get_percentage(self):
        if self.max_score > 0:
            return (self.score / self.max_score) * 100
        return 0

    def get_grade(self):
        percentage = self.get_percentage()
        if percentage >= 80:
            return 'A'
        elif percentage >= 70:
            return 'B'
        elif percentage >= 60:
            return 'C'
        elif percentage >= 50:
            return 'D'
        else:
            return 'E'

    class Meta:
        verbose_name = "Mark"
        verbose_name_plural = "Marks"
        unique_together = ['student', 'subject', 'term', 'academic_year']
        ordering = ['-created_at']

# Payment Status
class PaymentStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    SUCCESS = 'SUCCESS', 'Success'
    FAILED = 'FAILED', 'Failed'
    CANCELLED = 'CANCELLED', 'Cancelled'

# Payment
class Payment(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(1)])
    phone_number = models.CharField(max_length=15)
    reference = models.CharField(max_length=100, blank=True, null=True)  # e.g., "Term 1 Fees"
    status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    
    # Daraja/M-Pesa specific fields
    checkout_request_id = models.CharField(max_length=100, unique=True, blank=True, null=True)
    merchant_request_id = models.CharField(max_length=100, blank=True, null=True)
    mpesa_receipt_number = models.CharField(max_length=50, blank=True, null=True)
    transaction_date = models.DateTimeField(blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Payment {self.id} - {self.student.admission_number} - KES {self.amount} ({self.status})"

    class Meta:
        verbose_name = "Payment"
        verbose_name_plural = "Payments"
        ordering = ['-created_at']


# Signal to automatically create UserProfile when a User is created
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.get_or_create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    if hasattr(instance, 'profile'):
        instance.profile.save()