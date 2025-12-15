from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    UserProfile, Student, Teacher, Classroom, Subject,
    Enrollment, Mark, Payment
)


# ==================== User Serializers ====================

class UserSerializer(serializers.ModelSerializer):
    """Serializer for Django User model"""
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'full_name']
        read_only_fields = ['id']

    def get_full_name(self, obj):
        return obj.get_full_name()


class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for UserProfile with nested User data"""
    user = UserSerializer(read_only=True)
    role_display = serializers.CharField(source='get_role_display', read_only=True)

    class Meta:
        model = UserProfile
        fields = [
            'id', 'user', 'role', 'role_display', 'phone',
            'date_of_birth', 'address', 'profile_picture',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# ==================== Classroom Serializers ====================

class ClassroomSerializer(serializers.ModelSerializer):
    """Serializer for Classroom model"""
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = Classroom
        fields = [
            'id', 'name', 'level', 'capacity', 'description',
            'student_count', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']

    def get_student_count(self, obj):
        return obj.students.count()


class ClassroomDetailSerializer(serializers.ModelSerializer):
    """Detailed Classroom serializer with students list"""
    students = serializers.SerializerMethodField()
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = Classroom
        fields = [
            'id', 'name', 'level', 'capacity', 'description',
            'students', 'student_count', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']

    def get_students(self, obj):
        from .models import Student
        students = Student.objects.filter(classroom=obj, is_active=True)
        return StudentSerializer(students, many=True).data

    def get_student_count(self, obj):
        return obj.students.filter(is_active=True).count()


# ==================== Subject Serializers ====================

class SubjectSerializer(serializers.ModelSerializer):
    """Serializer for Subject model"""
    teacher_count = serializers.SerializerMethodField()

    class Meta:
        model = Subject
        fields = ['id', 'name', 'code', 'description', 'teacher_count', 'created_at']
        read_only_fields = ['id', 'created_at']

    def get_teacher_count(self, obj):
        return obj.teachers.count()


# ==================== Student Serializers ====================

class StudentSerializer(serializers.ModelSerializer):
    """Serializer for Student model"""
    user_profile = UserProfileSerializer(read_only=True)
    classroom_name = serializers.CharField(source='classroom.name', read_only=True)
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = [
            'id', 'user_profile', 'admission_number', 'classroom',
            'classroom_name', 'parent_name', 'parent_phone', 'parent_email',
            'enrollment_date', 'is_active', 'full_name'
        ]
        read_only_fields = ['id', 'enrollment_date']

    def get_full_name(self, obj):
        return obj.user_profile.user.get_full_name()


class StudentDetailSerializer(serializers.ModelSerializer):
    """Detailed Student serializer with marks and payments"""
    user_profile = UserProfileSerializer(read_only=True)
    classroom = ClassroomSerializer(read_only=True)
    marks = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()
    average_score = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = [
            'id', 'user_profile', 'admission_number', 'classroom',
            'parent_name', 'parent_phone', 'parent_email',
            'enrollment_date', 'is_active', 'marks', 'payments',
            'average_score'
        ]
        read_only_fields = ['id', 'enrollment_date']

    def get_marks(self, obj):
        marks = Mark.objects.filter(student=obj).select_related('subject', 'teacher')
        return MarkSerializer(marks, many=True).data

    def get_payments(self, obj):
        payments = Payment.objects.filter(student=obj).order_by('-created_at')[:5]
        return PaymentSerializer(payments, many=True).data

    def get_average_score(self, obj):
        marks = Mark.objects.filter(student=obj)
        if marks.exists():
            total_percentage = sum([mark.get_percentage() for mark in marks])
            return round(total_percentage / marks.count(), 2)
        return 0


# ==================== Teacher Serializers ====================

class TeacherSerializer(serializers.ModelSerializer):
    """Serializer for Teacher model"""
    user_profile = UserProfileSerializer(read_only=True)
    subjects = SubjectSerializer(many=True, read_only=True)
    full_name = serializers.SerializerMethodField()
    marks_entered = serializers.SerializerMethodField()

    class Meta:
        model = Teacher
        fields = [
            'id', 'user_profile', 'employee_number', 'subjects',
            'qualification', 'hire_date', 'is_active', 'full_name',
            'marks_entered'
        ]
        read_only_fields = ['id', 'hire_date']

    def get_full_name(self, obj):
        return obj.user_profile.user.get_full_name()

    def get_marks_entered(self, obj):
        return Mark.objects.filter(teacher=obj).count()


# ==================== Mark Serializers ====================

class MarkSerializer(serializers.ModelSerializer):
    """Serializer for Mark model with calculated fields"""
    student_name = serializers.CharField(
        source='student.user_profile.user.get_full_name',
        read_only=True
    )
    student_admission = serializers.CharField(
        source='student.admission_number',
        read_only=True
    )
    subject_name = serializers.CharField(source='subject.name', read_only=True)
    subject_code = serializers.CharField(source='subject.code', read_only=True)
    teacher_name = serializers.CharField(
        source='teacher.user_profile.user.get_full_name',
        read_only=True
    )
    classroom_name = serializers.CharField(source='classroom.name', read_only=True)
    term_display = serializers.CharField(source='get_term_display', read_only=True)
    percentage = serializers.SerializerMethodField()
    grade = serializers.SerializerMethodField()

    class Meta:
        model = Mark
        fields = [
            'id', 'student', 'student_name', 'student_admission',
            'subject', 'subject_name', 'subject_code',
            'teacher', 'teacher_name',
            'classroom', 'classroom_name',
            'term', 'term_display', 'academic_year',
            'score', 'max_score', 'percentage', 'grade',
            'remarks', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_percentage(self, obj):
        return round(obj.get_percentage(), 2)

    def get_grade(self, obj):
        return obj.get_grade()


class MarkCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating new marks"""

    class Meta:
        model = Mark
        fields = [
            'student', 'subject', 'classroom', 'term',
            'academic_year', 'score', 'max_score', 'remarks'
        ]

    def validate(self, data):
        """Validate mark data"""
        # Check if mark already exists for this student/subject/term/year
        if Mark.objects.filter(
                student=data['student'],
                subject=data['subject'],
                term=data['term'],
                academic_year=data['academic_year']
        ).exists():
            raise serializers.ValidationError(
                "A mark already exists for this student, subject, term, and academic year."
            )

        # Validate score is not greater than max_score
        if data['score'] > data['max_score']:
            raise serializers.ValidationError(
                "Score cannot be greater than max score."
            )

        return data

    def create(self, validated_data):
        """Create mark and automatically assign teacher"""
        # Get teacher from context (set in view)
        teacher = self.context['request'].user.profile.teacher
        validated_data['teacher'] = teacher
        return super().create(validated_data)


class MarkUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating existing marks"""

    class Meta:
        model = Mark
        fields = ['score', 'max_score', 'remarks']

    def validate(self, data):
        """Validate update data"""
        score = data.get('score', self.instance.score)
        max_score = data.get('max_score', self.instance.max_score)

        if score > max_score:
            raise serializers.ValidationError(
                "Score cannot be greater than max score."
            )

        return data


# ==================== Payment Serializers ====================

class PaymentSerializer(serializers.ModelSerializer):
    """Serializer for Payment model"""
    student_name = serializers.CharField(
        source='student.user_profile.user.get_full_name',
        read_only=True
    )
    admission_number = serializers.CharField(
        source='student.admission_number',
        read_only=True
    )
    status_display = serializers.CharField(
        source='get_status_display',
        read_only=True
    )

    class Meta:
        model = Payment
        fields = [
            'id', 'student', 'student_name', 'admission_number',
            'amount', 'phone_number', 'reference',
            'status', 'status_display',
            'checkout_request_id', 'merchant_request_id',
            'mpesa_receipt_number', 'transaction_date',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'status', 'checkout_request_id', 'merchant_request_id',
            'mpesa_receipt_number', 'transaction_date',
            'created_at', 'updated_at'
        ]


class PaymentCreateSerializer(serializers.ModelSerializer):
    """Serializer for initiating payments"""

    class Meta:
        model = Payment
        fields = ['student', 'amount', 'phone_number', 'reference']

    def validate_amount(self, value):
        """Validate payment amount"""
        if value < 1:
            raise serializers.ValidationError("Amount must be at least 1.")
        if value > 500000:
            raise serializers.ValidationError("Amount cannot exceed 500,000.")
        return value

    def validate_phone_number(self, value):
        """Validate phone number format"""
        # Remove any spaces or special characters
        cleaned = ''.join(filter(str.isdigit, value))

        # Check format
        if not cleaned.startswith('254'):
            if cleaned.startswith('0'):
                cleaned = '254' + cleaned[1:]
            else:
                raise serializers.ValidationError(
                    "Phone number must start with 254 or 0."
                )

        if len(cleaned) != 12:
            raise serializers.ValidationError(
                "Phone number must be 12 digits (254XXXXXXXXX)."
            )

        return cleaned


# ==================== Enrollment Serializers ====================

class EnrollmentSerializer(serializers.ModelSerializer):
    """Serializer for Enrollment model"""
    student_name = serializers.CharField(
        source='student.user_profile.user.get_full_name',
        read_only=True
    )
    student_admission = serializers.CharField(
        source='student.admission_number',
        read_only=True
    )
    classroom_name = serializers.CharField(source='classroom.name', read_only=True)

    class Meta:
        model = Enrollment
        fields = [
            'id', 'student', 'student_name', 'student_admission',
            'classroom', 'classroom_name',
            'academic_year', 'enrollment_date', 'is_active'
        ]
        read_only_fields = ['id', 'enrollment_date']


class EnrollmentCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating enrollments"""

    class Meta:
        model = Enrollment
        fields = ['student', 'classroom', 'academic_year']

    def validate(self, data):
        """Validate enrollment doesn't already exist"""
        if Enrollment.objects.filter(
                student=data['student'],
                classroom=data['classroom'],
                academic_year=data['academic_year']
        ).exists():
            raise serializers.ValidationError(
                "Student is already enrolled in this classroom for this academic year."
            )
        return data


# ==================== Statistics Serializers ====================

class StudentStatisticsSerializer(serializers.Serializer):
    """Serializer for student statistics"""
    total_marks = serializers.IntegerField()
    average_score = serializers.FloatField()
    highest_score = serializers.FloatField()
    lowest_score = serializers.FloatField()
    total_payments = serializers.DecimalField(max_digits=10, decimal_places=2)
    pending_payments = serializers.IntegerField()


class TeacherStatisticsSerializer(serializers.Serializer):
    """Serializer for teacher statistics"""
    marks_entered = serializers.IntegerField()
    subjects_teaching = serializers.IntegerField()
    students_taught = serializers.IntegerField()


class AdminStatisticsSerializer(serializers.Serializer):
    """Serializer for admin dashboard statistics"""
    total_students = serializers.IntegerField()
    total_teachers = serializers.IntegerField()
    total_classrooms = serializers.IntegerField()
    total_subjects = serializers.IntegerField()
    total_revenue = serializers.DecimalField(max_digits=10, decimal_places=2)
    pending_payments = serializers.IntegerField()
    recent_marks_count = serializers.IntegerField()
    active_students = serializers.IntegerField()