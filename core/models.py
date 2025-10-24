from django.conf import settings
from django.db import models
from django.contrib.auth.models import User


class UserProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    phone = models.CharField(max_length=20)
    monthly_income = models.DecimalField(max_digits=12, decimal_places=2)
    gig_platforms_count = models.PositiveIntegerField(default=0)
    family_members = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"Profile({self.user.username})"


class BankLink(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bank_links')
    bank_name = models.CharField(max_length=100)
    account_number = models.CharField(max_length=64)
    ifsc_code = models.CharField(max_length=20)
    csv_url = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = ("bank_name", "account_number", "ifsc_code", "user")

    def __str__(self):
        return f"{self.bank_name} - {self.account_number}"
