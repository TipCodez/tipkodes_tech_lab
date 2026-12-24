# TIPKODES TECH LAB

TIPKODES TECH LAB is a Django and Bootstrap portfolio for projects, technical writing, research, credentials, and a CV.

## Features

- Project portfolio with screenshots, repository links, and live sites
- Writing, research findings, certificates, and downloadable CV and project documents
- Search across published work and a contact form that saves messages
- A shared Lab Topics page for Python, cloud computing, finance articles, and security findings
- Moderated blog comments, reactions, newsletter signups, and downloadable project reports
- Admin dashboard with subscriber, comment, and page-view counts
- Django Admin for editing content and controlling what is published

## Tech Stack

- Backend: Django
- Frontend: HTML, CSS, Bootstrap 5, JavaScript
- Database: SQLite for development, PostgreSQL-ready through `DATABASE_URL`
- Admin: Django Admin
- Static files: Whitenoise-ready
- Media: Cloudinary when configured, local media storage for development

## Project Structure

```text
tipkodes_tech_lab/
|-- manage.py
|-- requirements.txt
|-- .env.example
|-- config/
|-- core/
|-- templates/
|-- static/
|-- media/
```

## Windows Setup

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open the website:

```text
http://127.0.0.1:8000/
```

Open Django Admin:

```text
http://127.0.0.1:8000/admin/
```

## Environment Variables

Copy `.env.example` to `.env` for your deployment host and set:

- `SECRET_KEY`
- `DEBUG`
- `USE_MANIFEST_STATIC` (`True` only after running `collectstatic` for production)
- `ENABLE_NGROK` (`True` when testing through an ngrok public URL)
- `ALLOWED_HOSTS`
- `DATABASE_URL`
- `EMAIL_HOST`
- `EMAIL_PORT`
- `EMAIL_HOST_USER`
- `EMAIL_HOST_PASSWORD`
- Cloudinary variables for future media storage
- `SECURE_SSL_REDIRECT` and `SECURE_HSTS_SECONDS` for HTTPS-only production deployments

The current settings read environment variables directly. For local development, defaults are provided so the project can run immediately after installing requirements.

## Internet Testing With ngrok

Set this in your environment when exposing the local Django server through ngrok:

```powershell
$env:ENABLE_NGROK="True"
python manage.py runserver 127.0.0.1:8000
ngrok http 8000
```

Ngrok hostnames are allowed by default through `ENABLE_NGROK=True`. Set `ENABLE_NGROK=False` only when you want to disable ngrok host support. Restart Django after changing environment variables.

## Render Hosting While Building

This repo includes Render-ready deployment files:

- `render.yaml` creates a web service and PostgreSQL database.
- `build.sh` installs dependencies, collects static files, and runs migrations.
- `runtime.txt` pins Python for Render.

Recommended Render setup:

1. Push your latest code to GitHub.
2. In Render, choose **New +** then **Blueprint**.
3. Connect this repository.
4. Render will read `render.yaml` and create:
   - web service: `tipkodes-tech-lab`
   - database: `tipkodes-tech-lab-db`
5. After deployment, open the Render shell and create your admin user:

```bash
python manage.py createsuperuser
```

Render environment defaults from `render.yaml`:

- `DEBUG=False`
- `USE_MANIFEST_STATIC=True`
- `ENABLE_NGROK=False`
- `SECURE_SSL_REDIRECT=True`
- `ALLOWED_HOSTS=.onrender.com`
- `CSRF_TRUSTED_ORIGINS=https://*.onrender.com`
- `DATABASE_URL` from the Render PostgreSQL database

### Cloudinary Media

In the Render service's **Environment** settings, set `CLOUDINARY_URL` to the connection URL from your Cloudinary console. Alternatively, set all three of `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, and `CLOUDINARY_API_SECRET`. The URL takes precedence when both methods are present. Keep these values out of Git and redeploy after configuring them.

Under **Admin → Manage projects**, open a project and upload a **Main image**. If it has no main image, the first project screenshot is used instead. The homepage shows up to six published projects in the saved Admin order; the full Projects page shows the rest. Files previously saved only to Render's local filesystem are not automatically transferred to Cloudinary. Re-upload the original files for any missing images.

For manual free Web Service setup, copy the values from `render.env.example` into Render's Environment tab.

## Updating the Academic Profile

In Django Admin, select **Edit profile and logo**, then open your existing profile. Upload the portrait and logo under **Identity**. Keep education, technology, career goals, tools, and mission under **Story**. Use **Academic experience** to edit tutorials and volunteering. Social links appear on Home, About, and in the footer. Update your CV PDF separately under **Resumes**.

Use **Research** on the same profile to update the research experience, interests, and statement shown on About. Add one interest per line in the form `Topic: description`.

The homepage previews published projects first, followed by published blog posts. A published project with **Research Stage** status also appears under **Research Projects** on About.

## Admin Password Recovery

On the admin sign-in page, click **Forgotten your password or username?** and enter the email address on your active staff user account under **Users**. The public profile email is separate.

- Set the existing SMTP settings and `DEFAULT_FROM_EMAIL` on a host that supports outbound SMTP. Free Render web services block outbound SMTP ports 25, 465, and 587; they require a separately configured HTTPS mail provider instead.
- For a custom domain, set `ADMIN_PASSWORD_RESET_DOMAIN` to the public hostname without a scheme or trailing slash. Render's service hostname is used by default. Production reset links use HTTPS.
- Without email delivery, an authorized maintainer can run `python manage.py changepassword <username>` in a trusted terminal connected to the deployed database. Enter the password at the private prompt, not in source code or chat.

## Lab Topics

The old Python, cloud, and findings URLs redirect to their tabs under **Lab Topics**. Published blog posts in the **Finance** category or with the **Finance** tag appear in its tab. Article cards prefer the featured image, then the sharing image, then an image already embedded in the post.

Career Tracks, Certificate Verification, and Integrations are no longer public pages. Certificate records and existing social links are preserved. Former career-track and integration records are retained; no database deletion is performed.

## Updating Projects

Select **Arrange projects** on the dashboard or project list. Drag a project to its new position or use the arrow buttons, then select **Save order**. Published projects follow that order on the homepage and Projects page; drafts stay hidden. Newly added projects appear after the ordered entries until you place them.

1. Open Django Admin and select **Manage projects**. For entries with a live URL, select **Manage hosted projects**.
2. Edit repository URLs, live site URLs, status, and publication or featured flags directly in the list. Select **Save** once per page after editing.
3. Open a project title to change its summary, write-up, screenshots, or attachments. Leave optional fields blank when you have no verified information to add.
4. New projects start unpublished. Add a title and summary, verify any links, and check **Published** when the project is ready. On the public Projects page, select **With a live site** to show hosted work.

## Upgrading an Existing Site

Back up the database before running `python manage.py migrate`. The migration keeps existing projects published and hides recognized demo records. It also archives posts in the former AI Drafts category and removes the old AI settings, interaction history, generated metadata, and reading-time fields. Ordinary blog text is retained. Remove unused provider credentials from the hosting environment after deploying the upgrade.

## Author

Raphael Tibil Punobyin

BSc. Computer Science Student | AWS Certified Cloud Practitioner | Cybersecurity Enthusiast | Python Developer specializing in backend development with Django and FastAPI.
