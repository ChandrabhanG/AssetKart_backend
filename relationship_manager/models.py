# rm/models.py
from django.db import models
from django.core.exceptions import ValidationError
from accounts.models import User, TimestampedModel, SoftDeleteModel


class RMProfile(TimestampedModel):
    """
    Extended profile for Relationship Managers
    Stores RM-specific data like employee ID, department, etc.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='rm_profile',
        limit_choices_to={'role__slug': 'relationship_manager'}
    )
    
    # Employee details
    employee_id = models.CharField(
        max_length=20,
        unique=True,
        help_text="Unique employee ID"
    )
    department = models.CharField(
        max_length=100,
        default='Sales',
        choices=[
            ('sales', 'Sales'),
            ('customer_success', 'Customer Success'),
            ('support', 'Support'),
        ]
    )
    
    # Contact info
    office_phone = models.CharField(max_length=15, blank=True)
    office_email = models.EmailField(blank=True)
    
    # Work details
    joining_date = models.DateField()
    reporting_manager = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='team_members',
        limit_choices_to={'role__slug__in': ['relationship_manager', 'admin']}
    )
    
    # Targets & Performance
    monthly_target = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text="Monthly investment target"
    )
    
    # Status
    is_active = models.BooleanField(default=True)
    is_available = models.BooleanField(
        default=True,
        help_text="Available for new customer assignments"
    )
    
    # Specialization
    specialization = models.CharField(
        max_length=50,
        blank=True,
        choices=[
            ('residential', 'Residential Properties'),
            ('commercial', 'Commercial Properties'),
            ('premium', 'Premium Clients'),
            ('general', 'General'),
        ],
        default='general'
    )
    
    # Metadata
    notes = models.TextField(blank=True, help_text="Internal notes")
    
    class Meta:
        db_table = 'rm_profiles'
        verbose_name = 'RM Profile'
        verbose_name_plural = 'RM Profiles'
        indexes = [
            models.Index(fields=['employee_id']),
            models.Index(fields=['is_active', 'is_available']),
        ]
    
    def __str__(self):
        return f"{self.user.get_full_name()} - {self.employee_id}"
    
    def clean(self):
        """Validate RM role"""
        if self.user.role and self.user.role.slug != 'relationship_manager':
            raise ValidationError("User must have Relationship Manager role")
    
    @property
    def total_customers(self):
        """Get total assigned customers"""
        return self.customer_assignments.filter(is_active=True).count()
    
    @property
    def active_leads(self):
        """Get active leads count"""
        return self.leads.filter(
            status__in=['new', 'contacted', 'interested']
        ).count()


class CustomerRMAssignment(TimestampedModel, SoftDeleteModel):
    """
    Tracks which customers are assigned to which RM
    Allows customer transfer between RMs with history
    """
    customer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='rm_assignments',
        limit_choices_to={'role__slug': 'customer'}
    )
    rm = models.ForeignKey(
        'RMProfile',
        on_delete=models.CASCADE,
        related_name='customer_assignments'
    )
    
    # Assignment details
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rm_assignments_made',
        help_text="Admin/Manager who made the assignment"
    )
    assignment_date = models.DateTimeField(auto_now_add=True)
    
    # Assignment type
    assignment_type = models.CharField(
        max_length=20,
        choices=[
            ('auto', 'Auto-assigned'),
            ('manual', 'Manual Assignment'),
            ('transfer', 'Transferred'),
            ('referral', 'From Referral'),
        ],
        default='manual'
    )
    
    # Status
    is_active = models.BooleanField(
        default=True,
        help_text="Is this the current assignment?"
    )
    is_primary = models.BooleanField(
        default=True,
        help_text="Primary RM for this customer"
    )
    
    # Transfer details
    transferred_from = models.ForeignKey(
        'RMProfile',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transferred_customers'
    )
    transfer_reason = models.TextField(blank=True)
    
    # Notes
    notes = models.TextField(blank=True)
    
    class Meta:
        db_table = 'customer_rm_assignments'
        verbose_name = 'Customer-RM Assignment'
        verbose_name_plural = 'Customer-RM Assignments'
        indexes = [
            models.Index(fields=['customer', 'is_active']),
            models.Index(fields=['rm', 'is_active']),
            models.Index(fields=['assignment_date']),
        ]
        ordering = ['-assignment_date']
    
    def __str__(self):
        return f"{self.customer.username} → {self.rm.user.get_full_name()}"
    
    def clean(self):
        """Validation"""
        # Ensure customer has customer role
        if self.customer.role and self.customer.role.slug != 'customer':
            raise ValidationError("Can only assign users with customer role")
        
        # Only one active primary assignment per customer
        if self.is_active and self.is_primary:
            existing = CustomerRMAssignment.objects.filter(
                customer=self.customer,
                is_active=True,
                is_primary=True,
                is_deleted=False
            ).exclude(pk=self.pk)
            
            if existing.exists():
                raise ValidationError(
                    "Customer already has an active primary RM assignment"
                )


class RMActivity(TimestampedModel):
    """
    Track RM activities for performance monitoring and audit
    """
    rm = models.ForeignKey(
        'RMProfile',
        on_delete=models.CASCADE,
        related_name='activities'
    )
    customer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='rm_activities',
        limit_choices_to={'role__slug': 'customer'}
    )
    
    # Activity details
    activity_type = models.CharField(
        max_length=50,
        choices=[
            ('call', 'Phone Call'),
            ('email', 'Email'),
            ('meeting', 'Meeting'),
            ('site_visit', 'Site Visit'),
            ('kyc_verification', 'KYC Verification'),
            ('payment_followup', 'Payment Follow-up'),
            ('document_verification', 'Document Verification'),
            ('support', 'Support/Query Resolution'),
            ('onboarding', 'Customer Onboarding'),
            ('other', 'Other'),
        ]
    )
    
    title = models.CharField(max_length=255)
    description = models.TextField()
    
    # Outcome
    outcome = models.CharField(
        max_length=20,
        choices=[
            ('successful', 'Successful'),
            ('pending', 'Pending'),
            ('failed', 'Failed'),
            ('followup_required', 'Follow-up Required'),
        ],
        default='successful'
    )
    
    # Follow-up
    requires_followup = models.BooleanField(default=False)
    followup_date = models.DateTimeField(null=True, blank=True)
    followup_notes = models.TextField(blank=True)
    
    # Duration (in minutes)
    duration_minutes = models.IntegerField(
        null=True,
        blank=True,
        help_text="Activity duration in minutes"
    )
    
    # Related objects (optional)
    related_investment_id = models.IntegerField(null=True, blank=True)
    related_property_id = models.IntegerField(null=True, blank=True)
    
    # Attachments/Files
    attachment = models.FileField(
        upload_to='rm_activities/',
        null=True,
        blank=True
    )
    
    class Meta:
        db_table = 'rm_activities'
        verbose_name = 'RM Activity'
        verbose_name_plural = 'RM Activities'
        indexes = [
            models.Index(fields=['rm', 'created_at']),
            models.Index(fields=['customer', 'activity_type']),
            models.Index(fields=['followup_date']),
            models.Index(fields=['-created_at']),
        ]
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.rm.user.get_full_name()} - {self.activity_type} - {self.customer.username}"


class RMTarget(TimestampedModel):
    """
    Monthly/Quarterly targets for RMs
    """
    rm = models.ForeignKey(
        'RMProfile',
        on_delete=models.CASCADE,
        related_name='targets'
    )
    
    # Period
    month = models.IntegerField()  # 1-12
    year = models.IntegerField()
    quarter = models.IntegerField(
        null=True,
        blank=True,
        choices=[(1, 'Q1'), (2, 'Q2'), (3, 'Q3'), (4, 'Q4')]
    )
    
    # Targets
    investment_target = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        help_text="Target investment amount"
    )
    customer_target = models.IntegerField(
        default=0,
        help_text="Target new customers"
    )
    conversion_target = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        help_text="Target conversion rate %"
    )
    
    # Achievements
    achieved_investment = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0
    )
    achieved_customers = models.IntegerField(default=0)
    achieved_conversion = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0
    )
    
    # Status
    is_achieved = models.BooleanField(default=False)
    achievement_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0
    )
    
    # Incentive
    incentive_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Incentive earned"
    )
    
    # Set by
    set_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rm_targets_set'
    )
    
    class Meta:
        db_table = 'rm_targets'
        verbose_name = 'RM Target'
        verbose_name_plural = 'RM Targets'
        unique_together = ('rm', 'month', 'year')
        indexes = [
            models.Index(fields=['rm', 'year', 'month']),
            models.Index(fields=['is_achieved']),
        ]
        ordering = ['-year', '-month']
    
    def __str__(self):
        return f"{self.rm.user.get_full_name()} - {self.month}/{self.year}"
    
    def calculate_achievement(self):
        """Calculate achievement percentage"""
        if self.investment_target > 0:
            self.achievement_percentage = (
                self.achieved_investment / self.investment_target
            ) * 100
            self.is_achieved = self.achievement_percentage >= 100
        self.save()


class RMLead(TimestampedModel, SoftDeleteModel):
    """
    Leads assigned to RMs (separate from CP leads)
    """
    rm = models.ForeignKey(
        'RMProfile',
        on_delete=models.CASCADE,
        related_name='leads'
    )
    
    # Lead details
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=15, db_index=True)
    email = models.EmailField(blank=True)
    
    # Source
    source = models.CharField(
        max_length=50,
        choices=[
            ('website', 'Website'),
            ('direct', 'Direct Walk-in'),
            ('referral', 'Referral'),
            ('marketing', 'Marketing Campaign'),
            ('event', 'Event'),
            ('other', 'Other'),
        ]
    )
    
    # Status
    status = models.CharField(
        max_length=30,
        choices=[
            ('new', 'New'),
            ('contacted', 'Contacted'),
            ('interested', 'Interested'),
            ('not_interested', 'Not Interested'),
            ('site_visit_scheduled', 'Site Visit Scheduled'),
            ('site_visit_done', 'Site Visit Done'),
            ('negotiation', 'Negotiation'),
            ('converted', 'Converted to Customer'),
            ('lost', 'Lost'),
        ],
        default='new'
    )
    
    # Interest
    interested_property_id = models.IntegerField(null=True, blank=True)
    budget_min = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True
    )
    budget_max = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Conversion
    converted_customer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rm_leads_converted'
    )
    converted_at = models.DateTimeField(null=True, blank=True)
    
    # Follow-up
    last_contacted = models.DateTimeField(null=True, blank=True)
    next_followup = models.DateTimeField(null=True, blank=True)
    
    # Notes
    notes = models.TextField(blank=True)
    
    class Meta:
        db_table = 'rm_leads'
        verbose_name = 'RM Lead'
        verbose_name_plural = 'RM Leads'
        indexes = [
            models.Index(fields=['rm', 'status']),
            models.Index(fields=['phone']),
            models.Index(fields=['status', 'next_followup']),
            models.Index(fields=['-created_at']),
        ]
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} - {self.phone} ({self.status})"
    
    def convert_to_customer(self, user):
        """Convert lead to customer"""
        self.status = 'converted'
        self.converted_customer = user
        self.converted_at = timezone.now()
        self.save()
        
        # Create RM-Customer assignment
        CustomerRMAssignment.objects.create(
            customer=user,
            rm=self.rm,
            assignment_type='referral',
            notes=f"Converted from lead: {self.name}"
        )