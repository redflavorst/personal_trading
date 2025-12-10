import requests
import json
from datetime import datetime, timedelta
from src.utils.config import Config

class KiwoomAuth:
    _token = None
    _expires_at = None

    @classmethod
    def get_token(cls):
        if cls._token and cls._expires_at and datetime.now() < cls._expires_at:
            return cls._token

        url = f"{Config.API_BASE_URL}/oauth2/token"
        headers = {
            'Content-Type': 'application/json;charset=UTF-8'
        }
        data = {
            'grant_type': Config.GRANT_TYPE,
            'appkey': Config.APP_KEY,
            'secretkey': Config.SECRET_KEY
        }

        try:
            response = requests.post(url, headers=headers, json=data)
            response.raise_for_status()
            result = response.json()
            
            if result.get('return_code') != 0 and result.get('return_code') != '0':
                error_msg = result.get('return_msg', 'Unknown Error')
                print(f"Error getting token: {error_msg}")
                raise Exception(f"Token issuance failed: {error_msg}")

            cls._token = result.get('token')
            if not cls._token:
                 raise Exception("Token not found in response")

            expires_in_str = result.get('expires_in') # Check if API returns seconds or date
            # Based on previous code/doc, it might return expires_dt. Let's check the doc or assume standard.
            # The doc says 'expires_dt': 'YYYYMMDDHHMMSS'
            expires_dt_str = result.get('expires_dt')
            
            if expires_dt_str:
                cls._expires_at = datetime.strptime(expires_dt_str, '%Y%m%d%H%M%S')
            else:
                # Fallback if format changes, set to 1 hour for safety
                cls._expires_at = datetime.now() + timedelta(hours=6)

            return cls._token
        except Exception as e:
            print(f"Error getting token: {e}")
            raise

    @classmethod
    def get_headers(cls):
        token = cls.get_token()
        return {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json;charset=UTF-8'
        }
