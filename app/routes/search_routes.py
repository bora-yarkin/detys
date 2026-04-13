# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

import bleach
from flask import Blueprint, request, render_template, jsonify, url_for
from app.models import Club, Event, Post

search_bp = Blueprint("search", __name__)


@search_bp.route("/search")
def search():
    query = request.args.get("q", "").strip()
    clubs = []
    events = []
    posts = []
    if query:
        clubs = Club.query.filter(Club.name.ilike(f"%{query}%") | Club.description.ilike(f"%{query}%")).all()
        events = Event.query.filter(Event.title.ilike(f"%{query}%") | Event.description.ilike(f"%{query}%")).all()
        posts = Post.query.filter(Post.title.ilike(f"%{query}%") | Post.content.ilike(f"%{query}%")).all()

    wants_json = request.args.get("format") == "json" or (
        request.accept_mimetypes["application/json"] > request.accept_mimetypes["text/html"]
    )

    if wants_json:
        def _plain(text):
            return bleach.clean(text or "", tags=[], attributes={}, strip=True)

        def club_payload(club):
            return {
                "id": club.id,
                "name": club.name,
                "description": _plain(club.description)[:140],
                "url": url_for("club.club_detail", club_id=club.id),
            }

        def event_payload(event):
            return {
                "id": event.id,
                "title": event.title,
                "date": event.date.isoformat() if event.date else None,
                "club": event.club.name if event.club else "",
                "category": event.category.name if event.category else "",
                "description": _plain(event.description)[:140],
                "url": url_for("event.event_detail", event_id=event.id),
            }

        def post_payload(post):
            return {
                "id": post.id,
                "title": post.title,
                "posted_at": post.posted_at.isoformat() if post.posted_at else None,
                "author": post.author.username if post.author else "",
                "excerpt": _plain(post.content)[:140],
                "url": url_for("post.view_post", post_id=post.id),
            }

        return jsonify(
            {
                "query": query,
                "counts": {"clubs": len(clubs), "events": len(events), "posts": len(posts)},
                "clubs": [club_payload(c) for c in clubs[:5]],
                "events": [event_payload(e) for e in events[:5]],
                "posts": [post_payload(p) for p in posts[:5]],
            }
        )

    return render_template("search/results.html", query=query, clubs=clubs, events=events, posts=posts)
