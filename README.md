# kwip.tech

A production media management platform built on the [Scoped](https://github.com/kwip-info/scoped) framework. Teams create content items (YouTube videos, LinkedIn posts), route them through review pipelines, schedule publishing, and push to platforms via API integrations.

## Quick Start

```bash
# From the media_manager directory
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install -e path/to/scoped[django]

# Create tables and seed demo data
python manage.py migrate
python manage.py setup_pipeline
python manage.py seed_demo

# Start the server
python manage.py runserver
```

Open http://localhost:8000 and log in with any demo user (password: `demo`).

## Demo Users

| User | Role | What They See |
|------|------|---------------|
| **alice** | Team Owner | All content, full control, admin actions |
| **bob** | Editor | Team content, can create and edit |
| **carol** | Viewer | Team content, read-only access |

## Features

### Content Management
- Create YouTube videos, LinkedIn posts, and generic content
- Rich content fields per type (tags, categories, chapters, thumbnails)
- File uploads attached as Scoped blobs
- Full-text search across all content
- Version history for every edit

### Review Pipeline
- 5-stage pipeline: Draft -> In Review -> Approved -> Scheduled -> Published
- Submit for review, approve, reject with reasons
- Pending review queue for team admins

### Team Collaboration
- Create teams with invite-based membership
- Role-based access: Owner, Admin, Editor, Viewer
- Content automatically shared with team via Scoped projections
- Object isolation -- each user only sees what they should

### Platform Integrations
- Connect YouTube and LinkedIn accounts (simulated OAuth for V1)
- Platform adapters for publishing content
- Encrypted credential storage via Scoped SecretVault

### Audit & Activity
- Immutable audit trail of every operation
- Filterable by action type
- Notification inbox

## Content Types

### YouTube Video
Title, description, tags, category (podcast/tutorial/funny/etc.), privacy, reference links, chapters, notes, video file, thumbnail.

### LinkedIn Post
Text (3000 char limit), visibility, post type (text/image/video/article/poll), hashtags, article URL, images.

### Generic Content
Title, body, tags, category, notes, attachments.

## Architecture

### Django Apps
- **config/** -- Django project settings, root URLs
- **core/** -- Auth bridge (UserPrincipalMapping), Scoped service registry, middleware, template tags, seed data
- **accounts/** -- Signup, login, logout, profile
- **content/** -- Dashboard, content CRUD, search, audit trail, notifications, review queue
- **teams/** -- Team creation, member management, invites, settings
- **integrations/** -- Platform connections, OAuth flows, adapters
- **publishing/** -- Publish orchestration

### Scoped Layers Used
| Layer | Feature |
|-------|---------|
| L2 Identity | Users as principals |
| L3 Objects | Content items as versioned objects |
| L3 Blobs | File attachments (video, images, docs) |
| L4 Tenancy | Teams as scopes, member roles |
| L4 Projection | Share content with team members |
| L6 Audit | Every operation traced |
| L9 Flow | Content review pipeline |
| L11 Secrets | Encrypted OAuth tokens |
| A6 Search | Full-text content search |

### Tech Stack
- **Django 4.2+** with function-based views
- **Tailwind CSS** via CDN (no build step)
- **SQLite** for both Django and Scoped storage
- **Server-side rendered** -- no frontend framework

## File Structure

```
media_manager/
  manage.py
  requirements.txt
  config/                  # Django project package
    settings.py, urls.py, wsgi.py
  core/                    # Scoped bridge + services
    models.py              # UserPrincipalMapping, TeamInvite
    middleware.py           # resolve_principal
    services.py            # get_services() singleton
    templatetags/media_tags.py
    management/commands/
      setup_pipeline.py    # Create content pipeline
      seed_demo.py         # Rich demo data
  accounts/                # Auth views
  content/                 # Content CRUD, dashboard, audit, review
  teams/                   # Team management
  integrations/            # Platform connections
    platforms/             # YouTube + LinkedIn adapters
  publishing/              # Publish orchestration
  templates/               # 27 templates
    base.html, components/, accounts/, content/,
    dashboard/, teams/, integrations/, review/,
    audit/, notifications/
  static/
    css/custom.css, js/app.js
```
