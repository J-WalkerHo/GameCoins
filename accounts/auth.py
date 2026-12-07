import jwt
from datetime import datetime, timedelta, timezone
from django.conf import settings
from ninja.security import HttpBearer
from ninja.errors import HttpError
from accounts.models import Client

def create_client_token(clinet_id: int) -> str:
    """
    為指定的 Client 產生 JWT Token
    """
    payload = {
        "client_id": clinet_id,
        "role": "client",
        "exp": datetime.now(tz=timezone.utc) + timedelta(days=7),  # Token 過期時間為 7 天
        "iat": datetime.now(tz=timezone.utc),  # Token 發行時間
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")
    return token

class ClientJWTAuth(HttpBearer):
    def authenticate(self, request, token: str):
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            if payload.get("role") != "client":
                raise HttpError(401, "無效的會員憑證類型")
            
            client = Client.objects.get(id=payload["client_id"])
            if client.is_active is False:
                raise HttpError(403, "此會員帳號已被停用")

            return client

        except jwt.ExpiredSignatureError:
            raise HttpError(401, "會員憑證已過期，請重新登入")

        except jwt.InvalidTokenError:
            raise HttpError(401, "無效的會員憑證")

client_auth = ClientJWTAuth()
