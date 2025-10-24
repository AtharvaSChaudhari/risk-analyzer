from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from django.contrib.auth.models import User

from .forms import LoginForm


@require_http_methods(["GET", "POST"]) 
def login_view(request):
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']
            user_obj = User.objects.filter(email__iexact=email).first()
            if user_obj is not None:
                user = authenticate(request, username=user_obj.username, password=password)
                if user is not None:
                    login(request, user)
                    next_url = request.GET.get('next') or request.POST.get('next')
                    return redirect(next_url or 'dashboard')
            messages.error(request, 'Invalid email or password.')
    else:
        form = LoginForm()
    return render(request, 'registration/login.html', {'form': form, 'next': request.GET.get('next', '')})


def logout_view(request):
    try:
        logout(request)
        request.session.flush()
    except Exception:
        pass
    return redirect('login')
