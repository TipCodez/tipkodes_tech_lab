from urllib.parse import unquote, urlsplit

from django.core.exceptions import ImproperlyConfigured


def cloudinary_storage_options(env):
    url = env.get("CLOUDINARY_URL", "").strip()
    if url:
        try:
            parsed = urlsplit(url)
            credentials = (parsed.hostname, parsed.username, parsed.password)
        except ValueError:
            raise ImproperlyConfigured("Check the format of CLOUDINARY_URL.") from None
        if parsed.scheme != "cloudinary" or not all(credentials):
            raise ImproperlyConfigured("CLOUDINARY_URL must include the cloud name, API key, and API secret.")
        cloud_name, api_key, api_secret = (unquote(value) for value in credentials)
    else:
        cloud_name, api_key, api_secret = (
            env.get(f"CLOUDINARY_{key}", "").strip()
            for key in ("CLOUD_NAME", "API_KEY", "API_SECRET")
        )

    if not (cloud_name and api_key and api_secret):
        return {}

    return {"CLOUD_NAME": cloud_name, "API_KEY": api_key, "API_SECRET": api_secret, "SECURE": True}
