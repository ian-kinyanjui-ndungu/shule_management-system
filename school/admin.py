from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from .models import (
    UserProfile, Student, Teacher, Classroom, Subject,
    Enrollment, Mark, Payment
)

# Inline admin for UserProfile
class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profile'
    fk_name = 'user'

# Extend UserAdmin
class UserAdmin(BaseUserAdmin):
    inlines = (UserProfileInline,)
    list_display = ('username', 'email', 'first_name', 'last_name', 'get_role', 'is_staff')
    list_filter = ('is_staff', 'is_superuser', 'is_active')
    
    def get_role(self, obj):
        return obj.profile.get_role_display() if hasattr(obj, 'profile') else 'No Profile'
    get_role.short_description = 'Role'
    
    def get_inline_instances(self, request, obj=None):
        if not obj:
            return list()
        return super(UserAdmin, self).get_inline_instances(request, obj)

# Re-register UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)

# UserProfile Admin
@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'phone')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'phone')
    ordering = ('user',)

# Student Admin
@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('admission_number', 'get_full_name', 'classroom', 'is_active', 'enrollment_date')
    list_filter = ('is_active', 'classroom', 'enrollment_date')
    search_fields = ('admission_number', 'user_profile__user__first_name', 'user_profile__user__last_name')
    ordering = ('admission_number',)
    
    def get_full_name(self, obj):
        return obj.user_profile.user.get_full_name()
    get_full_name.short_description = 'Full Name'

# Teacher Admin
@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ('employee_number', 'get_full_name', 'get_subjects', 'is_active', 'hire_date')
    list_filter = ('is_active', 'hire_date', 'subjects')
    search_fields = ('employee_number', 'user_profile__user__first_name', 'user_profile__user__last_name')
    filter_horizontal = ('subjects',)
    ordering = ('employee_number',)
    
    def get_full_name(self, obj):
        return obj.user_profile.user.get_full_name()
    get_full_name.short_description = 'Full Name'
    
    def get_subjects(self, obj):
        return ", ".join([subject.name for subject in obj.subjects.all()])
    get_subjects.short_description = 'Subjects'

# Classroom Admin
@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ('name', 'level', 'capacity', 'get_student_count', 'created_at')
    list_filter = ('level', 'created_at')
    search_fields = ('name', 'level')
    ordering = ('level', 'name')
    
    def get_student_count(self, obj):
        return obj.students.count()
    get_student_count.short_description = 'Students'

# Subject Admin
@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'get_teacher_count', 'created_at')
    search_fields = ('name', 'code')
    ordering = ('name',)
    
    def get_teacher_count(self, obj):
        return obj.teachers.count()
    get_teacher_count.short_description = 'Teachers'

# Enrollment Admin
@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ('student', 'classroom', 'academic_year', 'is_active', 'enrollment_date')
    list_filter = ('is_active', 'academic_year', 'classroom', 'enrollment_date')
    search_fields = ('student__admission_number', 'student__user_profile__user__first_name')
    ordering = ('-academic_year', 'classroom')

# Mark Admin
@admin.register(Mark)
class MarkAdmin(admin.ModelAdmin):
    list_display = ('student', 'subject', 'term', 'academic_year', 'score', 'max_score', 'get_percentage', 'get_grade', 'created_at')
    list_filter = ('term', 'academic_year', 'subject', 'classroom', 'created_at')
    search_fields = ('student__admission_number', 'student__user_profile__user__first_name', 'subject__name')
    ordering = ('-created_at',)
    
    def get_percentage(self, obj):
        return f"{obj.get_percentage():.2f}%"
    get_percentage.short_description = 'Percentage'
    
    def get_grade(self, obj):
        return obj.get_grade()
    get_grade.short_description = 'Grade'

# Payment Admin
@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'student', 'amount', 'phone_number', 'status', 'mpesa_receipt_number', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('student__admission_number', 'phone_number', 'mpesa_receipt_number', 'checkout_request_id')
    ordering = ('-created_at',)
    readonly_fields = ('checkout_request_id', 'merchant_request_id', 'mpesa_receipt_number', 'transaction_date')

# Customize admin site
admin.site.site_header = "School Management System"
admin.site.site_title = "School Admin"
admin.site.index_title = "Welcome to School Management System"