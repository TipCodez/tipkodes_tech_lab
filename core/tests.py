import re
from datetime import date
from io import BytesIO

from PIL import Image

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings

from config.media import cloudinary_storage_options
from django.urls import reverse

from .models import (
    BlogComment, BlogPost, Category, Certificate, CloudPost, CyberFinding, ExternalProfile,
    NewsletterSubscription, PageView, Profile, Project, ProjectImage, PythonPost, Reaction, Skill, TimelineEvent,
)


class CloudinaryConfigurationTests(SimpleTestCase):
    def test_full_url_takes_precedence_over_partial_settings(self):
        options = cloudinary_storage_options({
            "CLOUDINARY_URL": "cloudinary://example-key:example%21secret@portfolio-demo",
            "CLOUDINARY_CLOUD_NAME": "incomplete",
            "CLOUDINARY_API_KEY": "",
        })
        self.assertEqual(options, {
            "CLOUD_NAME": "portfolio-demo", "API_KEY": "example-key", "API_SECRET": "example!secret",
            "SECURE": True,
        })

    def test_separate_credentials_and_missing_configuration(self):
        self.assertEqual(cloudinary_storage_options({"CLOUDINARY_CLOUD_NAME": "incomplete"}), {})
        options = cloudinary_storage_options({
            "CLOUDINARY_CLOUD_NAME": " portfolio-demo ",
            "CLOUDINARY_API_KEY": "example-key",
            "CLOUDINARY_API_SECRET": "example-secret",
        })
        self.assertEqual(options["CLOUD_NAME"], "portfolio-demo")
        with self.assertRaises(ImproperlyConfigured):
            cloudinary_storage_options({"CLOUDINARY_URL": "https://example.org"})


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class ProjectUploadTests(TestCase):
    def test_admin_can_upload_cover_and_both_listings_render_it(self):
        admin = get_user_model().objects.create_superuser("upload-admin", "uploads@example.org", "Safe-test-password-517")
        self.client.force_login(admin)
        project = Project.objects.create(title="Project with cover", short_description="Example", is_public=True)
        image = BytesIO()
        Image.new("RGB", (24, 24), "#176059").save(image, "PNG")
        upload = SimpleUploadedFile("project-cover.png", image.getvalue(), content_type="image/png")
        self.assertRedirects(self.client.post(reverse("admin:core_project_change", args=[project.pk]), {
            "title": project.title,
            "short_description": project.short_description,
            "status": Project.Status.IN_PROGRESS,
            "is_public": "on",
            "main_image": upload,
            "images-TOTAL_FORMS": "0",
            "images-INITIAL_FORMS": "0",
            "_save": "Save",
        }), reverse("admin:core_project_changelist"))
        project.refresh_from_db()
        self.assertTrue(project.main_image.storage.exists(project.main_image.name))
        self.assertContains(self.client.get(reverse("home")), project.main_image.url)
        self.assertContains(self.client.get(reverse("projects")), project.main_image.url)


class RestoredFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.project = Project.objects.create(title="Public project", short_description="Project summary", is_public=True)
        cls.draft = Project.objects.create(title="Draft project", short_description="Private summary")
        cls.post = BlogPost.objects.create(title="Published article", full_content="Article", status=BlogPost.Status.PUBLISHED)
        cls.certificate = Certificate.objects.create(title="Credential", issuing_organization="University")
        Skill.objects.create(name="Python")
        TimelineEvent.objects.create(title="Research appointment", event_date=date(2025, 4, 9))

    def test_lab_menu_and_analytics(self):
        response = self.client.get(reverse("home"), HTTP_USER_AGENT="test agent", REMOTE_ADDR="192.0.2.2")
        for route in ("timeline", "skills", "certificates", "gallery", "videos", "lab_topics", "deployment"):
            self.assertContains(response, f'href="{reverse(route)}"')
        view = PageView.objects.get(path=reverse("home"))
        self.assertIsNone(view.ip_address)
        self.assertEqual(view.user_agent, "")
        self.client.get(self.draft.get_absolute_url())
        self.client.get(reverse("admin:login"))
        self.assertEqual(PageView.objects.count(), 1)

    def test_home_previews_published_projects_with_featured_first(self):
        self.project.featured = True
        self.project.save(update_fields=["featured"])
        live_url = "https://demo.example.org"
        projects = [
            Project.objects.create(title=f"Hosted project {index}", short_description="Published summary", is_public=True, live_demo_link=live_url)
            for index in range(4)
        ]
        response = self.client.get(reverse("home"))
        self.assertContains(response, 'href="#projects"')
        self.assertNotContains(response, self.draft.get_absolute_url())
        for project in [self.project, *projects]:
            self.assertContains(response, project.get_absolute_url())
        self.assertNotContains(response, live_url)
        self.assertContains(response, "Published summary")
        self.assertContains(self.client.get(projects[0].get_absolute_url()), live_url)
        content = response.content.decode()
        self.assertLess(content.index(self.project.title), content.index(projects[0].title))
        self.assertLess(content.index('id="projects"'), content.index('id="blog"'))
        self.assertLess(content.index('id="blog"'), content.index('class="stats-grid"'))

    def test_home_previews_six_projects_and_keeps_the_full_listing(self):
        projects = [
            Project.objects.create(
                title=f"Ranked project {index}", short_description="Portfolio sample", is_public=True, display_order=index
            )
            for index in range(1, 8)
        ]
        home = self.client.get(reverse("home"))
        self.assertContains(home, "project-preview-card", count=6)
        self.assertContains(home, projects[0].get_absolute_url())
        self.assertNotContains(home, projects[-1].get_absolute_url())
        self.assertContains(self.client.get(reverse("projects")), projects[-1].get_absolute_url())

    def test_project_thumbnails_use_cover_then_first_screenshot(self):
        first = ProjectImage.objects.create(project=self.project, image="projects/screenshots/first.png")
        second = ProjectImage.objects.create(project=self.project, image="projects/screenshots/second.png")
        for name in ("home", "projects"):
            response = self.client.get(reverse(name))
            self.assertContains(response, first.image.url)
            self.assertNotContains(response, second.image.url)
        self.project.main_image = "projects/cover.png"
        self.project.save(update_fields=["main_image"])
        for name in ("home", "projects"):
            response = self.client.get(reverse(name))
            self.assertContains(response, self.project.main_image.url)
            self.assertNotContains(response, first.image.url)

    def test_blogs_and_research_projects_appear_in_their_own_sections(self):
        work = Project.objects.create(title="Research in progress", is_public=True, status=Project.Status.RESEARCH)
        draft = Project.objects.create(title="Private research", status=Project.Status.RESEARCH)
        unpublished = BlogPost.objects.create(title="Unpublished research note")
        homepage = self.client.get(reverse("home"))
        blog = homepage.content.decode().split('id="blog"', 1)[1].split("</section>", 1)[0]
        self.assertNotIn(work.get_absolute_url(), blog)
        self.assertIn(self.post.get_absolute_url(), blog)
        self.assertNotContains(homepage, draft.get_absolute_url())
        self.assertNotContains(homepage, unpublished.get_absolute_url())
        about = self.client.get(reverse("about"))
        self.assertContains(about, work.get_absolute_url())
        self.assertNotContains(about, draft.get_absolute_url())
        self.assertNotContains(about, self.post.get_absolute_url())

    def test_project_report_only_for_published_projects(self):
        response = self.client.get(reverse("project_report", args=[self.project.slug]))
        self.assertEqual(response.headers["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertIn(b"Project summary", response.content)
        self.assertNotIn(b"Not provided", response.content)
        self.assertEqual(self.client.get(reverse("project_report", args=[self.draft.slug])).status_code, 404)

    def test_comments_require_approval(self):
        url = self.post.get_absolute_url()
        comment_text = "A thoughtful comment on the article."
        self.assertRedirects(self.client.post(url, {"name": "Reader", "email": "reader@example.org", "comment": comment_text}), url)
        comment = BlogComment.objects.get()
        self.assertFalse(comment.is_approved)
        self.assertNotContains(self.client.get(url), comment_text)
        comment.is_approved = True
        comment.save(update_fields=["is_approved"])
        response = self.client.get(url)
        self.assertContains(response, comment_text)
        self.assertNotContains(response, "min read")

    def test_reactions_are_deduplicated_and_respect_visibility(self):
        url = reverse("react_to_content")
        data = {"model": "project", "object_id": self.project.pk, "reaction_type": "like"}
        for _ in range(2):
            response = self.client.post(url, data, headers={"x-requested-with": "XMLHttpRequest"})
            self.assertEqual(response.json()["summary"]["like"], 1)
        self.assertEqual(Reaction.objects.count(), 1)
        self.assertEqual(self.client.post(url, {**data, "object_id": self.draft.pk}).status_code, 404)
        self.assertEqual(self.client.post(url, {**data, "object_id": "bad-id"}).status_code, 400)
        self.assertContains(self.client.get(reverse("certificates")), 'value="certificate"')

    def test_newsletter_deduplicates_and_rejects_external_redirects(self):
        url = reverse("subscribe_newsletter")
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url, {"email": "Reader@example.org", "next": "https://example.org"}), reverse("home"))
        self.client.post(url, {"email": "reader@example.org"})
        self.assertEqual(NewsletterSubscription.objects.count(), 1)


class ProjectOrderingTests(TestCase):
    def setUp(self):
        self.top = Project.objects.create(title="Existing featured", is_public=True, featured=True)
        self.next = Project.objects.create(title="Arrange me first", is_public=True)
        self.draft_project = Project.objects.create(title="Unpublished project")
        self.url = reverse("admin:core_project_reorder")
        self.user = get_user_model().objects.create_superuser("owner", "owner@example.org", "Long-admin-password-914")
        self.client.force_login(self.user)

    def current_order(self):
        return ",".join(map(str, Project.objects.values_list("pk", flat=True)))

    def test_reordering_updates_both_public_pages_and_keeps_drafts_hidden(self):
        self.assertContains(self.client.get(self.url), "Save order")
        self.assertContains(self.client.get(reverse("admin:core_project_changelist")), self.url)
        response = self.client.post(
            self.url,
            {"original_order": self.current_order(), "project_order": [self.draft_project.pk, self.next.pk, self.top.pk]},
        )
        self.assertRedirects(response, self.url)
        latest = Project.objects.create(title="New unranked project", is_public=True, featured=True)
        for name in ("home", "projects"):
            page = self.client.get(reverse(name))
            content = page.content.decode()
            self.assertNotContains(page, self.draft_project.title)
            self.assertLess(content.index(self.next.title), content.index(self.top.title))
            self.assertLess(content.index(self.top.title), content.index(latest.title))

    def test_invalid_and_stale_orders_do_not_change_projects(self):
        order = self.current_order()
        bad = self.client.post(
            self.url,
            {"original_order": order, "project_order": [self.next.pk, self.next.pk, self.top.pk]},
        )
        self.assertEqual(bad.status_code, 400)
        stale = self.client.post(self.url, {"original_order": "", "project_order": order.split(",")})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.current_order(), order)
        self.assertFalse(Project.objects.filter(display_order__isnull=False).exists())

    def test_staff_without_project_permission_cannot_reorder(self):
        viewer = get_user_model().objects.create_user(
            "staff-viewer", "staff-viewer@example.org", "Long-admin-password-915", is_staff=True
        )
        self.client.force_login(viewer)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url).status_code, 403)


class AcademicProfileTests(TestCase):
    def test_academic_sections_and_brand_media(self):
        profile = Profile.objects.create(
            full_name="Researcher",
            professional_title="Research Assistant",
            short_bio="University of Energy and Natural Resources",
            research_experience="I assist with research.",
            research_interests="Artificial Intelligence: Multi-agent systems\nNetworking: Wireless systems",
            research_statement="I study how to keep people in control of automated decisions.",
            teaching_experience="Java, Python, data structures, and the design and analysis of algorithms.",
            volunteer_teaching="I have helped over 200 students learn Python through volunteer tutorials.",
            profile_photo="profile/portrait.jpg",
            site_logo="branding/logo.png",
            education="Computer science degree",
            technology_journey="I build software.",
            career_goals="Continued research",
            tools_used="Python",
            mission="Share practical knowledge",
            github="https://github.com/example",
            linkedin="https://www.linkedin.com/in/example",
        )
        fallback = ExternalProfile.objects.create(platform=ExternalProfile.Platform.YOUTUBE, profile_url="https://www.youtube.com/@example")
        for name in ("home", "about"):
            response = self.client.get(reverse(name))
            self.assertContains(response, profile.profile_photo.url)
            self.assertContains(response, profile.site_logo.url)
            self.assertContains(response, profile.github, count=2)
            self.assertContains(response, profile.linkedin, count=2)
            self.assertContains(response, fallback.profile_url, count=2)
        self.assertContains(response, 'href="#research-statement"')
        self.assertContains(response, 'id="research-statement"')
        self.assertContains(response, "Artificial Intelligence")
        self.assertContains(response, "Wireless systems")
        self.assertContains(response, profile.research_statement)
        self.assertNotContains(self.client.get(reverse("home")), profile.research_statement)
        editor = get_user_model().objects.create_superuser("profile-admin", "profile-admin@example.org", "Long-local-password-914")
        self.client.force_login(editor)
        form = self.client.get(reverse("admin:core_profile_change", args=[profile.pk]))
        for field in ("research_experience", "research_interests", "research_statement"):
            self.assertContains(form, f'name="{field}"')
        profile_change = reverse("admin:core_profile_change", args=[profile.pk])
        self.assertRedirects(self.client.post(profile_change, {
            "full_name": profile.full_name,
            "research_experience": "New research appointment",
            "research_interests": "Computer vision: Dataset evaluation",
            "research_statement": "My next study looks at benchmark reliability.",
            "_save": "Save",
        }), reverse("admin:core_profile_changelist"))
        about = self.client.get(reverse("about"))
        for text in ("New research appointment", "Dataset evaluation", "My next study looks at benchmark reliability."):
            self.assertContains(about, text)
        self.assertContains(response, profile.teaching_experience)
        self.assertContains(response, profile.volunteer_teaching)
        for label in ("Education", "Technology", "Career Goals", "Tools", "Mission", "Experience", "Research Experience", "Tutorials", "Volunteering"):
            self.assertContains(response, label)
        self.assertContains(response, profile.mission)


class LabTopicsTests(TestCase):
    def test_retired_pages_are_unavailable_but_certificates_still_work(self):
        Certificate.objects.create(title="Retained credential", issuing_organization="University")
        for url in ("/career-tracks/", "/career-tracks/example/", "/certificates/verify/", "/integrations/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertNotContains(self.client.get(reverse("home")), f'href="{url}"')
        self.assertContains(self.client.get(reverse("certificates")), "Retained credential")

    def test_combined_topics_only_show_published_items(self):
        PythonPost.objects.create(title="Readable Python", is_public=True)
        CloudPost.objects.create(title="Cloud worksheet", is_public=True)
        CyberFinding.objects.create(title="Public security note", short_summary="A defensive lesson", is_public=True)
        cloud_draft = CloudPost.objects.create(title="Cloud draft", is_public=False)
        category = Category.objects.create(name="Finance", category_type=Category.CategoryType.BLOG)
        article = BlogPost.objects.create(title="Finance explainer", category=category, status=BlogPost.Status.PUBLISHED)
        BlogPost.objects.create(title="Finance draft", category=category)
        url = reverse("lab_topics")
        page = self.client.get(url)
        for public in ("Readable Python", "Cloud worksheet", "Public security note", article.title):
            self.assertContains(page, public)
        for private in (cloud_draft.title, "Finance draft"):
            self.assertNotContains(page, private)
        finance = self.client.get(url, {"topic": "finance"})
        self.assertContains(finance, article.get_absolute_url())
        self.assertNotContains(finance, "Cloud worksheet")
        for route, topic in (("python_career", "python"), ("cloud_computing", "cloud"), ("findings", "findings")):
            self.assertRedirects(self.client.get(reverse(route), {"q": "notes"}), f"{url}?q=notes&topic={topic}")

    def test_article_card_uses_cover_or_inline_image(self):
        cover = BlogPost.objects.create(
            title="With uploaded cover", featured_image="blogs/cover.jpg", status=BlogPost.Status.PUBLISHED
        )
        BlogPost.objects.create(
            title="With inline image",
            full_content=":::image\nurl: /media/blogs/inline.png\nalt: Chart\n:::",
            status=BlogPost.Status.PUBLISHED,
        )
        BlogPost.objects.create(
            title="With screenshot",
            full_content=":::screenshot\n/media/blogs/screenshot.png\n:::",
            status=BlogPost.Status.PUBLISHED,
        )
        BlogPost.objects.create(
            title="Unsafe image",
            full_content=":::image\nurl: javascript:alert(1)\n:::",
            status=BlogPost.Status.PUBLISHED,
        )
        page = self.client.get(reverse("home"))
        self.assertContains(page, cover.featured_image.url)
        self.assertContains(page, "/media/blogs/inline.png")
        self.assertContains(page, "/media/blogs/screenshot.png")
        self.assertNotContains(page, "javascript:alert")
        self.assertContains(page, 'class="research-card-link"', count=4)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_DELIVERY_CONFIGURED=True,
    ADMIN_PASSWORD_RESET_DOMAIN="portfolio.example.org",
    DEFAULT_FROM_EMAIL="admin@example.org",
)
class AdminPasswordResetTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(
            username="editor", email="editor@example.org", password="Old-password-914", is_staff=True
        )

    def test_email_link_resets_staff_password_only_once(self):
        reset_url = reverse("admin_password_reset")
        self.assertContains(self.client.get(reverse("admin:login")), reset_url)
        self.assertRedirects(self.client.post(reset_url, {"email": self.user.email}, secure=True), reverse("password_reset_done"))
        self.client.post(reset_url, {"email": self.user.email.upper()}, secure=True)
        self.assertEqual(len(mail.outbox), 1)
        links = re.findall(r"https://portfolio\.example\.org(/admin/reset/\S+)", mail.outbox[0].body)
        self.assertEqual(len(links), 1)
        token_url = links[0]
        response = self.client.get(token_url, follow=True, secure=True)
        self.assertContains(response, "new_password1")
        confirm_url = response.redirect_chain[-1][0]
        password = "Another-long-password-519"
        self.assertRedirects(
            self.client.post(confirm_url, {"new_password1": password, "new_password2": password}, secure=True),
            reverse("password_reset_complete"),
        )
        self.assertTrue(self.client.login(username=self.user.username, password=password))
        self.assertNotContains(self.client.get(token_url, follow=True, secure=True), "new_password1")

    def test_unknown_inactive_and_non_staff_accounts_receive_no_email(self):
        get_user_model().objects.create_user(username="reader", email="reader@example.org", password="Reader-0915-password")
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        for email in ("reader@example.org", self.user.email, "unknown@example.org"):
            self.assertRedirects(self.client.post(reverse("admin_password_reset"), {"email": email}), reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(EMAIL_DELIVERY_CONFIGURED=False)
    def test_no_mail_configuration_shows_recovery_is_unavailable(self):
        url = reverse("admin_password_reset")
        self.assertContains(self.client.get(url), "Password reset email is not configured")
        self.assertEqual(self.client.post(url, {"email": self.user.email}).status_code, 503)
