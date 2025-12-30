# rm/serializers.py
from rest_framework import serializers
from relationship_manager.models import (
    RMProfile,
    CustomerRMAssignment,
    RMActivity,
    RMTarget,
    RMLead
)
from accounts.models import User
from accounts.serializers import UserSerializer


class RMProfileSerializer(serializers.ModelSerializer):
    """RM Profile serializer"""
    user = UserSerializer(read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role__slug='relationship_manager'),
        source='user',
        write_only=True
    )
    reporting_manager_name = serializers.CharField(
        source='reporting_manager.get_full_name',
        read_only=True
    )
    total_customers = serializers.IntegerField(read_only=True)
    active_leads = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = RMProfile
        fields = [
            'id', 'user', 'user_id', 'employee_id', 'department',
            'office_phone', 'office_email', 'joining_date',
            'reporting_manager', 'reporting_manager_name',
            'monthly_target', 'is_active', 'is_available',
            'specialization', 'notes', 'total_customers',
            'active_leads', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class RMProfileListSerializer(serializers.ModelSerializer):
    """Simplified RM profile for lists"""
    name = serializers.CharField(source='user.get_full_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    phone = serializers.CharField(source='user.phone', read_only=True)
    total_customers = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = RMProfile
        fields = [
            'id', 'name', 'email', 'phone', 'employee_id',
            'department', 'is_active', 'is_available',
            'total_customers'
        ]


class CustomerRMAssignmentSerializer(serializers.ModelSerializer):
    """Customer-RM assignment serializer"""
    customer_name = serializers.CharField(
        source='customer.get_full_name',
        read_only=True
    )
    customer_phone = serializers.CharField(
        source='customer.phone',
        read_only=True
    )
    rm_name = serializers.CharField(
        source='rm.user.get_full_name',
        read_only=True
    )
    assigned_by_name = serializers.CharField(
        source='assigned_by.get_full_name',
        read_only=True
    )
    
    class Meta:
        model = CustomerRMAssignment
        fields = [
            'id', 'customer', 'customer_name', 'customer_phone',
            'rm', 'rm_name', 'assigned_by', 'assigned_by_name',
            'assignment_date', 'assignment_type', 'is_active',
            'is_primary', 'transferred_from', 'transfer_reason',
            'notes', 'created_at'
        ]
        read_only_fields = ['assignment_date', 'created_at']


class AssignCustomerSerializer(serializers.Serializer):
    """Assign customer to RM"""
    customer_id = serializers.IntegerField()
    rm_id = serializers.IntegerField()
    assignment_type = serializers.ChoiceField(
        choices=['manual', 'auto', 'transfer'],
        default='manual'
    )
    notes = serializers.CharField(required=False, allow_blank=True)
    
    def validate_customer_id(self, value):
        try:
            customer = User.objects.get(id=value, role__slug='customer')
            return customer
        except User.DoesNotExist:
            raise serializers.ValidationError("Customer not found")
    
    def validate_rm_id(self, value):
        try:
            rm_profile = RMProfile.objects.get(id=value, is_active=True)
            return rm_profile
        except RMProfile.DoesNotExist:
            raise serializers.ValidationError("RM not found or inactive")
    
    def create(self, validated_data):
        customer = validated_data['customer_id']
        rm = validated_data['rm_id']
        
        # Deactivate old assignments
        CustomerRMAssignment.objects.filter(
            customer=customer,
            is_active=True
        ).update(is_active=False)
        
        # Create new assignment
        assignment = CustomerRMAssignment.objects.create(
            customer=customer,
            rm=rm,
            assignment_type=validated_data['assignment_type'],
            notes=validated_data.get('notes', ''),
            assigned_by=self.context.get('request').user,
            is_active=True,
            is_primary=True
        )
        
        return assignment


class RMActivitySerializer(serializers.ModelSerializer):
    """RM activity serializer"""
    rm_name = serializers.CharField(
        source='rm.user.get_full_name',
        read_only=True
    )
    customer_name = serializers.CharField(
        source='customer.get_full_name',
        read_only=True
    )
    activity_type_display = serializers.CharField(
        source='get_activity_type_display',
        read_only=True
    )
    
    class Meta:
        model = RMActivity
        fields = [
            'id', 'rm', 'rm_name', 'customer', 'customer_name',
            'activity_type', 'activity_type_display', 'title',
            'description', 'outcome', 'requires_followup',
            'followup_date', 'followup_notes', 'duration_minutes',
            'related_investment_id', 'related_property_id',
            'attachment', 'created_at'
        ]
        read_only_fields = ['created_at']


class CreateRMActivitySerializer(serializers.ModelSerializer):
    """Create RM activity"""
    class Meta:
        model = RMActivity
        fields = [
            'customer', 'activity_type', 'title', 'description',
            'outcome', 'requires_followup', 'followup_date',
            'followup_notes', 'duration_minutes',
            'related_investment_id', 'related_property_id',
            'attachment'
        ]
    
    def create(self, validated_data):
        # Get RM from request user
        request = self.context.get('request')
        rm_profile = request.user.rm_profile
        
        activity = RMActivity.objects.create(
            rm=rm_profile,
            **validated_data
        )
        return activity


class RMTargetSerializer(serializers.ModelSerializer):
    """RM target serializer"""
    rm_name = serializers.CharField(
        source='rm.user.get_full_name',
        read_only=True
    )
    
    class Meta:
        model = RMTarget
        fields = [
            'id', 'rm', 'rm_name', 'month', 'year', 'quarter',
            'investment_target', 'customer_target', 'conversion_target',
            'achieved_investment', 'achieved_customers', 'achieved_conversion',
            'is_achieved', 'achievement_percentage', 'incentive_amount',
            'set_by', 'created_at'
        ]
        read_only_fields = ['achievement_percentage', 'is_achieved', 'created_at']


class RMLeadSerializer(serializers.ModelSerializer):
    """RM lead serializer"""
    rm_name = serializers.CharField(
        source='rm.user.get_full_name',
        read_only=True
    )
    status_display = serializers.CharField(
        source='get_status_display',
        read_only=True
    )
    
    class Meta:
        model = RMLead
        fields = [
            'id', 'rm', 'rm_name', 'name', 'phone', 'email',
            'source', 'status', 'status_display',
            'interested_property_id', 'budget_min', 'budget_max',
            'converted_customer', 'converted_at', 'last_contacted',
            'next_followup', 'notes', 'created_at'
        ]
        read_only_fields = ['converted_at', 'created_at']


class CreateRMLeadSerializer(serializers.ModelSerializer):
    """Create RM lead"""
    class Meta:
        model = RMLead
        fields = [
            'name', 'phone', 'email', 'source',
            'interested_property_id', 'budget_min', 'budget_max',
            'notes'
        ]
    
    def create(self, validated_data):
        request = self.context.get('request')
        rm_profile = request.user.rm_profile
        
        lead = RMLead.objects.create(
            rm=rm_profile,
            status='new',
            **validated_data
        )
        return lead


class RMDashboardSerializer(serializers.Serializer):
    """RM dashboard stats"""
    total_customers = serializers.IntegerField()
    active_customers = serializers.IntegerField()
    pending_kyc = serializers.IntegerField()
    verified_kyc = serializers.IntegerField()
    total_investments = serializers.IntegerField()
    active_investments = serializers.IntegerField()
    total_investment_value = serializers.DecimalField(max_digits=15, decimal_places=2)
    pending_payments = serializers.IntegerField()
    total_leads = serializers.IntegerField()
    active_leads = serializers.IntegerField()
    converted_leads = serializers.IntegerField()
    pending_activities = serializers.IntegerField()
    monthly_target = serializers.DecimalField(max_digits=15, decimal_places=2)
    monthly_achieved = serializers.DecimalField(max_digits=15, decimal_places=2)
    achievement_percentage = serializers.DecimalField(max_digits=5, decimal_places=2)


class RMCustomerSerializer(serializers.ModelSerializer):
    """Customer details for RM"""
    kyc_status_display = serializers.CharField(
        source='get_kyc_status_display',
        read_only=True
    )
    total_investments = serializers.SerializerMethodField()
    total_invested = serializers.SerializerMethodField()
    last_activity = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'phone', 'first_name', 'last_name',
            'kyc_status', 'kyc_status_display', 'is_active',
            'total_investments', 'total_invested', 'last_activity',
            'date_joined'
        ]
    
    def get_total_investments(self, obj):
        return obj.investments.count()
    
    def get_total_invested(self, obj):
        from django.db.models import Sum
        total = obj.investments.aggregate(
            total=Sum('amount')
        )['total']
        return total or 0
    
    def get_last_activity(self, obj):
        activity = obj.rm_activities.order_by('-created_at').first()
        if activity:
            return activity.created_at
        return None


class TransferCustomerSerializer(serializers.Serializer):
    """Transfer customer to another RM"""
    customer_id = serializers.IntegerField()
    new_rm_id = serializers.IntegerField()
    transfer_reason = serializers.CharField(required=True)
    
    def validate_customer_id(self, value):
        try:
            customer = User.objects.get(id=value, role__slug='customer')
            return customer
        except User.DoesNotExist:
            raise serializers.ValidationError("Customer not found")
    
    def validate_new_rm_id(self, value):
        try:
            rm_profile = RMProfile.objects.get(id=value, is_active=True)
            return rm_profile
        except RMProfile.DoesNotExist:
            raise serializers.ValidationError("RM not found or inactive")
        
