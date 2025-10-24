import json
from django.http import JsonResponse, HttpResponseBadRequest
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required

from .models import UserProfile, BankLink
from .services import supabase_client, scoring


@csrf_exempt
@require_http_methods(["POST"]) 
def analyze(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
    except Exception:
        return HttpResponseBadRequest('Invalid JSON')

    bank_name = data.get('bank_name')
    account_number = data.get('account_number')
    ifsc_code = data.get('ifsc_code')
    monthly_income = data.get('monthly_income')

    if not all([bank_name, account_number, ifsc_code, monthly_income]):
        return HttpResponseBadRequest('Missing required fields: bank_name, account_number, ifsc_code, monthly_income')

    url = supabase_client.fetch_csv_url(str(bank_name), str(account_number), str(ifsc_code))
    if not url:
        return JsonResponse({'error': 'CSV link not found for provided bank details'}, status=404)

    try:
        result = scoring.analyze_transactions(url, float(monthly_income))
        return JsonResponse(result)
    except Exception as e:
        return JsonResponse({'error': 'Failed to analyze transactions'}, status=500)


@require_http_methods(["GET"]) 
def analyze_latest(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Authentication required'}, status=401)
    profile = UserProfile.objects.filter(user=request.user).first()
    bank_id = request.GET.get('bank')
    q = BankLink.objects.filter(user=request.user)
    if bank_id:
        q = q.filter(id=bank_id)
    link = q.first()
    if not profile or not link:
        return JsonResponse({'error': 'Missing profile or bank link'}, status=400)
    try:
        fresh_url = supabase_client.fetch_csv_url(link.bank_name, link.account_number, link.ifsc_code)
        csv_url = fresh_url or link.csv_url
        if not csv_url:
            return JsonResponse({'error': 'CSV link not found for provided bank details'}, status=404)
        if fresh_url and fresh_url != link.csv_url:
            link.csv_url = fresh_url
            link.save(update_fields=['csv_url'])
        result = scoring.analyze_transactions(csv_url, float(profile.monthly_income))
        return JsonResponse(result)
    except Exception:
        return JsonResponse({'error': 'Failed to analyze transactions'}, status=500)
