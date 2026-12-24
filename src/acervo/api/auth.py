"""Sessions.

Nothing depends on the old token format — the web client stores an opaque string, the macOS host puts
it in `UserDefaults` untouched, and nothing anywhere decodes it — so the replacement is chosen on
merit rather than compatibility.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import jwt
from fastapi import Request

from acervo import trace
from acervo.errors import ApiError
from acervo.repository import accounts
from acervo.settings import Settings
from acervo.tokens import (
    ALGORITHM,
    RENDER_LIFETIME,
    TAKE_AUDIENCE,
    WRITE_AUDIENCE,
    mint_render,
    resolve_secret,
    signing_key,
)

# Re-exported so the many callers of `auth.mint` and `auth.TAKE_AUDIENCE` keep reading naturally.
# The signing itself lives in `acervo.tokens`, a leaf both this and `services/loops.py` can reach —
# `work/` may not import `api/`, and a render mints its own token.
__all__ = [
    "ALGORITHM", "RENDER_LIFETIME", "TAKE_AUDIENCE", "UNAUTHENTICATED", "WRITE_AUDIENCE",
    "account_for", "bearer_token", "mint", "mint_render", "owner", "owner_id",
    "resolve_secret", "take_caller", "write_caller",
]

UNAUTHENTICATED = ApiError(401, "unauthenticated", "Sign in to continue.")


def _unauthenticated(reason: str) -> ApiError:
    """The same 401 and the same sentence whatever went wrong, because a caller without a valid
    token is told nothing about why. The reason goes to the activity log instead: an expired
    session, a changed password and a deleted account are otherwise one message with three causes."""
    return ApiError(UNAUTHENTICATED.status, UNAUTHENTICATED.code, UNAUTHENTICATED.message,
                    noted={"reason": reason})


def mint(secret: str, user: Mapping[str, Any]) -> str:
    from acervo.tokens import mint_session

    return mint_session(secret, user)


def bearer_token(request: Request) -> str:
    """The token from either header shape.

    Existing callers are split between `Bearer <token>` and a bare token, and `HTTPBearer` answers a
    bare one with a 403 that no client handles.
    """
    header = request.headers.get("authorization", "").strip()
    if not header:
        return ""
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return header


def account_for(secret: str, token: str, audience: str | None = None) -> Mapping[str, Any]:
    """The account a token names, or 401.

    `audience` is what a render-scoped token is *allowed* to be: pass it on the one route that
    accepts one, and leave it off everywhere else. A token carrying an audience is refused wherever
    it is not named, which is what keeps a render token from becoming a session.
    """
    return _verified(secret, token, audience)[0]


def _verified(secret: str, token: str, audience: str | None) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
    """The account a token names and the claims it carries, both only once its signature holds."""
    if not token:
        raise _unauthenticated("missing")
    try:
        # The signing key depends on the account, so the subject has to be read before the signature
        # can be checked. Nothing is trusted from this first pass but the id it points at.
        claimed = jwt.decode(token, options={"verify_signature": False})
        user = accounts.by_id(str(claimed.get("sub") or ""))
        if user is None:
            raise _unauthenticated("no_account")
        carried = claimed.get("aud")
        # One audience or several — a render's token names both routes it calls home to — and the
        # route asking must be among them.
        named = carried if isinstance(carried, list) else [carried]
        if carried is not None and audience not in named:
            raise _unauthenticated("wrong_audience")
        jwt.decode(
            token, signing_key(secret, user["token_key"]), algorithms=[ALGORITHM],
            audience=audience, options={"verify_aud": carried is not None},
        )
    except ApiError:
        raise
    except jwt.ExpiredSignatureError:
        raise _unauthenticated("expired") from None
    except jwt.InvalidSignatureError:
        # The account's key or the server's secret is no longer the one that signed this: a changed
        # password, or a secret that was rotated or lost.
        raise _unauthenticated("bad_signature") from None
    except jwt.PyJWTError:
        raise _unauthenticated("malformed") from None
    # A render's token says which piece of work it was minted for. Only now, with the signature
    # checked, is that taken up — so the takes a render asks for are filed under the job that asked.
    trace.adopt(claimed.get("rid"))
    return user, claimed


def owner(request: Request) -> Mapping[str, Any]:
    """FastAPI dependency: the signed-in account, or 401."""
    return account_for(request.app.state.jwt_secret, bearer_token(request))


def take_caller(request: Request) -> tuple[Mapping[str, Any], str | None]:
    """The account behind a take request, and the loop its render token was minted for.

    An ordinary session, or a render-scoped token. The loop is what lets a line be read in the variety
    of its vocabulary (`services/pronunciations.take`); a session names none.

    Both, deliberately. The owner's own session is strictly more privileged than a render token, so
    refusing it would buy nothing and would mean the route could not be exercised without minting a
    token by hand. What the audience buys is the other direction: a render token is *only* this.
    """
    return _render_caller(request, TAKE_AUDIENCE)


def write_caller(request: Request) -> tuple[Mapping[str, Any], str | None]:
    """The account behind a writer request, and the loop its render token was minted for.

    A session or a render-scoped token, as `take_caller`. The loop is what lets the writer be told
    who it writes for (`services/loops.write`); a session names none, and is answered without.
    """
    return _render_caller(request, WRITE_AUDIENCE)


def _render_caller(request: Request, audience: str) -> tuple[Mapping[str, Any], str | None]:
    user, claims = _verified(request.app.state.jwt_secret, bearer_token(request), audience)
    render = claims.get("render")
    return user, (str(render) if render else None)


def owner_id(request: Request) -> str:
    return owner(request)["id"]
