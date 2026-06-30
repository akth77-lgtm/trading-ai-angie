from fastapi import APIRouter, HTTPException
from .rest_client import IBKRRestClient
@router.get("/ibkr/market-price/{symbol}")
def ibkr_market_price(symbol: str):
    try:
        return client.get_market_price(symbol)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

router = APIRouter()
client = IBKRRestClient()

@router.get("/ibkr/auth-status")
def ibkr_auth_status():
    try:
        return client.auth_status()
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

@router.get("/ibkr/account-info")
def ibkr_account_info():
    try:
        return client.get_account_info()
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
