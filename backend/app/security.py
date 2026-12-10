from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError

# Bound memory consumption per hash; Argon2id, unique salt for every password.
hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, type=Type.ID)
DUMMY_HASH = hasher.hash('dummy-password-for-constant-work-login')

def hash_password(password):
    return hasher.hash(password)

def verify_password(password, hashed):
    try:
        return hasher.verify(hashed, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False

def create_token(user_id, settings):
    now = datetime.now(timezone.utc)
    return jwt.encode({'sub': str(user_id), 'iat': now, 'exp': now + timedelta(minutes=settings.access_token_minutes),
                       'iss': 'cinematch', 'aud': 'cinematch-api'}, settings.jwt_secret.get_secret_value(), algorithm='HS256')

def decode_token(token, settings):
    return jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=['HS256'],
                      issuer='cinematch', audience='cinematch-api', options={'require': ['sub','iat','exp','iss','aud']})
