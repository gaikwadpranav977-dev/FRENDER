from django import forms


class ResendVerificationForm(forms.Form):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'placeholder': 'Enter your registered email',
            'autocomplete': 'email'
        })
    )
