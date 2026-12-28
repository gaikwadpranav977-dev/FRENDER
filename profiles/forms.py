from django import forms
from .models import Profile


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = (
            'display_name',
            'bio',
            'profile_photo',
            'location',
            'website',
            'is_private',
        )
        widgets = {
            'display_name': forms.TextInput(attrs={
                'placeholder': 'Your display name'
            }),
            'bio': forms.Textarea(attrs={
                'placeholder': 'Tell the universe about yourself',
                'rows': 4,
                'maxlength': 300
            }),
            'location': forms.TextInput(attrs={
                'placeholder': 'Your city'
            }),
            'website': forms.URLInput(attrs={
                'placeholder': 'https://yourwebsite.com'
            }),
        }
