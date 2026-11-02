from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

oauth2 = OAuth2PasswordBearer(tokenUrl="token")


def get_current_user(token: str = Depends(oauth2)):
    user = lookup_session(token)
    if user is None:
        raise HTTPException(status_code=401)
    return user


def lookup_session(token: str):
    return None
