from .models import BlogPost, Certificate, ExternalProfile, Profile, Project, Resume


def site_profile(request):
    profile = Profile.objects.order_by("-updated_at").first()
    projects = Project.objects.published()
    linked_profiles = {"github": "", "youtube": ""}
    linked_profiles.update(
        ExternalProfile.objects.filter(is_active=True).order_by("pk").values_list("platform", "profile_url")
    )
    return {
        "portfolio_social_profiles": linked_profiles,
        "site_profile": profile,
        "site_resume": Resume.objects.order_by("-updated_at").first(),
        "portfolio_has_projects": projects.exists(),
        "portfolio_has_blogs": BlogPost.objects.published().exists(),
        "portfolio_has_certificates": Certificate.objects.filter(is_public=True).exists(),
    }
