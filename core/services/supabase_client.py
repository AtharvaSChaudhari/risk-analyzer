from typing import Optional
from django.conf import settings
from supabase import create_client, Client


_supabase_client: Optional[Client] = None


def get_client() -> Client:
    global _supabase_client
    if _supabase_client is None:
        if not settings.SUPABASE_URL or not settings.SUPABASE_ANON_KEY:
            raise RuntimeError("Supabase credentials not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY in environment.")
        _supabase_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)
    return _supabase_client


def fetch_csv_url(bank_name: str, account_number: str, ifsc_code: str) -> Optional[str]:
    try:
        client = get_client()
        resp = (
            client.table('bank_accounts')
            .select('csv_data_links')
            .eq('bank_name', bank_name)
            .eq('account_number', account_number)
            .eq('ifsc_code', ifsc_code)
            .order('id', desc=True)
            .limit(1)
            .execute()
        )
        if resp.data:
            row = resp.data[0]
            link = row.get('csv_data_links')
            return link
        return None
    except Exception as e:
        # In production, log the exception
        return None
