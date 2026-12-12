from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone


def validate_image_size(image):
    max_mb = 2
    if image.size > max_mb * 1024 * 1024:
        raise ValidationError(f'Image file size must be under {max_mb} MB.')


IMAGE_VALIDATORS = [
    FileExtensionValidator(allowed_extensions=['png', 'jpg', 'jpeg', 'webp']),
    validate_image_size,
]


class SeatType(models.TextChoices):
    MNA = 'MNA', 'National Assembly (MNA)'
    MPA = 'MPA', 'Provincial Assembly (MPA)'


class Constituency(models.Model):
    code = models.CharField(max_length=20, unique=True)  # e.g., NA-114, PP-140
    name = models.CharField(max_length=120)
    city = models.CharField(max_length=80)
    seat_type = models.CharField(max_length=3, choices=SeatType.choices)

    class Meta:
        verbose_name_plural = 'Constituencies'
        ordering = ['seat_type', 'code']

    def __str__(self):
        return f'{self.code} - {self.name} ({self.seat_type})'


class Party(models.Model):
    name = models.CharField(max_length=120, unique=True)
    abbreviation = models.CharField(max_length=15, unique=True)
    symbol_image = models.ImageField(
        upload_to='party_symbols/',
        validators=IMAGE_VALIDATORS,
        blank=True,
        null=True,
    )

    class Meta:
        verbose_name_plural = 'Parties'
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.abbreviation})'


class Candidate(models.Model):
    full_name = models.CharField(max_length=120)
    party = models.ForeignKey(
        Party,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='candidates',
    )  # null = Independent candidate
    constituency = models.ForeignKey(
        Constituency,
        on_delete=models.CASCADE,
        related_name='candidates',
    )
    photo = models.ImageField(
        upload_to='candidate_photos/',
        validators=IMAGE_VALIDATORS,
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ['constituency', 'full_name']

    @property
    def seat_type(self):
        return self.constituency.seat_type

    @property
    def party_label(self):
        return self.party.abbreviation if self.party else 'Independent'

    def __str__(self):
        return f'{self.full_name} ({self.party_label}) - {self.constituency.code}'


class ElectionConfig(models.Model):
    title = models.CharField(max_length=150, default='General Elections 2026')
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Election Configuration'
        verbose_name_plural = 'Election Configuration'

    def clean(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError('End time must be strictly after start time.')

    def save(self, *args, **kwargs):
        self.pk = 1  # Singleton enforcement
        self.full_clean()
        super().save(*args, **kwargs)

    @classmethod
    def get_current(cls):
        return cls.objects.filter(pk=1).first()

    def is_before_start(self):
        return timezone.now() < self.start_time

    def is_voting_open(self):
        now = timezone.now()
        return self.is_active and (self.start_time <= now <= self.end_time)

    def is_after_end(self):
        return timezone.now() > self.end_time

    def __str__(self):
        return self.title