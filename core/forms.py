from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError


class RegisterForm(forms.Form):
    name = forms.CharField(max_length=150)
    email = forms.EmailField()
    password1 = forms.CharField(widget=forms.PasswordInput)
    password2 = forms.CharField(widget=forms.PasswordInput)
    phone = forms.CharField(max_length=20)
    monthly_income = forms.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    gig_platforms_count = forms.IntegerField(min_value=0, initial=0)
    family_members = forms.IntegerField(min_value=1, initial=1)

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email=email).exists():
            raise ValidationError("Email already in use")
        return email

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get('password1')
        p2 = cleaned.get('password2')
        if p1 and p2 and p1 != p2:
            raise ValidationError("Passwords do not match")
        return cleaned


class BankLinkForm(forms.Form):
    bank_name = forms.CharField(max_length=100)
    account_number = forms.CharField(max_length=64)
    ifsc_code = forms.CharField(max_length=20)


class LoginForm(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)
