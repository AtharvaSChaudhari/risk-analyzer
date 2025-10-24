from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .forms import RegisterForm, BankLinkForm
from .models import UserProfile, BankLink
from .services import supabase_client, scoring


@require_http_methods(["GET"]) 
def home(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return redirect('login')


@require_http_methods(["GET", "POST"]) 
def register(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            name = form.cleaned_data['name']
            email = form.cleaned_data['email']
            password = form.cleaned_data['password1']
            phone = form.cleaned_data['phone']
            monthly_income = form.cleaned_data['monthly_income']
            gig_platforms_count = form.cleaned_data['gig_platforms_count']
            family_members = form.cleaned_data['family_members']

            username = email
            user = User.objects.create_user(username=username, email=email, password=password, first_name=name)
            UserProfile.objects.create(
                user=user,
                phone=phone,
                monthly_income=monthly_income,
                gig_platforms_count=gig_platforms_count,
                family_members=family_members,
            )
            login(request, user)
            messages.success(request, 'Account created successfully. Please add your bank account.')
            return redirect('add_bank')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = RegisterForm()
    return render(request, 'register.html', {'form': form})


@login_required
@require_http_methods(["GET", "POST"]) 
def add_bank(request):
    if request.method == 'POST':
        form = BankLinkForm(request.POST)
        if form.is_valid():
            bank_name = form.cleaned_data['bank_name']
            account_number = form.cleaned_data['account_number']
            ifsc_code = form.cleaned_data['ifsc_code']

            url = supabase_client.fetch_csv_url(bank_name, account_number, ifsc_code)
            if not url:
                messages.error(request, 'Could not find CSV link in Supabase for the provided details.')
                return render(request, 'add_bank.html', {'form': form})

            BankLink.objects.update_or_create(
                user=request.user,
                bank_name=bank_name,
                account_number=account_number,
                ifsc_code=ifsc_code,
                defaults={'csv_url': url},
            )
            messages.success(request, 'Bank linked successfully.')
            return redirect('dashboard')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = BankLinkForm()
    return render(request, 'add_bank.html', {'form': form})


@login_required
def dashboard(request):
    profile = UserProfile.objects.filter(user=request.user).first()
    bank_links = list(BankLink.objects.filter(user=request.user))
    bank_id = request.GET.get('bank')
    selected_link = None
    if bank_id:
        selected_link = next((b for b in bank_links if str(b.id) == str(bank_id)), None)
    if not selected_link and bank_links:
        selected_link = bank_links[0]

    context = {
        'profile': profile,
        'has_bank': selected_link is not None,
        'bank_links': bank_links,
        'selected_bank': selected_link,
    }

    if selected_link and profile:
        try:
            csv_url = selected_link.csv_url
            if not csv_url:
                csv_url = supabase_client.fetch_csv_url(selected_link.bank_name, selected_link.account_number, selected_link.ifsc_code)
                if csv_url:
                    selected_link.csv_url = csv_url
                    selected_link.save(update_fields=['csv_url'])
            result = scoring.analyze_transactions(csv_url, float(profile.monthly_income)) if csv_url else None
            context.update({'result': result})
        except Exception:
            messages.error(request, 'Failed to analyze transactions. Please try again later.')

    return render(request, 'dashboard.html', context)
