from django import forms
from django.core.validators import RegexValidator

from accounts.models import cnic_validator


class CNICLoginForm(forms.Form):
    cnic = forms.CharField(
        label='CNIC Number',
        max_length=15,
        validators=[cnic_validator],
        widget=forms.TextInput(
            attrs={
                'placeholder': 'XXXXX-XXXXXXX-X',
                'autocomplete': 'username',
                'inputmode': 'numeric',
                'class': 'form-control',
            }
        ),
    )
    password = forms.CharField(
        label='Password',
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                'placeholder': 'Enter your password',
                'autocomplete': 'current-password',
                'class': 'form-control',
            }
        ),
    )

    def clean_cnic(self):
        return self.cleaned_data['cnic'].strip()


class OTPVerificationForm(forms.Form):
    otp_code = forms.CharField(
        label='6-Digit Email OTP',
        max_length=6,
        min_length=6,
        validators=[
            RegexValidator(
                regex=r'^\d{6}$',
                message='Enter the exact 6-digit numeric OTP sent to your email.',
            )
        ],
        widget=forms.TextInput(
            attrs={
                'placeholder': '000000',
                'autocomplete': 'one-time-code',
                'inputmode': 'numeric',
                'maxlength': '6',
                'class': 'form-control otp-input',
            }
        ),
    )

    def clean_otp_code(self):
        return self.cleaned_data['otp_code'].strip()
