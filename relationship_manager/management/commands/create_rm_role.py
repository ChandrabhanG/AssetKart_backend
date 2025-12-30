# rm/management/commands/create_rm_role.py
from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import Role, Permission, RolePermission


class Command(BaseCommand):
    help = 'Create Relationship Manager role with permissions'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('\n' + '='*60))
        self.stdout.write(self.style.SUCCESS('Creating Relationship Manager Role & Permissions'))
        self.stdout.write(self.style.SUCCESS('='*60 + '\n'))
        
        with transaction.atomic():
            # ============================================
            # CREATE RM ROLE
            # ============================================
            rm_role, created = Role.objects.get_or_create(
                slug='relationship_manager',
                defaults={
                    'name': 'relationship_manager',
                    'display_name': 'Relationship Manager',
                    'description': 'Manages customer relationships, assists with investments, KYC, and support',
                    'level': 60,  # Between customer (0) and admin (100)
                    'is_system': True,
                    'is_active': True,
                    'color': '#10b981',  # Green color
                }
            )
            
            if created:
                self.stdout.write(self.style.SUCCESS('✅ RM role created'))
            else:
                self.stdout.write(self.style.WARNING('⚠️  RM role already exists'))
            
            # ============================================
            # DEFINE RM PERMISSIONS
            # ============================================
            rm_permissions = [
                # Customer Management
                {'module': 'customers', 'action': 'view', 'name': 'View customers', 'category': 'customer_management'},
                {'module': 'customers', 'action': 'update', 'name': 'Update customer details', 'category': 'customer_management'},
                {'module': 'customers', 'action': 'assign', 'name': 'Assign customers to self', 'category': 'customer_management'},
                
                # KYC Management
                {'module': 'kyc', 'action': 'view', 'name': 'View KYC documents', 'category': 'kyc_management'},
                {'module': 'kyc', 'action': 'update', 'name': 'Update KYC status', 'category': 'kyc_management'},
                {'module': 'kyc', 'action': 'verify', 'name': 'Verify KYC documents', 'category': 'kyc_management'},
                
                # Investment Management
                {'module': 'investments', 'action': 'view', 'name': 'View investments', 'category': 'investment_management'},
                {'module': 'investments', 'action': 'create', 'name': 'Create investments for customers', 'category': 'investment_management'},
                {'module': 'investments', 'action': 'update', 'name': 'Update investment details', 'category': 'investment_management'},
                
                # Property Management (Read-only)
                {'module': 'properties', 'action': 'view', 'name': 'View properties', 'category': 'property_management'},
                
                # Payment Management
                {'module': 'payments', 'action': 'view', 'name': 'View payments', 'category': 'payment_management'},
                {'module': 'payments', 'action': 'verify', 'name': 'Verify payments', 'category': 'payment_management'},
                
                # Support Tickets
                {'module': 'tickets', 'action': 'view', 'name': 'View support tickets', 'category': 'support'},
                {'module': 'tickets', 'action': 'create', 'name': 'Create support tickets', 'category': 'support'},
                {'module': 'tickets', 'action': 'update', 'name': 'Update ticket status', 'category': 'support'},
                {'module': 'tickets', 'action': 'reply', 'name': 'Reply to tickets', 'category': 'support'},
                
                # Reports (Limited)
                {'module': 'reports', 'action': 'view', 'name': 'View basic reports', 'category': 'reporting'},
                
                # Communication
                {'module': 'communication', 'action': 'send_email', 'name': 'Send emails to customers', 'category': 'communication'},
                {'module': 'communication', 'action': 'send_sms', 'name': 'Send SMS to customers', 'category': 'communication'},
                
                # RM Activities
                {'module': 'rm_activities', 'action': 'create', 'name': 'Create RM activities', 'category': 'rm_management'},
                {'module': 'rm_activities', 'action': 'view', 'name': 'View RM activities', 'category': 'rm_management'},
                {'module': 'rm_activities', 'action': 'update', 'name': 'Update RM activities', 'category': 'rm_management'},
                
                # RM Leads
                {'module': 'rm_leads', 'action': 'create', 'name': 'Create RM leads', 'category': 'rm_management'},
                {'module': 'rm_leads', 'action': 'view', 'name': 'View RM leads', 'category': 'rm_management'},
                {'module': 'rm_leads', 'action': 'update', 'name': 'Update RM leads', 'category': 'rm_management'},
            ]
            
            # ============================================
            # CREATE PERMISSIONS & ASSIGN TO RM
            # ============================================
            permissions_created = 0
            permissions_assigned = 0
            
            self.stdout.write('\n📝 Creating permissions...\n')
            
            for perm_data in rm_permissions:
                # Create permission if not exists
                permission, perm_created = Permission.objects.get_or_create(
                    code_name=f"{perm_data['module']}.{perm_data['action']}",
                    defaults={
                        'name': perm_data['name'],
                        'module': perm_data['module'],
                        'action': perm_data['action'],
                        'category': perm_data['category'],
                        'is_active': True,
                    }
                )
                
                if perm_created:
                    permissions_created += 1
                    self.stdout.write(
                        self.style.SUCCESS(f'  ✅ Created: {permission.code_name}')
                    )
                
                # Assign permission to RM role
                role_perm, assigned = RolePermission.objects.get_or_create(
                    role=rm_role,
                    permission=permission,
                )
                
                if assigned:
                    permissions_assigned += 1
            
            # ============================================
            # SUMMARY
            # ============================================
            self.stdout.write('\n' + '='*60)
            self.stdout.write(self.style.SUCCESS(f'✅ Created {permissions_created} new permissions'))
            self.stdout.write(self.style.SUCCESS(f'✅ Assigned {permissions_assigned} permissions to RM role'))
            
            # ============================================
            # ROLE HIERARCHY
            # ============================================
            self.stdout.write('\n📊 Current Role Hierarchy:\n')
            roles = Role.objects.filter(is_active=True).order_by('-level')
            for role in roles:
                color = self.style.SUCCESS if role.slug == 'relationship_manager' else self.style.WARNING
                self.stdout.write(
                    color(f'  {role.level:3d} - {role.display_name} ({role.slug})')
                )
            
            self.stdout.write('\n' + '='*60)
            self.stdout.write(self.style.SUCCESS('🎉 Relationship Manager role setup complete!'))
            self.stdout.write('='*60 + '\n')