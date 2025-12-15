from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import redirect
from functools import wraps
from .models import UserRole

def role_required(allowed_roles):
    """
    Decorator to check if user has required role
    Usage: @role_required([UserRole.ADMIN, UserRole.TEACHER])
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('school:login')
            
            if not hasattr(request.user, 'profile'):
                from django.contrib.auth import logout
                logout(request)
                return redirect('school:login')
            
            if request.user.profile.role not in allowed_roles:
                from django.contrib import messages
                messages.error(request, 'You do not have permission to access this page.')
                return redirect('school:login')
            
            return view_func(request, *args, **kwargs)
        return wrapped_view
    return decorator

def admin_required(view_func):
    """
    Decorator specifically for admin-only views
    """
    return role_required([UserRole.ADMIN])(view_func)

def teacher_required(view_func):
    """
    Decorator specifically for teacher-only views
    """
    return role_required([UserRole.TEACHER])(view_func)

def student_required(view_func):
    """
    Decorator specifically for student-only views
    """
    return role_required([UserRole.STUDENT])(view_func)

def admin_or_teacher_required(view_func):
    """
    Decorator for views accessible to both admin and teachers
    """
    return role_required([UserRole.ADMIN, UserRole.TEACHER])(view_func)