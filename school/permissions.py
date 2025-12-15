from rest_framework import permissions
from .models import UserRole

class IsAdmin(permissions.BasePermission):
    """
    Permission check for Admin users
    """
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            hasattr(request.user, 'profile') and
            request.user.profile.role == UserRole.ADMIN
        )

class IsTeacher(permissions.BasePermission):
    """
    Permission check for Teacher users
    """
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            hasattr(request.user, 'profile') and
            request.user.profile.role == UserRole.TEACHER
        
        )
        

class IsStudent(permissions.BasePermission):
    """
    Permission check for Student users
    """
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            hasattr(request.user, 'profile') and
            request.user.profile.role == UserRole.STUDENT
        )

class IsAdminOrTeacher(permissions.BasePermission):
    """
    Permission check for Admin or Teacher users
    """
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        
        if not hasattr(request.user, 'profile'):
            return False
        
        return request.user.profile.role in [UserRole.ADMIN, UserRole.TEACHER]

class IsOwnerOrAdmin(permissions.BasePermission):
    """
    Permission check - allow admin or owner of the object
    """
    def has_object_permission(self, request, view, obj):
        # Admin can access everything
        if hasattr(request.user, 'profile') and request.user.profile.role == UserRole.ADMIN:
            return True
        
        # Check if user is the owner (works for Student, Teacher models)
        if hasattr(obj, 'user_profile'):
            return obj.user_profile.user == request.user
        
        return False