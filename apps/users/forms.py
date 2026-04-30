from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User


class UserRegistrationForm(UserCreationForm):
    email      = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=100, required=True, label='Prénom')
    last_name  = forms.CharField(max_length=100, required=True, label='Nom')
    phone      = forms.CharField(max_length=20, required=False, label='Téléphone')
    role       = forms.ChoiceField(choices=[
        ('buyer', 'Acheteur'), ('seller', 'Vendeur'),
    ], label='Je suis')

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name',
                  'phone', 'role', 'password1', 'password2']


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'phone', 'city',
                  'address', 'avatar', 'language_pref',
                  'orange_money_number', 'moov_money_number', 'wave_number']
