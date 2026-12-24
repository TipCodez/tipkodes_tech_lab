from django.conf import settings
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.views import PasswordResetView
from django.core.cache import cache
from django.http import HttpResponseRedirect
from django.urls import reverse_lazy
from django.utils.crypto import salted_hmac


class AdminPasswordResetForm(PasswordResetForm):
    def get_users(self, email):
        return (user for user in super().get_users(email) if user.is_staff)

    def save(self, **kwargs):
        if settings.ADMIN_PASSWORD_RESET_DOMAIN:
            kwargs["domain_override"] = settings.ADMIN_PASSWORD_RESET_DOMAIN
            if not settings.DEBUG:
                kwargs["use_https"] = True
        super().save(**kwargs)


class AdminPasswordResetView(PasswordResetView):
    form_class = AdminPasswordResetForm
    template_name = "admin/password_reset_request.html"
    subject_template_name = "admin/password_reset_subject.txt"
    success_url = reverse_lazy("password_reset_done")

    def get_context_data(self, **kwargs):
        return super().get_context_data(reset_available=self.reset_available, **kwargs)

    @property
    def reset_available(self):
        return bool(
            settings.EMAIL_DELIVERY_CONFIGURED
            and settings.DEFAULT_FROM_EMAIL
            and (settings.ADMIN_PASSWORD_RESET_DOMAIN or settings.DEBUG)
        )

    def form_valid(self, form):
        if not self.reset_available:
            return self.render_to_response(self.get_context_data(form=form), status=503)

        address = form.cleaned_data["email"].casefold()
        key = salted_hmac("admin-password-reset", address).hexdigest()
        if not cache.add(f"admin-password-reset:{key}", True, timeout=120):
            return HttpResponseRedirect(self.get_success_url())
        return super().form_valid(form)
