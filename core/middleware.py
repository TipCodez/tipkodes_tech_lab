import logging

from django.db import DatabaseError

from .models import PageView


logger = logging.getLogger(__name__)


class PageViewMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if self.should_track(request, response):
            try:
                PageView.objects.create(
                    path=request.path[:260],
                    page_title=getattr(response, "reason_phrase", "")[:220],
                )
            except DatabaseError:
                logger.exception("Unable to record page view for %s", request.path)
        return response

    def should_track(self, request, response):
        if request.method != "GET" or response.status_code != 200 or not response.get("Content-Type", "").startswith("text/html"):
            return False
        ignored_prefixes = ("/admin/", "/static/", "/media/", "/favicon.ico")
        return not request.path.startswith(ignored_prefixes)
