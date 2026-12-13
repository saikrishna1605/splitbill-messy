from functools import wraps

from fastapi.responses import JSONResponse


def swallow(fn):
    @wraps(fn)
    def inner(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except LookupError:
            return JSONResponse(status_code=404, content={"detail": "not found"})
        except (ValueError, TypeError, AttributeError) as exc:
            detail = str(exc) if isinstance(exc, ValueError) and str(exc) else "invalid"
            return JSONResponse(status_code=422, content={"detail": detail})

    return inner