import requests
from typing import Optional

class IBKRRestClient:
    def __init__(self, base_url: str = "https://127.0.0.1:4001", verify_ssl: bool = False):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.verify = verify_ssl

    def auth_status(self) -> dict:
        url = f"{self.base_url}/v1/api/iserver/auth/status"
        resp = self.session.get(url)
        resp.raise_for_status()
        return resp.json()

    def get_account_info(self) -> dict:
        url = f"{self.base_url}/v1/api/portfolio/accounts"
        resp = self.session.get(url)
        resp.raise_for_status()
        return resp.json()

    def get_market_price(self, symbol: str) -> dict:
        # جلب سعر السوق الحالي لسهم معين من IBKR
        # يجب أن يكون لديك عقد (conid) للرمز المطلوب، هنا مثال مبسط
        # في التطبيق الواقعي يجب البحث عن conid أولاً ثم جلب السعر
        # هنا سنفترض أن المستخدم يرسل conid مباشرة أو يتم تعيينه مؤقتاً
        conid = symbol  # عدل هذا حسب منطقك الفعلي
        url = f"{self.base_url}/v1/api/iserver/marketdata/snapshot"
        params = {"conids": conid, "fields": "31"}  # 31=Last price
        resp = self.session.get(url, params=params)
        resp.raise_for_status()
        return resp.json()
