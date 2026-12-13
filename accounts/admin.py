from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import EmailOTP, Voter


@admin.register(Voter)
class VoterAdmin(UserAdmin):
    model = Voter
    list_display = (
        'cnic',
        'full_name',
        'email',
        'mna_constituency',
        'mpa_constituency',
        'has_voted_mna',
        'has_voted_mpa',
        'must_change_password',
        'is_staff',
    )
    list_filter = (
        'is_staff',
        'is_active',
        'has_voted_mna',
        'has_voted_mpa',
        'mna_constituency',
        'mpa_constituency',
    )
    search_fields = ('cnic', 'full_name', 'email')
    ordering = ('cnic',)

    fieldsets = (
        ('Identity', {'fields': ('cnic', 'email', 'full_name', 'password')}),
        ('Constituencies', {'fields': ('mna_constituency', 'mpa_constituency')}),
        (
            'Voting Status',
            {'fields': ('has_voted_mna', 'has_voted_mpa', 'voted_at', 'must_change_password')},
        ),
        (
            'Permissions',
            {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')},
        ),
        ('Important Dates', {'fields': ('last_login', 'date_joined')}),
    )

    add_fieldsets = (
        (
            None,
            {
                'classes': ('wide',),
                'fields': (
                    'cnic',
                    'email',
                    'full_name',
                    'mna_constituency',
                    'mpa_constituency',
                    'password1',
                    'password2',
                    'is_staff',
                    'must_change_password',
                ),
            },
        ),
    )


@admin.register(EmailOTP)
class EmailOTPAdmin(admin.ModelAdmin):
    list_display = ('voter', 'created_at', 'expires_at', 'attempts', 'is_used')
    list_filter = ('is_used',)
    search_fields = ('voter__cnic', 'voter__email')
    readonly_fields = ('voter', 'code_hash', 'created_at', 'expires_at', 'attempts', 'is_used')
