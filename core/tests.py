from django.test import TestCase
from django.urls import reverse

from .models import BlogPost, BlogComment, Certificate, NewsletterSubscription, PageView, Project, Reaction


class RestoredFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.project = Project.objects.create(title="Public project", short_description="Project summary", is_public=True)
        cls.draft = Project.objects.create(title="Draft project", short_description="Private summary")
        cls.post = BlogPost.objects.create(title="Published article", full_content="Article", status=BlogPost.Status.PUBLISHED)
        cls.certificate = Certificate.objects.create(title="Credential", issuing_organization="University")

    def test_lab_menu_and_analytics(self):
        response = self.client.get(reverse("home"), HTTP_USER_AGENT="test agent", REMOTE_ADDR="192.0.2.2")
        for route in ("career_tracks", "findings", "gallery", "videos", "python_career", "cloud_computing", "timeline"):
            self.assertContains(response, f'href="{reverse(route)}"')
        view = PageView.objects.get(path=reverse("home"))
        self.assertIsNone(view.ip_address)
        self.assertEqual(view.user_agent, "")
        self.client.get(self.draft.get_absolute_url())
        self.client.get(reverse("admin:login"))
        self.assertEqual(PageView.objects.count(), 1)

    def test_home_lists_all_published_projects_with_featured_first(self):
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
        self.assertContains(response, live_url)
        content = response.content.decode()
        self.assertLess(content.index(self.project.title), content.index(projects[0].title))
        self.assertLess(content.index('id="projects"'), content.index('class="stats-grid"'))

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
