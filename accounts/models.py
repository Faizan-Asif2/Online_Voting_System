from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from core.models import Constituency, SeatType

cnic_validator = RegexValidator(
    regex=r'^\d{5}-\d{7}-\d{1}$',
    message='CNIC must be in the format XXXXX-XXXXXXX-X.',
)


class VoterManager(BaseUserManager):
    def create_user(self, cnic, email, full_name, password=None, **extra_fields):
        if not cnic:
            raise ValueError('CNIC is required.')
        if not email:
            raise ValueError('Email is required.')
        email = self.normalize_email(email)
        user = self.model(cnic=cnic.strip(), email=email, full_name=full_name, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, cnic, email, full_name, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('must_change_password', False)
        return self.create_user(cnic, email, full_name, password, **extra_fields)


class Voter(AbstractBaseUser, PermissionsMixin):
    cnic = models.CharField(max_length=15, unique=True, validators=[cnic_validator])
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=120)

    mna_constituency = models.ForeignKey(
        Constituency,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mna_voters',
        limit_choices_to={'seat_type': SeatType.MNA},
    )
    mpa_constituency = models.ForeignKey(
        Constituency,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mpa_voters',
        limit_choices_to={'seat_type': SeatType.MPA},
    )

    has_voted_mna = models.BooleanField(default=False)
    has_voted_mpa = models.BooleanField(default=False)
    voted_at = models.DateTimeField(null=True, blank=True)
    must_change_password = models.BooleanField(default=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = VoterManager()

    USERNAME_FIELD = 'cnic'
    REQUIRED_FIELDS = ['email', 'full_name']

    def clean(self):
        super().clean()
        if self.mna_constituency and self.mna_constituency.seat_type != SeatType.MNA:
            raise ValidationError({'mna_constituency': 'Selected constituency must be an MNA seat.'})
        if self.mpa_constituency and self.mpa_constituency.seat_type != SeatType.MPA:
            raise ValidationError({'mpa_constituency': 'Selected constituency must be an MPA seat.'})

    @property
    def has_voted(self):
        return self.has_voted_mna and self.has_voted_mpa

    def __str__(self):
        return f'{self.full_name} ({self.cnic})'


class EmailOTP(models.Model):
    voter = models.ForeignKey(Voter, on_delete=models.CASCADE, related_name='otps')
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)

    def is_expired(self):
        return timezone.now() > self.expires_at

    def __str__(self):
        return f'OTP for {self.voter.cnic} (used={self.is_used})'