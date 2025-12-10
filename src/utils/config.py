import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    APP_KEY = os.getenv('APP_KEY')
    SECRET_KEY = os.getenv('SECRET_KEY')
    GRANT_TYPE = os.getenv('GRANT_TYPE', 'client_credentials')
    API_BASE_URL = os.getenv('API_BASE_URL', 'https://api.kiwoom.com')
    USER_AGENT = 'Mozilla/5.0'

    @classmethod
    def validate(cls):
        if not cls.APP_KEY or not cls.SECRET_KEY:
            raise ValueError("APP_KEY and SECRET_KEY must be set in .env file")
