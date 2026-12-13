from django.contrib import admin

from voting.models import Vote, VoteReceipt


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ('seat_type', 'constituency', 'cast_at')
    list_filter = ('seat_type', 'constituency')
    readonly_fields = ('candidate', 'constituency', 'seat_type', 'cast_at')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(VoteReceipt)
class VoteReceiptAdmin(admin.ModelAdmin):
    list_display = ('receipt_code', 'mna_constituency', 'mpa_constituency', 'issued_at')
    search_fields = ('receipt_code',)
    readonly_fields = ('receipt_code', 'mna_constituency', 'mpa_constituency', 'issued_at')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
