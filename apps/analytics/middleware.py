import redis
from django.conf import settings

_redis_client = None


def get_redis_client():
    global _redis_client
    if _redis_client is None:
        try:
            _redis_client = redis.from_url(settings.CELERY_BROKER_URL, socket_timeout=1)
        except Exception:
            _redis_client = False
    return _redis_client or None


SKIP_PREFIXES = ('/static/', '/media/', '/admin/jsi18n/', '/api/', '/favicon.ico')


class ActivityTrackingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            if request.method == 'GET' and response.status_code < 400 and not request.path.startswith(SKIP_PREFIXES):
                self._ping_active(request)
                if 'text/html' in response.get('Content-Type', ''):
                    self._log_page_view(request)
        except Exception:
            pass
        return response

    def _ping_active(self, request):
        client = get_redis_client()
        if not client:
            return
        key = f"active_user:{request.user.id if request.user.is_authenticated else 'anon'}:{request.session.session_key or request.META.get('REMOTE_ADDR', '')}"
        client.setex(key, 300, '1')

    def _log_page_view(self, request):
        from apps.analytics.models import ActivityEvent
        ActivityEvent.objects.create(
            user=request.user if request.user.is_authenticated else None,
            session_key=request.session.session_key or '',
            event_type=ActivityEvent.EventType.PAGE_VIEW,
            path=request.path[:500],
        )


def log_event(request, event_type, path='', metadata=None):
    from apps.analytics.models import ActivityEvent
    try:
        ActivityEvent.objects.create(
            user=request.user if request.user.is_authenticated else None,
            session_key=request.session.session_key or '',
            event_type=event_type,
            path=path or request.path[:500],
            metadata=metadata or {},
        )
    except Exception:
        pass


def count_active_now():
    client = get_redis_client()
    if not client:
        return None
    try:
        return len(list(client.scan_iter('active_user:*', count=1000)))
    except Exception:
        return None