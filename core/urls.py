from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("projects/", views.projects, name="projects"),
    path("projects/<slug:slug>/", views.project_detail, name="project_detail"),
    path("projects/<slug:slug>/report/", views.project_report, name="project_report"),
    path("lab/", views.lab_topics, name="lab_topics"),
    path("findings/", views.legacy_lab_topic, {"topic": "findings"}, name="findings"),
    path("findings/<slug:slug>/", views.finding_detail, name="finding_detail"),
    path("python-career/", views.legacy_lab_topic, {"topic": "python"}, name="python_career"),
    path("cloud-computing/", views.legacy_lab_topic, {"topic": "cloud"}, name="cloud_computing"),
    path("blog/", views.blog, name="blog"),
    path("blog/<slug:slug>/", views.blog_detail, name="blog_detail"),
    path("gallery/", views.gallery, name="gallery"),
    path("videos/", views.videos, name="videos"),
    path("videos/<slug:slug>/", views.video_detail, name="video_detail"),
    path("certificates/", views.certificates, name="certificates"),
    path("skills/", views.skills, name="skills"),
    path("resume/", views.resume, name="resume"),
    path("testimonials/", views.testimonials, name="testimonials"),
    path("timeline/", views.timeline, name="timeline"),
    path("deployment/", views.deployment, name="deployment"),
    path("contact/", views.contact, name="contact"),
    path("newsletter/subscribe/", views.subscribe_newsletter, name="subscribe_newsletter"),
    path("react/", views.react_to_content, name="react_to_content"),
    path("search/", views.search_results, name="search_results"),
]
