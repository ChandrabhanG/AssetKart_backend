"""
Admin URLs
Accessed via /api/admin/
"""
from django.urls import path
from .admin_views import (
    AdminDashboardStatsView,
    AdminUserListView,
    AdminUserDetailView,
    AdminUserActionView,
    AdminUserCreateAPIView,
    AdminRMListView,           # 🆕 NEW
    AdminRMAssignmentView,     # 🆕 NEW
    AdminRMCustomersView,      # 🆕 NEW
)
from accounts import admin_views

urlpatterns = [
    # Dashboard
    path('dashboard/stats/', AdminDashboardStatsView.as_view(), name='admin-dashboard-stats'),
    
    # User Management
    path('users/', AdminUserListView.as_view(), name='admin-user-list'),
    path('users/<int:user_id>/', AdminUserDetailView.as_view(), name='admin-user-detail'),
    path('users/<int:user_id>/action/', AdminUserActionView.as_view(), name='admin-user-action'),
    path('users/<int:user_id>/update/', admin_views.update_user, name='update_user'),
    path('users/create/', AdminUserCreateAPIView.as_view(), name='admin-user-create'),

        # 🆕 RM Management
    path('rms/', AdminRMListView.as_view(), name='admin-rm-list'),
    path('rms/<int:rm_id>/customers/', AdminRMCustomersView.as_view(), name='admin-rm-customers'),
    path('users/<int:customer_id>/assign-rm/', AdminRMAssignmentView.as_view(), name='admin-assign-rm'),
]