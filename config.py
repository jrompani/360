import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/conversational_360")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
SMALL_N_THRESHOLD = 3
TOKEN_EXPIRY_DAYS = 7
RAW_RESPONSE_RETENTION_MONTHS = 12
