from rest_framework.throttling import ScopedRateThrottle


class GenerateThrottleMixin:
    """Rate-limit only the AI generation actions of a viewset.

    Uses the "generate" rate from REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].
    """

    generate_actions: frozenset[str] = frozenset({"generate"})

    def get_throttles(self):
        if getattr(self, "action", None) in self.generate_actions:
            self.throttle_scope = "generate"
            return [ScopedRateThrottle()]
        return super().get_throttles()
