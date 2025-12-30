# rm/views.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, generics
from rest_framework.permissions import IsAuthenticated
from django.db.models import Sum, Count, Q, Avg
from django.utils import timezone
from datetime import timedelta

from relationship_manager.models import (
    RMProfile,
    CustomerRMAssignment,
    RMActivity,
    RMTarget,
    RMLead
)
from relationship_manager.serializers import (
    RMProfileSerializer,
    RMProfileListSerializer,
    CustomerRMAssignmentSerializer,
    AssignCustomerSerializer,
    RMActivitySerializer,
    CreateRMActivitySerializer,
    RMTargetSerializer,
    RMLeadSerializer,
    CreateRMLeadSerializer,
    RMDashboardSerializer,
    RMCustomerSerializer,
    TransferCustomerSerializer
)
from accounts.permissions import IsRelationshipManager, IsRMOrAdmin
from accounts.models import User

import logging
logger = logging.getLogger(__name__)


class RMDashboardView(APIView):
    """
    GET /api/rm/dashboard/
    RM Dashboard with comprehensive stats
    """
    permission_classes = [IsRelationshipManager]
    
    def get(self, request):
        try:
            rm_profile = request.user.rm_profile
            current_month = timezone.now().month
            current_year = timezone.now().year
            
            # Get assigned customers
            assignments = CustomerRMAssignment.objects.filter(
                rm=rm_profile,
                is_active=True,
                is_deleted=False
            )
            
            customer_ids = assignments.values_list('customer_id', flat=True)
            customers = User.objects.filter(id__in=customer_ids)
            
            # Customer stats
            total_customers = customers.count()
            active_customers = customers.filter(is_active=True).count()
            pending_kyc = customers.filter(kyc_status__in=['pending', 'submitted']).count()
            verified_kyc = customers.filter(kyc_status='verified').count()
            
            # Investment stats
            try:
                from investments.models import Investment
                investments = Investment.objects.filter(investor__in=customers)
                
                total_investments = investments.count()
                active_investments = investments.filter(status='active').count()
                total_investment_value = investments.aggregate(
                    total=Sum('amount')
                )['total'] or 0
            except Exception as e:
                logger.warning(f"Investment stats error: {e}")
                total_investments = 0
                active_investments = 0
                total_investment_value = 0
            
            # Payment stats
            try:
                from payments.models import Payment
                pending_payments = Payment.objects.filter(
                    investment__investor__in=customers,
                    status='pending'
                ).count()
            except Exception as e:
                logger.warning(f"Payment stats error: {e}")
                pending_payments = 0
            
            # Lead stats
            leads = RMLead.objects.filter(rm=rm_profile, is_deleted=False)
            total_leads = leads.count()
            active_leads = leads.filter(
                status__in=['new', 'contacted', 'interested']
            ).count()
            converted_leads = leads.filter(status='converted').count()
            
            # Activity stats
            pending_activities = RMActivity.objects.filter(
                rm=rm_profile,
                requires_followup=True,
                followup_date__gte=timezone.now()
            ).count()
            
            # Target stats
            try:
                current_target = RMTarget.objects.get(
                    rm=rm_profile,
                    month=current_month,
                    year=current_year
                )
                monthly_target = current_target.investment_target
                monthly_achieved = current_target.achieved_investment
                achievement_percentage = current_target.achievement_percentage
            except RMTarget.DoesNotExist:
                monthly_target = rm_profile.monthly_target
                monthly_achieved = 0
                achievement_percentage = 0
            
            dashboard_data = {
                'total_customers': total_customers,
                'active_customers': active_customers,
                'pending_kyc': pending_kyc,
                'verified_kyc': verified_kyc,
                'total_investments': total_investments,
                'active_investments': active_investments,
                'total_investment_value': total_investment_value,
                'pending_payments': pending_payments,
                'total_leads': total_leads,
                'active_leads': active_leads,
                'converted_leads': converted_leads,
                'pending_activities': pending_activities,
                'monthly_target': monthly_target,
                'monthly_achieved': monthly_achieved,
                'achievement_percentage': achievement_percentage,
            }
            
            serializer = RMDashboardSerializer(dashboard_data)
            
            return Response({
                'success': True,
                'data': serializer.data
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f"RM Dashboard error: {e}")
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)


class RMCustomerListView(APIView):
    """
    GET /api/rm/customers/
    List all customers assigned to RM
    """
    permission_classes = [IsRelationshipManager]
    
    def get(self, request):
        try:
            rm_profile = request.user.rm_profile
            
            # Get assigned customers
            assignments = CustomerRMAssignment.objects.filter(
                rm=rm_profile,
                is_active=True,
                is_deleted=False
            ).select_related('customer')
            
            customer_ids = assignments.values_list('customer_id', flat=True)
            customers = User.objects.filter(id__in=customer_ids)
            
            # Apply filters
            kyc_status = request.query_params.get('kyc_status')
            search = request.query_params.get('search')
            
            if kyc_status:
                customers = customers.filter(kyc_status=kyc_status)
            
            if search:
                customers = customers.filter(
                    Q(username__icontains=search) |
                    Q(email__icontains=search) |
                    Q(phone__icontains=search) |
                    Q(first_name__icontains=search) |
                    Q(last_name__icontains=search)
                )
            
            customers = customers.order_by('-date_joined')
            
            serializer = RMCustomerSerializer(customers, many=True)
            
            return Response({
                'success': True,
                'count': customers.count(),
                'data': serializer.data
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f"RM Customer List error: {e}")
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)


class RMCustomerDetailView(APIView):
    """
    GET /api/rm/customers/<id>/
    Get detailed customer information
    """
    permission_classes = [IsRelationshipManager]
    
    def get(self, request, customer_id):
        try:
            rm_profile = request.user.rm_profile
            
            # Verify customer is assigned to this RM
            assignment = CustomerRMAssignment.objects.filter(
                rm=rm_profile,
                customer_id=customer_id,
                is_active=True,
                is_deleted=False
            ).first()
            
            if not assignment:
                return Response({
                    'success': False,
                    'message': 'Customer not assigned to you'
                }, status=status.HTTP_403_FORBIDDEN)
            
            customer = assignment.customer
            serializer = RMCustomerSerializer(customer)
            
            # Get additional details
            customer_data = serializer.data
            
            # Recent activities
            recent_activities = RMActivity.objects.filter(
                rm=rm_profile,
                customer=customer
            ).order_by('-created_at')[:10]
            
            from rm.serializers import RMActivitySerializer
            customer_data['recent_activities'] = RMActivitySerializer(
                recent_activities, many=True
            ).data
            
            # Investment summary
            try:
                from investments.models import Investment
                investments = Investment.objects.filter(investor=customer)
                customer_data['investments_summary'] = {
                    'total': investments.count(),
                    'active': investments.filter(status='active').count(),
                    'completed': investments.filter(status='completed').count(),
                    'total_value': investments.aggregate(
                        total=Sum('amount')
                    )['total'] or 0
                }
            except:
                customer_data['investments_summary'] = None
            
            return Response({
                'success': True,
                'data': customer_data
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f"RM Customer Detail error: {e}")
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)


class AssignCustomerView(APIView):
    """
    POST /api/rm/customers/assign/
    Assign customer to RM (Admin/Manager only)
    """
    permission_classes = [IsRMOrAdmin]
    
    def post(self, request):
        try:
            serializer = AssignCustomerSerializer(
                data=request.data,
                context={'request': request}
            )
            
            if not serializer.is_valid():
                return Response({
                    'success': False,
                    'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            assignment = serializer.save()
            
            response_serializer = CustomerRMAssignmentSerializer(assignment)
            
            return Response({
                'success': True,
                'message': 'Customer assigned successfully',
                'data': response_serializer.data
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            logger.error(f"Assign customer error: {e}")
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)


class TransferCustomerView(APIView):
    """
    POST /api/rm/customers/transfer/
    Transfer customer to another RM
    """
    permission_classes = [IsRMOrAdmin]
    
    def post(self, request):
        try:
            serializer = TransferCustomerSerializer(data=request.data)
            
            if not serializer.is_valid():
                return Response({
                    'success': False,
                    'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            customer = serializer.validated_data['customer_id']
            new_rm = serializer.validated_data['new_rm_id']
            transfer_reason = serializer.validated_data['transfer_reason']
            
            # Get old assignment
            old_assignment = CustomerRMAssignment.objects.filter(
                customer=customer,
                is_active=True
            ).first()
            
            if not old_assignment:
                return Response({
                    'success': False,
                    'message': 'No active assignment found'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Deactivate old assignment
            old_rm = old_assignment.rm
            old_assignment.is_active = False
            old_assignment.save()
            
            # Create new assignment
            new_assignment = CustomerRMAssignment.objects.create(
                customer=customer,
                rm=new_rm,
                assignment_type='transfer',
                assigned_by=request.user,
                transferred_from=old_rm,
                transfer_reason=transfer_reason,
                is_active=True,
                is_primary=True
            )
            
            logger.info(
                f"Customer {customer.id} transferred from RM {old_rm.id} "
                f"to RM {new_rm.id} by {request.user.id}"
            )
            
            return Response({
                'success': True,
                'message': 'Customer transferred successfully'
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f"Transfer customer error: {e}")
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)


class RMActivityListView(generics.ListCreateAPIView):
    """
    GET /api/rm/activities/
    POST /api/rm/activities/
    List and create RM activities
    """
    permission_classes = [IsRelationshipManager]
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return CreateRMActivitySerializer
        return RMActivitySerializer
    
    def get_queryset(self):
        rm_profile = self.request.user.rm_profile
        return RMActivity.objects.filter(rm=rm_profile).order_by('-created_at')
    
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        
        # Apply filters
        activity_type = request.query_params.get('activity_type')
        customer_id = request.query_params.get('customer_id')
        requires_followup = request.query_params.get('requires_followup')
        
        if activity_type:
            queryset = queryset.filter(activity_type=activity_type)
        
        if customer_id:
            queryset = queryset.filter(customer_id=customer_id)
        
        if requires_followup:
            queryset = queryset.filter(requires_followup=True)
        
        serializer = self.get_serializer(queryset, many=True)
        
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        activity = serializer.save()
        
        response_serializer = RMActivitySerializer(activity)
        
        return Response({
            'success': True,
            'message': 'Activity created successfully',
            'data': response_serializer.data
        }, status=status.HTTP_201_CREATED)
    

# rm/views.py (Part 2 - Add these to the same file)

class RMLeadListView(generics.ListCreateAPIView):
    """
    GET /api/rm/leads/
    POST /api/rm/leads/
    List and create RM leads
    """
    permission_classes = [IsRelationshipManager]
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return CreateRMLeadSerializer
        return RMLeadSerializer
    
    def get_queryset(self):
        rm_profile = self.request.user.rm_profile
        return RMLead.objects.filter(
            rm=rm_profile,
            is_deleted=False
        ).order_by('-created_at')
    
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        
        # Apply filters
        status_filter = request.query_params.get('status')
        source = request.query_params.get('source')
        search = request.query_params.get('search')
        
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        if source:
            queryset = queryset.filter(source=source)
        
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(phone__icontains=search) |
                Q(email__icontains=search)
            )
        
        serializer = self.get_serializer(queryset, many=True)
        
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        lead = serializer.save()
        
        response_serializer = RMLeadSerializer(lead)
        
        return Response({
            'success': True,
            'message': 'Lead created successfully',
            'data': response_serializer.data
        }, status=status.HTTP_201_CREATED)


class RMLeadDetailView(APIView):
    """
    GET /api/rm/leads/<id>/
    PUT /api/rm/leads/<id>/
    DELETE /api/rm/leads/<id>/
    Manage individual lead
    """
    permission_classes = [IsRelationshipManager]
    
    def get_lead(self, request, lead_id):
        """Helper to get lead"""
        rm_profile = request.user.rm_profile
        try:
            return RMLead.objects.get(
                id=lead_id,
                rm=rm_profile,
                is_deleted=False
            )
        except RMLead.DoesNotExist:
            return None
    
    def get(self, request, lead_id):
        """Get lead details"""
        lead = self.get_lead(request, lead_id)
        
        if not lead:
            return Response({
                'success': False,
                'message': 'Lead not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = RMLeadSerializer(lead)
        
        return Response({
            'success': True,
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    
    def put(self, request, lead_id):
        """Update lead"""
        lead = self.get_lead(request, lead_id)
        
        if not lead:
            return Response({
                'success': False,
                'message': 'Lead not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = RMLeadSerializer(lead, data=request.data, partial=True)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        serializer.save()
        
        return Response({
            'success': True,
            'message': 'Lead updated successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    
    def delete(self, request, lead_id):
        """Soft delete lead"""
        lead = self.get_lead(request, lead_id)
        
        if not lead:
            return Response({
                'success': False,
                'message': 'Lead not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        lead.is_deleted = True
        lead.deleted_at = timezone.now()
        lead.deleted_by = request.user
        lead.save()
        
        return Response({
            'success': True,
            'message': 'Lead deleted successfully'
        }, status=status.HTTP_200_OK)


class RMTargetListView(APIView):
    """
    GET /api/rm/targets/
    View RM targets
    """
    permission_classes = [IsRelationshipManager]
    
    def get(self, request):
        try:
            rm_profile = request.user.rm_profile
            
            # Get filter parameters
            year = request.query_params.get('year', timezone.now().year)
            
            targets = RMTarget.objects.filter(
                rm=rm_profile,
                year=year
            ).order_by('-month')
            
            serializer = RMTargetSerializer(targets, many=True)
            
            return Response({
                'success': True,
                'count': targets.count(),
                'data': serializer.data
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)


class RMProfileListView(generics.ListAPIView):
    """
    GET /api/rm/profiles/
    List all RM profiles (Admin only)
    """
    permission_classes = [IsRMOrAdmin]
    serializer_class = RMProfileListSerializer
    queryset = RMProfile.objects.filter(is_active=True).order_by('user__first_name')
    
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        
        # Apply filters
        department = request.query_params.get('department')
        is_available = request.query_params.get('is_available')
        
        if department:
            queryset = queryset.filter(department=department)
        
        if is_available is not None:
            is_available_bool = is_available.lower() == 'true'
            queryset = queryset.filter(is_available=is_available_bool)
        
        serializer = self.get_serializer(queryset, many=True)
        
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        }, status=status.HTTP_200_OK)


class RMReportsView(APIView):
    """
    GET /api/rm/reports/
    RM performance reports
    """
    permission_classes = [IsRelationshipManager]
    
    def get(self, request):
        try:
            rm_profile = request.user.rm_profile
            
            # Date range
            days = int(request.query_params.get('days', 30))
            start_date = timezone.now() - timedelta(days=days)
            
            # Get assigned customers
            assignments = CustomerRMAssignment.objects.filter(
                rm=rm_profile,
                is_active=True,
                is_deleted=False
            )
            customer_ids = assignments.values_list('customer_id', flat=True)
            customers = User.objects.filter(id__in=customer_ids)
            
            # Activity stats
            activities = RMActivity.objects.filter(
                rm=rm_profile,
                created_at__gte=start_date
            )
            
            activity_summary = activities.values('activity_type').annotate(
                count=Count('id')
            )
            
            # Lead stats
            leads = RMLead.objects.filter(
                rm=rm_profile,
                is_deleted=False
            )
            
            lead_stats = {
                'new': leads.filter(
                    created_at__gte=start_date
                ).count(),
                'converted': leads.filter(
                    status='converted',
                    converted_at__gte=start_date
                ).count(),
                'conversion_rate': 0
            }
            
            if lead_stats['new'] > 0:
                lead_stats['conversion_rate'] = (
                    lead_stats['converted'] / lead_stats['new']
                ) * 100
            
            # Investment stats
            try:
                from investments.models import Investment
                new_investments = Investment.objects.filter(
                    investor__in=customers,
                    created_at__gte=start_date
                ).aggregate(
                    count=Count('id'),
                    total_value=Sum('amount')
                )
            except:
                new_investments = {'count': 0, 'total_value': 0}
            
            report_data = {
                'period': f'Last {days} days',
                'start_date': start_date,
                'end_date': timezone.now(),
                'customer_stats': {
                    'total': customers.count(),
                    'new': customers.filter(date_joined__gte=start_date).count(),
                    'verified_kyc': customers.filter(
                        kyc_verified_at__gte=start_date
                    ).count(),
                },
                'activity_stats': {
                    'total_activities': activities.count(),
                    'by_type': list(activity_summary)
                },
                'lead_stats': lead_stats,
                'investment_stats': new_investments,
            }
            
            return Response({
                'success': True,
                'data': report_data
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f"RM Reports error: {e}")
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)


class RMKYCPendingView(APIView):
    """
    GET /api/rm/kyc/pending/
    Get customers with pending KYC
    """
    permission_classes = [IsRelationshipManager]
    
    def get(self, request):
        try:
            rm_profile = request.user.rm_profile
            
            # Get assigned customers with pending KYC
            assignments = CustomerRMAssignment.objects.filter(
                rm=rm_profile,
                is_active=True,
                is_deleted=False
            )
            customer_ids = assignments.values_list('customer_id', flat=True)
            
            pending_kyc_customers = User.objects.filter(
                id__in=customer_ids,
                kyc_status__in=['pending', 'submitted']
            ).order_by('-created_at')
            
            serializer = RMCustomerSerializer(pending_kyc_customers, many=True)
            
            return Response({
                'success': True,
                'count': pending_kyc_customers.count(),
                'data': serializer.data
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)    