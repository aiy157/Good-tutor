"""Durable, create-only reservations for the public Vercel deployment."""
import asyncio
import hmac
from ipaddress import ip_address, ip_network
import os
import time

from fastapi import HTTPException, Request

from . import live

ORIGIN = "https://blankslate-filo.vercel.app"
NETWORK_LIMIT = 12
WINDOW = 600
DAILY_LIMIT = 100
DAY = 86400
# A warm instance can remember denials. Only Blob can grant a reservation.
_full_day: int | None = None


def configured() -> bool:
    return live.shared_preview_configured() and bool(
        os.getenv("BLOB_READ_WRITE_TOKEN") or
        (os.getenv("BLOB_STORE_ID") and os.getenv("VERCEL_OIDC_TOKEN"))
    )


def network_key(request: Request, window: int) -> str:
    # Vercel sets this header. No fallback to a client-controlled identifier.
    if (request.headers.get("origin") != ORIGIN
            or request.headers.get("content-type", "").partition(";")[0].lower().strip() != "application/json"):
        raise HTTPException(403, "Use the public lesson page.")
    try:
        address = ip_address(request.headers.get("x-vercel-forwarded-for", ""))
    except ValueError:
        raise HTTPException(503, "Cannot verify the request network.") from None
    if address.version == 6:
        address = address.ipv4_mapped or ip_network((address, 64), strict=False).network_address
    key = os.environ["BLANKSLATE_PREVIEW_SECRET"].encode()
    return hmac.digest(key, f"quota:{window}:{address}".encode(), "sha256").hex()[:32]


def limited(wait: int) -> HTTPException:
    return HTTPException(429, "Live demo limit reached.", headers={
        "Retry-After": str(wait), "Cache-Control": "no-store",
    })


async def available(store, prefix: str, limit: int) -> str | None:
    taken = {item.pathname async for item in store.query_blobs(prefix=prefix, page_size=limit)}
    return next((f"{prefix}{n:03}" for n in range(limit) if f"{prefix}{n:03}" not in taken), None)


async def claim(store, prefix: str, limit: int, wait: int, path: str) -> None:
    # Only a successful create permits spending. A stale listing can cause a
    # conflict, never an extra slot. Never overwrite, refund or delete a slot.
    for attempt in range(2):
        try:
            result = await store.put_blob(path, b"1", access="private",
                                          add_random_suffix=False, allow_overwrite=False)
        except store.BlobError as exc:
            if exc.status_code not in (400, 409, 412):
                raise
            if attempt:
                raise limited(5) from None
            replacement = await available(store, prefix, limit)
            if replacement is None:
                raise limited(wait) from None
            path = replacement
            continue
        if result.pathname != path:
            raise RuntimeError("Unexpected reservation path")
        return


async def reserve(request: Request) -> None:
    """One slot per paid HTTP action. A single action can use at most three calls."""
    global _full_day
    now = int(time.time())
    window, day = now // WINDOW, now // DAY
    key = network_key(request, window)
    if _full_day == day:
        raise limited(DAY - now % DAY)
    try:
        from vercel import blob

        async with asyncio.timeout(6):
            network_prefix = f"filo/v1/network/{window}/{key}/"
            day_prefix = f"filo/v1/day/{day}/"
            network_slot = await available(blob, network_prefix, NETWORK_LIMIT)
            if network_slot is None:
                raise limited(WINDOW - now % WINDOW)
            day_slot = await available(blob, day_prefix, DAILY_LIMIT)
            if day_slot is None:
                _full_day = day
                raise limited(DAY - now % DAY)
            await claim(blob, network_prefix, NETWORK_LIMIT, WINDOW - now % WINDOW, network_slot)
            await claim(blob, day_prefix, DAILY_LIMIT, DAY - now % DAY, day_slot)
    except HTTPException:
        raise
    except Exception:
        # Timeout or ambiguous result consumes the slot but never sends a prompt.
        raise HTTPException(503, "Live quota unavailable.") from None
