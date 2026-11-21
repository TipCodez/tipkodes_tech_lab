from .models import BlogPost, Certificate, Profile, Project, Resume


def site_profile(request):
    return {
        "site_profile": Profile.objects.order_by("-updated_at").first(),
        "site_resume": Resume.objects.order_by("-updated_at").first(),
        "portfolio_has_projects": Project.objects.published().exists(),
        "portfolio_has_blogs": BlogPost.objects.published().exists(),
        "portfolio_has_certificates": Certificate.objects.filter(is_public=True).exists(),
    }
