import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.contenttypes.models import ContentType
from django.core.paginator import Paginator
from django.core.mail import EmailMessage
from django.core.mail import get_connection
from django.db.models import Count, Q
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.dateparse import parse_date
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import BlogCommentForm, CertificateVerificationForm, ContactForm, NewsletterSubscriptionForm
from .models import (
    BlogPost,
    CareerTrack,
    Category,
    Certificate,
    CloudPost,
    CyberFinding,
    DeploymentEntry,
    ExternalProfile,
    GalleryImage,
    NewsletterSubscription,
    Profile,
    Project,
    PythonPost,
    Reaction,
    Resume,
    Skill,
    Tag,
    Testimonial,
    TimelineEvent,
    Video,
    youtube_embed_url_with_origin,
    youtube_watch_url,
)


logger = logging.getLogger(__name__)


def paginate(request, queryset, per_page=9):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get("page"))


def filter_by_category(request, queryset):
    category = request.GET.get("category")
    if category:
        queryset = queryset.filter(category__slug=category)
    return queryset


def page_context(title, subtitle, queryset=None, categories=None):
    return {
        "page_title": title,
        "page_subtitle": subtitle,
        "categories": categories,
        "items": queryset,
    }


def build_search_result(item, result_type, title, snippet, url, date):
    return {
        "item": item,
        "type": result_type,
        "title": title,
        "snippet": snippet,
        "url": url,
        "date": date,
    }


def simple_pdf_response(filename, title, lines):
    def pdf_escape(value):
        return str(value).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content_lines = [title, ""] + [line for line in lines if line is not None]
    text_ops = ["BT", "/F1 12 Tf", "72 760 Td", "18 TL"]
    for line in content_lines[:36]:
        text_ops.append(f"({pdf_escape(line)[:95]}) Tj")
        text_ops.append("T*")
    text_ops.append("ET")
    stream = "\n".join(text_ops).encode("latin-1", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode())
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    response = HttpResponse(bytes(pdf), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response

def home(request):
    public_projects = list(Project.objects.published().select_related("category"))
    return render(
        request,
        "home.html",
        {
            "public_projects": public_projects,
            "latest_blogs": BlogPost.objects.published()[:3],
            "latest_findings": CyberFinding.objects.filter(is_public=True)[:3],
            "featured_certificates": Certificate.objects.filter(is_public=True, featured=True)[:4],
            "skills_preview": Skill.objects.all()[:12],
            "portfolio_counts": {
                "Projects": len(public_projects),
                "Blog posts": BlogPost.objects.published().count(),
                "Findings": CyberFinding.objects.filter(is_public=True).count(),
                "Credentials": Certificate.objects.filter(is_public=True).count(),
                "Skills": Skill.objects.count(),
                "Videos": Video.objects.filter(is_public=True).count(),
            },
        },
    )


def about(request):
    return render(
        request,
        "about.html",
        {
            "profile": Profile.objects.order_by("-updated_at").first(),
            "site_resume": Resume.objects.order_by("-updated_at").first(),
        },
    )


def career_tracks(request):
    qs = filter_by_category(request, CareerTrack.objects.select_related("category"))
    q = request.GET.get("q")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(short_description__icontains=q) | Q(tools_used__icontains=q))
    return render(
        request,
        "career_tracks.html",
        page_context(
            "Career Tracks",
            "Cybersecurity, Python, cloud computing, and software engineering.",
            paginate(request, qs),
            Category.objects.filter(category_type=Category.CategoryType.CAREER),
        ),
    )


def career_track_detail(request, slug):
    track = get_object_or_404(CareerTrack, slug=slug)
    return render(
        request,
        "career_track_detail.html",
        {
            "track": track,
            "related_projects": track.projects.published()[:6],
            "related_blogs": BlogPost.objects.published().filter(full_content__icontains=track.title)[:4],
            "related_certificates": track.certificates.filter(is_public=True)[:6],
        },
    )


def projects(request):
    qs = filter_by_category(request, Project.objects.published().select_related("category", "career_track"))
    if request.GET.get("hosted") == "1":
        qs = qs.exclude(live_demo_link="")
    q = request.GET.get("q")
    tech = request.GET.get("technology")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(short_description__icontains=q) | Q(full_description__icontains=q))
    if tech:
        qs = qs.filter(technologies_used__icontains=tech)
    return render(
        request,
        "projects.html",
        page_context("Projects", "Real-world builds, labs, research, automations, and deployment work.", paginate(request, qs), Category.objects.filter(category_type=Category.CategoryType.PROJECT)),
    )


def project_detail(request, slug):
    project = get_object_or_404(Project.objects.published().select_related("category", "career_track").prefetch_related("images"), slug=slug)
    related_blogs = BlogPost.objects.published().filter(
        Q(full_content__icontains=project.title) | Q(short_excerpt__icontains=project.title)
    )[:4]
    return render(
        request,
        "project_detail.html",
        {"project": project, "related_blogs": related_blogs, "reaction_summary": Reaction.summary_for(project)},
    )


def project_report(request, slug):
    project = get_object_or_404(Project.objects.published().select_related("category", "career_track"), slug=slug)
    lines = [f"Status: {project.status}", "", project.short_description]
    if project.category:
        lines.append(f"Category: {project.category.name}")
    if project.career_track:
        lines.append(f"Career track: {project.career_track.title}")
    for label, value in (
        ("Technologies", project.technologies_used),
        ("Problem solved", project.problem_solved),
        ("Key features", project.key_features),
        ("Repository", project.github_link),
        ("Live site", project.live_demo_link),
    ):
        if value:
            lines.extend(("", f"{label}: {value}"))
    return simple_pdf_response(f"{project.slug}-report.pdf", project.title, lines)


def findings(request):
    qs = CyberFinding.objects.filter(is_public=True)
    q = request.GET.get("q")
    severity = request.GET.get("severity")
    vulnerability = request.GET.get("vulnerability")
    target = request.GET.get("target")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(short_summary__icontains=q) | Q(full_description__icontains=q))
    if severity:
        qs = qs.filter(severity=severity)
    if vulnerability:
        qs = qs.filter(vulnerability_type__icontains=vulnerability)
    if target:
        qs = qs.filter(target_type__icontains=target)
    return render(request, "findings.html", {"items": paginate(request, qs), "severity_choices": CyberFinding.Severity.choices, "page_title": "Cybersecurity Findings", "page_subtitle": "Ethical findings, lab reports, learning writeups, and responsible disclosure notes."})


def finding_detail(request, slug):
    return render(request, "finding_detail.html", {"finding": get_object_or_404(CyberFinding, slug=slug, is_public=True)})


def python_career(request):
    qs = PythonPost.objects.filter(is_public=True)
    q = request.GET.get("q")
    area = request.GET.get("area")
    difficulty = request.GET.get("difficulty")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(code_snippet__icontains=q))
    if area:
        qs = qs.filter(python_area__icontains=area)
    if difficulty:
        qs = qs.filter(difficulty_level=difficulty)
    return render(request, "python_career.html", {"items": paginate(request, qs), "difficulty_choices": PythonPost.Difficulty.choices})


def cloud_computing(request):
    qs = filter_by_category(request, CloudPost.objects.filter(is_public=True).select_related("category"))
    q = request.GET.get("q")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(tools_used__icontains=q) | Q(steps_notes__icontains=q))
    return render(request, "cloud_computing.html", {"items": paginate(request, qs), "categories": Category.objects.filter(category_type=Category.CategoryType.CLOUD), "featured_items": CloudPost.objects.filter(is_public=True, featured=True)[:3]})


def blog(request):
    qs = BlogPost.objects.published().select_related("category").prefetch_related("tags")
    qs = filter_by_category(request, qs)
    q = request.GET.get("q")
    tag = request.GET.get("tag")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(short_excerpt__icontains=q) | Q(full_content__icontains=q))
    if tag:
        qs = qs.filter(tags__slug=tag)
    featured_posts = []
    if not (q or tag or request.GET.get("category")):
        featured_posts = list(qs.filter(featured=True)[:3])
        qs = qs.exclude(pk__in=[post.pk for post in featured_posts])
    items = paginate(request, qs)
    return render(
        request,
        "blog.html",
        {
            "featured_posts": featured_posts,
            "items": paginate(request, qs.distinct()),
            "categories": Category.objects.filter(pk__in=BlogPost.objects.published().values("category_id")),
            "tags": Tag.objects.filter(blogpost__in=BlogPost.objects.published()).distinct().order_by("name")[:24],
        },
    )


def blog_detail(request, slug):
    post = get_object_or_404(BlogPost.objects.published().prefetch_related("tags"), slug=slug)
    comment_form = BlogCommentForm(request.POST or None)
    if request.method == "POST" and comment_form.is_valid():
        comment = comment_form.save(commit=False)
        comment.post = post
        comment.save()
        messages.success(request, "Your comment was submitted and is waiting for approval.")
        return redirect(post.get_absolute_url())
    related = BlogPost.objects.published().exclude(pk=post.pk)
    if post.category_id:
        related = related.filter(Q(category=post.category) | Q(tags__in=post.tags.all()))
    else:
        related = related.filter(tags__in=post.tags.all())
    related = related.distinct().select_related("category").prefetch_related("tags")[:3]
    return render(
        request,
        "blog_detail.html",
        {
            "post": post,
            "related_posts": related,
            "comment_form": comment_form,
            "comments": post.comments.filter(is_approved=True),
            "reaction_summary": Reaction.summary_for(post),
        },
    )


def gallery(request):
    qs = filter_by_category(request, GalleryImage.objects.select_related("category"))
    q = request.GET.get("q")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))
    return render(request, "gallery.html", {"items": paginate(request, qs, 12), "categories": Category.objects.filter(category_type=Category.CategoryType.GALLERY)})


def videos(request):
    qs = filter_by_category(request, Video.objects.filter(is_public=True).select_related("category"))
    q = request.GET.get("q")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))
    return render(request, "videos.html", {"items": paginate(request, qs), "categories": Category.objects.filter(category_type=Category.CategoryType.VIDEO)})


def video_detail(request, slug):
    video = get_object_or_404(Video, slug=slug, is_public=True)
    origin = request.build_absolute_uri("/")[:-1]
    return render(
        request,
        "video_detail.html",
        {
            "video": video,
            "video_embed_url": youtube_embed_url_with_origin(video.youtube_embed_url, origin),
            "video_watch_url": youtube_watch_url(video.youtube_embed_url),
            "reaction_summary": Reaction.summary_for(video),
        },
    )


def certificates(request):
    qs = filter_by_category(request, Certificate.objects.filter(is_public=True).select_related("category", "related_career_track"))
    q = request.GET.get("q")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(issuing_organization__icontains=q) | Q(description__icontains=q))
    return render(request, "certificates.html", {"items": paginate(request, qs, 12), "categories": Category.objects.filter(category_type=Category.CategoryType.CERTIFICATE)})


def verify_certificate(request):
    form = CertificateVerificationForm(request.GET or None)
    certificate = None
    searched = False
    if form.is_valid():
        searched = True
        credential_id = form.cleaned_data["credential_id"].strip()
        certificate = Certificate.objects.filter(is_public=True, credential_id__iexact=credential_id).first()
    return render(request, "certificate_verify.html", {"form": form, "certificate": certificate, "searched": searched})


def skills(request):
    category = request.GET.get("category")
    qs = Skill.objects.select_related("category")
    if category:
        qs = qs.filter(category__slug=category)
    grouped = qs.values("category__name").annotate(total=Count("id")).order_by("category__name")
    return render(request, "skills.html", {"skills": qs, "groups": grouped, "categories": Category.objects.filter(category_type=Category.CategoryType.SKILL)})


def resume(request):
    return render(request, "resume.html", {"resume": Resume.objects.order_by("-updated_at").first()})


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        contact_message = form.save()
        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "") or getattr(settings, "EMAIL_HOST_USER", "")
        recipient = getattr(settings, "CONTACT_RECIPIENT_EMAIL", "") or from_email

        if getattr(settings, "EMAIL_HOST", "") and from_email and recipient:
            try:
                connection = get_connection(timeout=getattr(settings, "EMAIL_TIMEOUT", 8))
                email = EmailMessage(
                    subject=f"New TIPKODES TECH LAB message: {contact_message.subject}",
                    body=(
                        f"From: {contact_message.name} <{contact_message.email}>\n\n"
                        f"{contact_message.message}"
                    ),
                    from_email=from_email,
                    to=[recipient],
                    reply_to=[contact_message.email],
                    connection=connection,
                )
                email.send(fail_silently=False)
            except Exception:
                logger.exception("Contact email delivery failed for message %s", contact_message.pk)
        messages.success(request, "Your message was received.")
        return redirect("contact")
    return render(request, "contact.html", {"form": form, "profile": Profile.objects.order_by("-updated_at").first()})


def testimonials(request):
    qs = Testimonial.objects.filter(is_public=True)
    return render(request, "testimonials.html", {"items": paginate(request, qs, 9)})


def timeline(request):
    qs = TimelineEvent.objects.filter(is_public=True)
    return render(request, "timeline.html", {"items": qs})


def integrations(request):
    origin = request.build_absolute_uri("/")[:-1]
    profiles = list(ExternalProfile.objects.filter(is_active=True))
    for profile in profiles:
        profile.player_embed_url = youtube_embed_url_with_origin(profile.embed_url, origin) if profile.embed_url else ""
        profile.watch_url = youtube_watch_url(profile.embed_url or profile.profile_url)
    return render(request, "integrations.html", {"profiles": profiles})


def deployment(request):
    entries = DeploymentEntry.objects.filter(is_active=True)
    architecture = entries.filter(section=DeploymentEntry.Section.ARCHITECTURE)
    checklist = entries.filter(section=DeploymentEntry.Section.CHECKLIST)
    targets = entries.filter(section=DeploymentEntry.Section.TARGET)
    return render(
        request,
        "deployment.html",
        {
            "architecture_entries": architecture,
            "checklist_entries": checklist,
            "target_entries": targets,
        },
    )


def engagement_redirect(request, fallback):
    next_url = request.POST.get("next")
    if url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
        return redirect(next_url)
    return redirect(fallback)


@require_POST
def subscribe_newsletter(request):
    form = NewsletterSubscriptionForm(request.POST)
    if form.is_valid():
        _, created = NewsletterSubscription.objects.get_or_create(
            email=form.cleaned_data["email"].lower(),
            defaults={
                "name": form.cleaned_data["name"],
                "source": request.POST.get("source", "website")[:120],
            },
        )
        if created:
            messages.success(request, "You are subscribed to TIPKODES TECH LAB updates.")
        else:
            messages.info(request, "This email already has a subscription record.")
    else:
        messages.error(request, "Please enter a valid name and email address.")
    return engagement_redirect(request, reverse("home"))


@require_POST
def react_to_content(request):
    targets = {
        "project": Project.objects.published(),
        "blog": BlogPost.objects.published(),
        "video": Video.objects.filter(is_public=True),
        "certificate": Certificate.objects.filter(is_public=True),
    }
    target = targets.get(request.POST.get("model"))
    reaction_type = request.POST.get("reaction_type")
    try:
        object_id = int(request.POST.get("object_id", ""))
        if not 0 < object_id <= 2**31 - 1:
            raise ValueError
    except ValueError:
        return HttpResponseBadRequest("Invalid content ID.")
    if target is None or reaction_type not in Reaction.ReactionType.values:
        return HttpResponseBadRequest("Invalid reaction.")

    item = get_object_or_404(target, pk=object_id)
    if not request.session.session_key:
        request.session.create()
    Reaction.objects.get_or_create(
        content_type=ContentType.objects.get_for_model(item),
        object_id=item.pk,
        reaction_type=reaction_type,
        session_key=request.session.session_key,
    )
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "summary": Reaction.summary_for(item)})

    fallback = reverse("certificates") if isinstance(item, Certificate) else item.get_absolute_url()
    return engagement_redirect(request, fallback)

def search_results(request):
    q = request.GET.get("q", "").strip()
    result_type = request.GET.get("type", "all")
    sort = request.GET.get("sort", "newest")
    date_from = parse_date(request.GET.get("from", "") or "")
    date_to = parse_date(request.GET.get("to", "") or "")
    results = []
    if q:
        search_sets = [
            (
                "project",
                Project.objects.published().filter(Q(title__icontains=q) | Q(short_description__icontains=q) | Q(full_description__icontains=q)),
                lambda item: build_search_result(item, "Project", item.title, item.short_description, item.get_absolute_url(), item.created_at.date()),
            ),
            (
                "blog",
                BlogPost.objects.published().filter(Q(title__icontains=q) | Q(short_excerpt__icontains=q) | Q(full_content__icontains=q)),
                lambda item: build_search_result(item, "Blog", item.title, item.short_excerpt, item.get_absolute_url(), (item.published_date or item.created_at).date()),
            ),
            (
                "finding",
                CyberFinding.objects.filter(is_public=True).filter(Q(title__icontains=q) | Q(short_summary__icontains=q) | Q(full_description__icontains=q)),
                lambda item: build_search_result(item, "Finding", item.title, item.short_summary, item.get_absolute_url(), item.created_at.date()),
            ),
            (
                "video",
                Video.objects.filter(is_public=True).filter(Q(title__icontains=q) | Q(description__icontains=q)),
                lambda item: build_search_result(item, "Video", item.title, item.description, item.get_absolute_url(), item.created_at.date()),
            ),
            (
                "certificate",
                Certificate.objects.filter(is_public=True).filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(issuing_organization__icontains=q)),
                lambda item: build_search_result(item, "Certificate", item.title, item.description or item.issuing_organization, reverse("certificates"), item.created_at.date()),
            ),
            (
                "testimonial",
                Testimonial.objects.filter(is_public=True).filter(Q(name__icontains=q) | Q(role__icontains=q) | Q(organization__icontains=q) | Q(quote__icontains=q)),
                lambda item: build_search_result(item, "Testimonial", item.name, item.quote, reverse("testimonials"), item.created_at.date()),
            ),
            (
                "timeline",
                TimelineEvent.objects.filter(is_public=True).filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(category__icontains=q)),
                lambda item: build_search_result(item, "Timeline", item.title, item.description, reverse("timeline"), item.event_date),
            ),
            (
                "gallery",
                GalleryImage.objects.filter(Q(title__icontains=q) | Q(description__icontains=q)),
                lambda item: build_search_result(item, "Gallery", item.title, item.description, reverse("gallery"), item.created_at.date()),
            ),
            (
                "python",
                PythonPost.objects.filter(is_public=True).filter(Q(title__icontains=q) | Q(description__icontains=q)),
                lambda item: build_search_result(item, "Python", item.title, item.description, reverse("python_career"), item.created_at.date()),
            ),
            (
                "cloud",
                CloudPost.objects.filter(is_public=True).filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(steps_notes__icontains=q)),
                lambda item: build_search_result(item, "Cloud", item.title, item.description, reverse("cloud_computing"), item.created_at.date()),
            ),
        ]
        for key, queryset, serializer in search_sets:
            if result_type not in ("all", key):
                continue
            for item in queryset:
                row = serializer(item)
                if date_from and row["date"] < date_from:
                    continue
                if date_to and row["date"] > date_to:
                    continue
                results.append(row)
        results.sort(key=lambda row: (row["title"].lower() if sort == "title" else row["date"]), reverse=(sort == "newest"))
    return render(
        request,
        "search_results.html",
        {
            "query": q,
            "selected_type": result_type,
            "selected_sort": sort,
            "date_from": request.GET.get("from", ""),
            "date_to": request.GET.get("to", ""),
            "items": paginate(request, results, 10),
        },
    )


def custom_404(request, exception):
    return render(request, "404.html", status=404)


def custom_500(request):
    return render(request, "500.html", status=500)
