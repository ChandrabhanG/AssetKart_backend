"""
Admin Views
APIs for admin dashboard
"""
from rest_framework import status, generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.db.models import Sum, Count, Q
from compliance.models import KYC
from properties.models import Property
from investments.models import Investment
from .permissions import IsAdmin
from .admin_serializers import (
    AdminUserListSerializer,
    AdminUserDetailSerializer,
    AdminUserActionSerializer,
    AdminDashboardStatsSerializer,
    UserCreateSerializer,
)
import logging

User = get_user_model()
logger = logging.getLogger(__name__)


# ========================================
# ADMIN DASHBOARD STATS
# ========================================

class AdminDashboardStatsView(APIView):
    """
    GET /api/admin/dashboard/stats/
    
    Get dashboard statistics
    """
    permission_classes = [IsAuthenticated, IsAdmin]
    
    def get(self, request):
        try:
            # Calculate stats
            stats = {
                'total_users': User.objects.count(),
                'verified_users': User.objects.filter(is_verified=True).count(),
                'suspended_users': User.objects.filter(is_suspended=True).count(),

                                # 🆕 RM Stats
                'total_rms': User.objects.filter(role__slug='relationship_manager', is_active=True).count(),
                'total_customers': User.objects.filter(role__slug='customer', is_active=True).count(),
                'customers_with_rm': User.objects.filter(role__slug='customer', assigned_rm__isnull=False, is_active=True).count(),
                'customers_without_rm': User.objects.filter(role__slug='customer', assigned_rm__isnull=True, is_active=True).count(),
                
                'pending_kyc': KYC.objects.filter(status__in=['pending', 'under_review']).count(),
                'approved_kyc': KYC.objects.filter(status='verified').count(),
                'rejected_kyc': KYC.objects.filter(status='rejected').count(),
                'total_properties': Property.objects.count(),
                'published_properties': Property.objects.filter(status='published').count(),
                'total_investments': Investment.objects.count(),
                'total_investment_amount': Investment.objects.filter(
                    status='approved'  # 👈 Changed to match your Investment model status
                ).aggregate(total=Sum('amount'))['total'] or 0,
            }
            
            serializer = AdminDashboardStatsSerializer(stats)
            
            return Response({
                'success': True,
                'data': serializer.data
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f"❌ Error fetching admin stats: {str(e)}")
            return Response({
                'success': False,
                'message': 'Failed to fetch statistics'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ========================================
# USER MANAGEMENT
# ========================================

class AdminUserListView(generics.ListAPIView):
    """
    GET /api/admin/users/
    
    List all users with filters
    Query params:
    - search: Search by name, email, phone
    - is_verified: Filter by verification status
    - is_suspended: Filter by suspension status
    - role: Filter by role slug
    """
    permission_classes = [IsAuthenticated, IsAdmin]
    serializer_class = AdminUserListSerializer
    
    def get_queryset(self):
        queryset = User.objects.all().select_related('role').order_by('-date_joined')
        
        # Search
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(username__icontains=search) |
                Q(email__icontains=search) |
                Q(phone__icontains=search)
            )
        
        # Filter by verification
        is_verified = self.request.query_params.get('is_verified')
        if is_verified is not None:
            queryset = queryset.filter(is_verified=is_verified.lower() == 'true')
        
        # Filter by suspension
        is_suspended = self.request.query_params.get('is_suspended')
        if is_suspended is not None:
            queryset = queryset.filter(is_suspended=is_suspended.lower() == 'true')
        
        # Filter by role
        role = self.request.query_params.get('role')
        if role:
            queryset = queryset.filter(role__slug=role)
        
        return queryset


class AdminUserDetailView(APIView):
    """
    GET /api/admin/users/{user_id}/
    
    Get detailed user information
    """
    permission_classes = [IsAuthenticated, IsAdmin]
    
    def get(self, request, user_id):
        try:
            user = User.objects.select_related('role').get(id=user_id)
            serializer = AdminUserDetailSerializer(user)
            
            return Response({
                'success': True,
                'data': serializer.data
            }, status=status.HTTP_200_OK)
            
        except User.DoesNotExist:
            return Response({
                'success': False,
                'message': 'User not found'
            }, status=status.HTTP_404_NOT_FOUND)


class AdminUserActionView(APIView):
    """
    POST /api/admin/users/{user_id}/action/
    
    Perform actions on user (verify, suspend, unsuspend, block, unblock)
    
    Body:
    {
        "action": "suspend",
        "reason": "Suspicious activity"
    }
    """
    permission_classes = [IsAuthenticated, IsAdmin]
    
    def post(self, request, user_id):
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({
                'success': False,
                'message': 'User not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Prevent admin from acting on themselves
        if user.id == request.user.id:
            return Response({
                'success': False,
                'message': 'You cannot perform actions on your own account'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = AdminUserActionSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        action = serializer.validated_data['action']
        reason = serializer.validated_data.get('reason', '')
        
        # Perform action
        if action == 'verify':
            user.is_verified = True
            user.save()
            message = f'User {user.username} verified successfully'
            
        elif action == 'suspend':
            user.is_suspended = True
            user.suspended_reason = reason
            user.suspended_at = timezone.now()
            user.save()
            message = f'User {user.username} suspended'
            
        elif action == 'unsuspend':
            user.is_suspended = False
            user.suspended_reason = None
            user.suspended_at = None
            user.save()
            message = f'User {user.username} unsuspended'
            
        elif action == 'block':
            user.is_blocked = True
            user.blocked_reason = reason
            user.blocked_at = timezone.now()
            user.blocked_by = request.user
            user.save()
            message = f'User {user.username} blocked'
            
        elif action == 'unblock':
            user.is_blocked = False
            user.blocked_reason = ''
            user.blocked_at = None
            user.blocked_by = None
            user.save()
            message = f'User {user.username} unblocked'
        
        logger.info(f"✅ Admin {request.user.username} performed '{action}' on user {user.username}")
        
        return Response({
            'success': True,
            'message': message,
            'data': AdminUserDetailSerializer(user).data
        }, status=status.HTTP_200_OK)
    
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from accounts.models import User
from accounts.admin_serializers import UserUpdateSerializer

@api_view(['PUT', 'PATCH'])
@permission_classes([IsAuthenticated])  # Can restrict to admin if needed
def update_user(request, user_id):
    """
    Update user details.
    """
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({"success": False, "error": "User not found"}, status=status.HTTP_404_NOT_FOUND)
    
    serializer = UserUpdateSerializer(user, data=request.data, partial=True)  # partial=True allows PATCH
    if serializer.is_valid():
        serializer.save()
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)
    else:
        return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
    
   
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from accounts.models import User
from accounts.admin_serializers import UserUpdateSerializer

@api_view(['PUT', 'PATCH'])
@permission_classes([IsAuthenticated])  # Can restrict to admin if needed
def update_user(request, user_id):
    """
    Update user details.
    """
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({"success": False, "error": "User not found"}, status=status.HTTP_404_NOT_FOUND)
    
    serializer = UserUpdateSerializer(user, data=request.data, partial=True)  # partial=True allows PATCH
    if serializer.is_valid():
        serializer.save()
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)
    else:
        return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)



from rest_framework import status, permissions

class AdminUserCreateAPIView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request):
        serializer = UserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        return Response(
            {
                "success": True,
                "message": "User created successfully",
                "data": {
                    "id": user.id,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "email": user.email,
                    "phone": user.phone,
                }
            },
            status=status.HTTP_201_CREATED
        )
    



# Add these new views at the end of the file

class AdminRMListView(APIView):
    """
    GET /api/admin/rms/
    
    List all Relationship Managers with customer count
    """
    permission_classes = [IsAuthenticated, IsAdmin]
    
    def get(self, request):
        rms = User.objects.filter(
            role__slug='relationship_manager',
            is_active=True
        ).annotate(
            customer_count=Count('managed_customers', filter=Q(managed_customers__is_active=True))
        ).values(
            'id', 
            'username', 
            'first_name', 
            'last_name', 
            'email', 
            'phone',
            'customer_count',
            'is_active',
            'date_joined'
        ).order_by('-customer_count')
        
        return Response({
            'success': True,
            'count': len(rms),
            'data': list(rms)
        }, status=status.HTTP_200_OK)


class AdminRMAssignmentView(APIView):
    """
    POST /api/admin/users/{customer_id}/assign-rm/
    
    Assign or change RM for a customer
    
    Body:
    {
        "rm_id": 123
    }
    """
    permission_classes = [IsAuthenticated, IsAdmin]
    
    def post(self, request, customer_id):
        try:
            customer = User.objects.get(id=customer_id)
        except User.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Customer not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Validate that this is a customer
        if customer.role and customer.role.slug != 'customer':
            return Response({
                'success': False,
                'message': 'Can only assign RM to customers'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        rm_id = request.data.get('rm_id')
        
        if not rm_id:
            return Response({
                'success': False,
                'message': 'rm_id is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            rm = User.objects.get(
                id=rm_id, 
                role__slug='relationship_manager',
                is_active=True
            )
        except User.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Relationship Manager not found or inactive'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Store old RM for logging
        old_rm = customer.assigned_rm
        
        # Assign RM to customer
        customer.assigned_rm = rm
        customer.save(update_fields=['assigned_rm'])
        
        if old_rm:
            logger.info(f"✅ Admin {request.user.username} changed RM for {customer.username} from {old_rm.username} to {rm.username}")
        else:
            logger.info(f"✅ Admin {request.user.username} assigned RM {rm.username} to customer {customer.username}")
        
        return Response({
            'success': True,
            'message': f'RM {rm.username} assigned to customer {customer.username}',
            'data': {
                'customer': {
                    'id': customer.id,
                    'username': customer.username,
                    'email': customer.email,
                    'phone': customer.phone,
                },
                'assigned_rm': {
                    'id': rm.id,
                    'username': rm.username,
                    'first_name': rm.first_name,
                    'last_name': rm.last_name,
                    'email': rm.email,
                    'phone': rm.phone,
                },
                'previous_rm': {
                    'id': old_rm.id,
                    'username': old_rm.username,
                } if old_rm else None
            }
        }, status=status.HTTP_200_OK)
    
    def delete(self, request, customer_id):
        """
        DELETE /api/admin/users/{customer_id}/assign-rm/
        
        Remove RM assignment from customer
        """
        try:
            customer = User.objects.get(id=customer_id)
        except User.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Customer not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not customer.assigned_rm:
            return Response({
                'success': False,
                'message': 'No RM assigned to this customer'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        old_rm = customer.assigned_rm
        customer.assigned_rm = None
        customer.save(update_fields=['assigned_rm'])
        
        logger.info(f"✅ Admin {request.user.username} removed RM {old_rm.username} from customer {customer.username}")
        
        return Response({
            'success': True,
            'message': f'RM removed from customer {customer.username}',
        }, status=status.HTTP_200_OK)


class AdminRMCustomersView(APIView):
    """
    GET /api/admin/rms/{rm_id}/customers/
    
    Get all customers assigned to a specific RM
    """
    permission_classes = [IsAuthenticated, IsAdmin]
    
    def get(self, request, rm_id):
        try:
            rm = User.objects.get(
                id=rm_id,
                role__slug='relationship_manager'
            )
        except User.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Relationship Manager not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        customers = User.objects.filter(
            assigned_rm=rm,
            is_active=True
        ).values(
            'id',
            'username',
            'first_name',
            'last_name',
            'email',
            'phone',
            'kyc_status',
            'date_joined',
            'last_login'
        ).order_by('-date_joined')
        
        return Response({
            'success': True,
            'rm': {
                'id': rm.id,
                'username': rm.username,
                'first_name': rm.first_name,
                'last_name': rm.last_name,
                'email': rm.email,
            },
            'customer_count': len(customers),
            'customers': list(customers)
        }, status=status.HTTP_200_OK)
