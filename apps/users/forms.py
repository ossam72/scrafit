from django import forms
from django.contrib.auth.forms import AuthenticationForm
from .models import User


class LoginForm(AuthenticationForm):
    username = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class':       'auth-input',
            'placeholder': 'vous@exemple.com',
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class':       'auth-input',
            'placeholder': '••••••••',
        })
    )


class RegisterForm(forms.ModelForm):
    password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'auth-input', 'placeholder': '••••••••'})
    )
    password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'auth-input', 'placeholder': '••••••••'})
    )
    phone        = forms.CharField(required=False, max_length=20)
    city         = forms.CharField(required=False, max_length=100)
    account_type = forms.ChoiceField(choices=[
        ('buyer',    'Acheteur'),
        ('seller',   'Vendeur'),
        ('provider', 'Prestataire'),
    ], required=False)

    class Meta:
        model  = User
        fields = ['first_name', 'last_name', 'email']

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get('password1')
        p2 = cleaned.get('password2')
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError('Les mots de passe ne correspondent pas.')
        return cleaned

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('Un compte existe déjà avec cet email.')
        return email