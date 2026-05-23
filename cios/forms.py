from django import forms
from django.utils import timezone
from .models import CIO, Event

class CIOForm(forms.ModelForm):
    class Meta:
        model = CIO
        fields = [
            'name', 'category', 'background', 'description', 'email', 'website', 'founded',
            'time_commitment', 'dues', 'application_process', 'meeting_time', 'meeting_location',
        ]


# Shared form for adding and editing CIO event posts.
class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ['title', 'event_date', 'event_time', 'location', 'description']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'Event title'}),
            'event_date': forms.DateInput(attrs={'type': 'date'}),
            'event_time': forms.TimeInput(attrs={'type': 'time'}),
            'location': forms.TextInput(attrs={'placeholder': 'Location (optional)'}),
            'description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Details (optional)'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        event_date = cleaned_data.get('event_date')
        event_time = cleaned_data.get('event_time')

        if not event_date:
            return cleaned_data

        now_local = timezone.localtime()
        today = now_local.date()

        if event_date < today:
            self.add_error('event_date', 'Event date cannot be in the past.')
            return cleaned_data

        # For same-day events with a time, prevent times that already passed.
        if event_date == today and event_time and event_time <= now_local.time().replace(microsecond=0):
            self.add_error('event_time', 'Event time must be in the future.')

        return cleaned_data
