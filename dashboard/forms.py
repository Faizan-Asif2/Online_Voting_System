from django import forms
from django.utils import timezone

from core.models import ElectionConfig


class ElectionScheduleForm(forms.Form):
    start_time = forms.DateTimeField(
        input_formats=['%Y-%m-%dT%H:%M'],
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        label='Voting starts',
    )
    end_time = forms.DateTimeField(
        input_formats=['%Y-%m-%dT%H:%M'],
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        label='Voting ends',
    )
    is_active = forms.BooleanField(required=False, label='Voting schedule active')
    reason = forms.CharField(
        min_length=5,
        strip=True,
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text='Required. Enter at least 5 characters.',
    )

    def __init__(self, *args, config=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.config = config
        if config and not self.is_bound:
            self.initial.update({
                'start_time': timezone.localtime(config.start_time).strftime('%Y-%m-%dT%H:%M'),
                'end_time': timezone.localtime(config.end_time).strftime('%Y-%m-%dT%H:%M'),
                'is_active': config.is_active,
            })

    def clean_reason(self):
        reason = self.cleaned_data['reason'].strip()
        if len(reason) < 5:
            raise forms.ValidationError('Reason must contain at least 5 characters.')
        return reason

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        if start_time and end_time and end_time <= start_time:
            self.add_error('end_time', 'End time must be strictly after start time.')
        return cleaned_data
