# rm/urls.py
from django.urls import path
from relationship_manager.views import (
    RMDashboardView,
    RMCustomerListView,
    RMCustomerDetailView,
    AssignCustomerView,
    TransferCustomerView,
    RMActivityListView,
    RMLeadListView,
    RMLeadDetailView,
    RMTargetListView,
    RMProfileListView,
    RMReportsView,
    RMKYCPendingView,
)

app_name = 'relationship_manager'

urlpatterns = [
    # Dashboard
    path('dashboard/', RMDashboardView.as_view(), name='dashboard'),
    
    # Customer Management
    path('customers/', RMCustomerListView.as_view(), name='customer-list'),
    path('customers/<int:customer_id>/', RMCustomerDetailView.as_view(), name='customer-detail'),
    path('customers/assign/', AssignCustomerView.as_view(), name='customer-assign'),
    path('customers/transfer/', TransferCustomerView.as_view(), name='customer-transfer'),
    
    # Activities
    path('activities/', RMActivityListView.as_view(), name='activity-list'),
    
    # Leads
    path('leads/', RMLeadListView.as_view(), name='lead-list'),
    path('leads/<int:lead_id>/', RMLeadDetailView.as_view(), name='lead-detail'),
    
    # Targets
    path('targets/', RMTargetListView.as_view(), name='target-list'),
    
    # RM Profiles (Admin)
    path('profiles/', RMProfileListView.as_view(), name='profile-list'),
    
    # Reports
    path('reports/', RMReportsView.as_view(), name='reports'),
    
    # KYC
    path('kyc/pending/', RMKYCPendingView.as_view(), name='kyc-pending'),
]