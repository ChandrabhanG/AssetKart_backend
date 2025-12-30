# rm/admin.py
from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Count, Sum
from relationship_manager.models import (
    RMProfile,
    CustomerRMAssignment,
    RMActivity,
    RMTarget,
    RMLead
)


@admin.register(RMProfile)
class RMProfileAdmin(admin.ModelAdmin):
    list_display = [
        'employee_id', 'user_name', 'department', 'specialization',
        'total_customers_count', 'is_active', 'is_available',
        'joining_date'
    ]
    list_filter = [
        'department', 'specialization', 'is_active',
        'is_available', 'joining_date'
    ]
    search_fields = [
        'employee_id', 'user__username', 'user__email',
        'user__first_name', 'user__last_name'
    ]
    readonly_fields = ['created_at', 'updated_at', 'total_customers_display']
    
    fieldsets = (
        ('User Information', {
            'fields': ('user', 'employee_id')
        }),
        ('Work Details', {
            'fields': (
                'department', 'specialization', 'joining_date',
                'reporting_manager', 'monthly_target'
            )
        }),
        ('Contact Information', {
            'fields': ('office_phone', 'office_email')
        }),
        ('Status', {
            'fields': ('is_active', 'is_available')
        }),
        ('Statistics', {
            'fields': ('total_customers_display',),
            'classes': ('collapse',)
        }),
        ('Additional Info', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def user_name(self, obj):
        return obj.user.get_full_name() or obj.user.username
    user_name.short_description = 'Name'
    user_name.admin_order_field = 'user__first_name'
    
    def total_customers_count(self, obj):
        count = obj.customer_assignments.filter(is_active=True).count()
        if count > 0:
            return format_html(
                '<span style="color: green; font-weight: bold;">{}</span>',
                count
            )
        return count
    total_customers_count.short_description = 'Customers'
    
    def total_customers_display(self, obj):
        return obj.total_customers
    total_customers_display.short_description = 'Total Assigned Customers'
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related('user', 'reporting_manager')


@admin.register(CustomerRMAssignment)
class CustomerRMAssignmentAdmin(admin.ModelAdmin):
    list_display = [
        'customer_name', 'rm_name', 'assignment_type',
        'is_active', 'is_primary', 'assignment_date'
    ]
    list_filter = [
        'assignment_type', 'is_active', 'is_primary',
        'is_deleted', 'assignment_date'
    ]
    search_fields = [
        'customer__username', 'customer__email', 'customer__phone',
        'rm__user__first_name', 'rm__user__last_name',
        'rm__employee_id'
    ]
    readonly_fields = ['assignment_date', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Assignment Details', {
            'fields': (
                'customer', 'rm', 'assignment_type',
                'assigned_by', 'assignment_date'
            )
        }),
        ('Status', {
            'fields': ('is_active', 'is_primary')
        }),
        ('Transfer Information', {
            'fields': ('transferred_from', 'transfer_reason'),
            'classes': ('collapse',)
        }),
        ('Additional Info', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
        ('Soft Delete', {
            'fields': ('is_deleted', 'deleted_at', 'deleted_by'),
            'classes': ('collapse',)
        }),
    )
    
    def customer_name(self, obj):
        return obj.customer.get_full_name() or obj.customer.username
    customer_name.short_description = 'Customer'
    customer_name.admin_order_field = 'customer__first_name'
    
    def rm_name(self, obj):
        return obj.rm.user.get_full_name()
    rm_name.short_description = 'RM'
    rm_name.admin_order_field = 'rm__user__first_name'
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related(
            'customer', 'rm__user', 'assigned_by', 'transferred_from__user'
        )


@admin.register(RMActivity)
class RMActivityAdmin(admin.ModelAdmin):
    list_display = [
        'rm_name', 'customer_name', 'activity_type',
        'outcome', 'requires_followup', 'followup_date',
        'created_at'
    ]
    list_filter = [
        'activity_type', 'outcome', 'requires_followup',
        'created_at'
    ]
    search_fields = [
        'rm__user__first_name', 'rm__user__last_name',
        'customer__username', 'customer__email',
        'title', 'description'
    ]
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Activity Details', {
            'fields': (
                'rm', 'customer', 'activity_type',
                'title', 'description'
            )
        }),
        ('Outcome', {
            'fields': ('outcome', 'duration_minutes')
        }),
        ('Follow-up', {
            'fields': (
                'requires_followup', 'followup_date',
                'followup_notes'
            )
        }),
        ('Related Objects', {
            'fields': (
                'related_investment_id', 'related_property_id',
                'attachment'
            ),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def rm_name(self, obj):
        return obj.rm.user.get_full_name()
    rm_name.short_description = 'RM'
    rm_name.admin_order_field = 'rm__user__first_name'
    
    def customer_name(self, obj):
        return obj.customer.get_full_name() or obj.customer.username
    customer_name.short_description = 'Customer'
    customer_name.admin_order_field = 'customer__first_name'
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related('rm__user', 'customer')


@admin.register(RMTarget)
class RMTargetAdmin(admin.ModelAdmin):
    list_display = [
        'rm_name', 'period', 'investment_target',
        'achieved_investment', 'achievement_percentage_display',
        'is_achieved', 'incentive_amount'
    ]
    list_filter = ['year', 'month', 'quarter', 'is_achieved']
    search_fields = [
        'rm__user__first_name', 'rm__user__last_name',
        'rm__employee_id'
    ]
    readonly_fields = ['achievement_percentage', 'is_achieved', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Period', {
            'fields': ('rm', 'month', 'year', 'quarter', 'set_by')
        }),
        ('Targets', {
            'fields': (
                'investment_target', 'customer_target',
                'conversion_target'
            )
        }),
        ('Achievements', {
            'fields': (
                'achieved_investment', 'achieved_customers',
                'achieved_conversion', 'achievement_percentage',
                'is_achieved'
            )
        }),
        ('Incentive', {
            'fields': ('incentive_amount',)
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def rm_name(self, obj):
        return obj.rm.user.get_full_name()
    rm_name.short_description = 'RM'
    rm_name.admin_order_field = 'rm__user__first_name'
    
    def period(self, obj):
        return f"{obj.month}/{obj.year}"
    period.short_description = 'Period'
    period.admin_order_field = 'year'
    
    def achievement_percentage_display(self, obj):
        percentage = obj.achievement_percentage
        color = 'green' if percentage >= 100 else 'orange' if percentage >= 75 else 'red'
        return format_html(
            '<span style="color: {}; font-weight: bold;">{:.2f}%</span>',
            color, percentage
        )
    achievement_percentage_display.short_description = 'Achievement %'
    achievement_percentage_display.admin_order_field = 'achievement_percentage'
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related('rm__user', 'set_by')


@admin.register(RMLead)
class RMLeadAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'phone', 'rm_name', 'status',
        'source', 'last_contacted', 'next_followup',
        'created_at'
    ]
    list_filter = [
        'status', 'source', 'is_deleted',
        'last_contacted', 'next_followup'
    ]
    search_fields = [
        'name', 'phone', 'email',
        'rm__user__first_name', 'rm__user__last_name'
    ]
    readonly_fields = ['converted_at', 'created_at', 'updated_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Lead Information', {
            'fields': ('rm', 'name', 'phone', 'email', 'source')
        }),
        ('Status', {
            'fields': ('status', 'last_contacted', 'next_followup')
        }),
        ('Interest', {
            'fields': (
                'interested_property_id', 'budget_min', 'budget_max'
            )
        }),
        ('Conversion', {
            'fields': ('converted_customer', 'converted_at'),
            'classes': ('collapse',)
        }),
        ('Additional Info', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
        ('Soft Delete', {
            'fields': ('is_deleted', 'deleted_at', 'deleted_by'),
            'classes': ('collapse',)
        }),
    )
    
    def rm_name(self, obj):
        return obj.rm.user.get_full_name()
    rm_name.short_description = 'RM'
    rm_name.admin_order_field = 'rm__user__first_name'
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related('rm__user', 'converted_customer')


# Custom admin site configuration
admin.site.site_header = "AssetKart RM Administration"
admin.site.site_title = "RM Admin"
admin.site.index_title = "Relationship Manager Management"

