from rest_framework.throttling import ScopedRateThrottle


class PeerScopedRateThrottle(ScopedRateThrottle):
    """
    Throttles authenticated peers by their database identity.
    Falls back to IP address for anonymous requests.
    """

    def get_cache_key(self, request, view):
        user = getattr(request, "user", None)

        if user is not None and user.is_authenticated:
            ident = f"peer-{user.pk}"
        else:
            ident = f"ip-{self.get_ident(request)}"

        return self.cache_format % {
            "scope": self.scope,
            "ident": ident,
        }
