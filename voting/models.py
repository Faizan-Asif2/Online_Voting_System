from django.db import models
from core.models import Candidate, Constituency, SeatType


class Vote(models.Model):
    """Anonymous ballot record. Intentionally has NO link to Voter."""
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name='votes')
    constituency = models.ForeignKey(Constituency, on_delete=models.CASCADE, related_name='votes')
    seat_type = models.CharField(max_length=3, choices=SeatType.choices)
    cast_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.seat_type} vote in {self.constituency.code}'


class VoteReceipt(models.Model):
    """Confirms a dual ballot was counted without exposing voter identity or choices."""
    receipt_code = models.CharField(max_length=32, unique=True)
    mna_constituency = models.ForeignKey(
        Constituency, on_delete=models.CASCADE, related_name='mna_receipts'
    )
    mpa_constituency = models.ForeignKey(
        Constituency, on_delete=models.CASCADE, related_name='mpa_receipts'
    )
    issued_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.receipt_code