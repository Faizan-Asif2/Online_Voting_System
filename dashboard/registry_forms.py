import secrets
import string

from django import forms

from accounts.models import Voter
from core.models import Candidate, Constituency, Party, SeatType


class ConstituencyForm(forms.ModelForm):
    class Meta:
        model = Constituency
        fields = ('code', 'name', 'city', 'seat_type')


class PartyForm(forms.ModelForm):
    class Meta:
        model = Party
        fields = ('name', 'abbreviation', 'symbol_image')


class CandidateForm(forms.ModelForm):
    class Meta:
        model = Candidate
        fields = ('full_name', 'party', 'constituency', 'photo')


class VoterForm(forms.ModelForm):
    initial_password = forms.CharField(
        required=False,
        strip=False,
        widget=forms.PasswordInput,
        help_text='Leave blank to generate a temporary password shown once after creation.',
    )

    class Meta:
        model = Voter
        fields = ('cnic', 'email', 'full_name', 'mna_constituency', 'mpa_constituency', 'is_active')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['mna_constituency'].queryset = Constituency.objects.filter(seat_type=SeatType.MNA)
        self.fields['mpa_constituency'].queryset = Constituency.objects.filter(seat_type=SeatType.MPA)
        if self.instance.pk:
            self.fields.pop('initial_password')

    def clean(self):
        cleaned = super().clean()
        mna = cleaned.get('mna_constituency')
        mpa = cleaned.get('mpa_constituency')
        if mna and mna.seat_type != SeatType.MNA:
            self.add_error('mna_constituency', 'Select a National Assembly constituency.')
        if mpa and mpa.seat_type != SeatType.MPA:
            self.add_error('mpa_constituency', 'Select a Provincial Assembly constituency.')
        return cleaned

    @staticmethod
    def make_temporary_password():
        alphabet = string.ascii_letters + string.digits + '!@#$%'
        return ''.join(secrets.choice(alphabet) for _ in range(16))
