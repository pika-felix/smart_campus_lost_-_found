import os
import secrets
import uuid

from flask import (Blueprint, abort, current_app, flash, g, redirect,
                   render_template, request, send_from_directory, url_for)

from . import matching, vocab
from .db import get_db
from .KTran import _

bp = Blueprint("main", __name__)

ALLOWED_PHOTO_EXT = {"jpg", "jpeg", "png", "gif", "webp"}
STATUSES = ["open", "claimed", "returned"]

# Columns safe to show to any signed-in student. contact / hidden_detail /
# manage_token are deliberately absent so templates can't leak them.
PUBLIC_COLS = ("id, user_id, kind, title, category, description, color, "
               "place, event_time, photo, status, created_at")


@bp.app_context_processor
def inject_vocab():
    return {"CATEGORIES": vocab.CATEGORIES,
            "CATEGORY_LABELS": vocab.CATEGORY_LABELS,
            "STATUSES": STATUSES}


def _public_report(report_id):
    row = get_db().execute(f"SELECT {PUBLIC_COLS} FROM reports WHERE id = ?",
                           (report_id,)).fetchone()
    if row is None:
        abort(404)
    return dict(row)


def _own_report(report_id):
    """The poster's report, or any report for an admin."""
    row = get_db().execute("SELECT * FROM reports WHERE id = ?",
                           (report_id,)).fetchone()
    if row is None or (row["user_id"] != g.user["id"] and not g.user["is_admin"]):
        abort(404)  # don't reveal whether someone else's report exists
    return dict(row)


def _matches_for(report, limit=10):
    other = "found" if report["kind"] == "lost" else "lost"
    rows = get_db().execute(
        f"SELECT {PUBLIC_COLS} FROM reports WHERE kind = ? AND status = 'open'",
        (other,)).fetchall()
    candidates = [dict(r) for r in rows]
    min_score = current_app.config["MIN_MATCH_SCORE"]
    if report["kind"] == "lost":
        ranked = matching.rank(report, candidates, min_score=min_score)
    else:  # score from the found report's side (same function, swapped args)
        ranked = [(c, matching.score_pair(c, report)) for c in candidates]
        ranked = [r for r in ranked if r[1].score >= min_score]
        ranked.sort(key=lambda r: -r[1].score)
    return ranked[:limit]


# --------------------------------------------------------------------------
# Dashboard
# --------------------------------------------------------------------------

@bp.route("/")
def home():
    db, uid = get_db(), g.user["id"]
    stats = db.execute(
        "SELECT"
        " (SELECT COUNT(*) FROM reports WHERE user_id = :u AND kind='lost' AND status='open'),"
        " (SELECT COUNT(*) FROM reports WHERE user_id = :u AND kind='found' AND status='open'),"
        " (SELECT COUNT(*) FROM claims c JOIN reports r ON r.id = c.found_id"
        "   WHERE r.user_id = :u AND c.status = 'pending')",
        {"u": uid}).fetchone()
    latest = db.execute(
        f"SELECT {PUBLIC_COLS} FROM reports WHERE status = 'open' "
        "ORDER BY created_at DESC, id DESC LIMIT 5").fetchall()
    popular = db.execute(
        "SELECT category, COUNT(*) AS n FROM reports WHERE status = 'open' "
        "GROUP BY category ORDER BY n DESC LIMIT 8").fetchall()
    my_lost = db.execute(
        f"SELECT {PUBLIC_COLS} FROM reports WHERE user_id = ? AND kind = 'lost' "
        "AND status = 'open' ORDER BY created_at DESC LIMIT 3", (uid,)).fetchall()
    best = []
    for r in my_lost:
        m = _matches_for(dict(r), limit=1)
        best.append((dict(r), m[0] if m else None))
    return render_template("home.html", stats=stats, latest=latest,
                           popular=popular, best=best)


# --------------------------------------------------------------------------
# Browse / search
# --------------------------------------------------------------------------

@bp.route("/reports")
def browse():
    q = request.args.get("q", "").strip()
    kind = request.args.get("kind", "")
    category = request.args.get("category", "")
    status = request.args.get("status", "open")
    sql = f"SELECT {PUBLIC_COLS} FROM reports WHERE 1=1"
    params = []
    if kind in ("lost", "found"):
        sql += " AND kind = ?"
        params.append(kind)
    if category in vocab.CATEGORY_LABELS:
        sql += " AND category = ?"
        params.append(category)
    if status in STATUSES:
        sql += " AND status = ?"
        params.append(status)
    for term in q.split()[:8]:
        like = f"%{term}%"
        sql += (" AND (title LIKE ? OR description LIKE ? OR color LIKE ?"
                " OR place LIKE ?)")
        params += [like] * 4
    sql += " ORDER BY created_at DESC, id DESC LIMIT 200"
    reports = get_db().execute(sql, params).fetchall()
    return render_template("browse.html", reports=reports, q=q, kind=kind,
                           category=category, status=status)


@bp.route("/my/reports")
def my_reports():
    rows = get_db().execute(
        f"SELECT {PUBLIC_COLS}, (SELECT COUNT(*) FROM claims c WHERE "
        "c.found_id = reports.id AND c.status = 'pending') AS pending "
        "FROM reports WHERE user_id = ? ORDER BY created_at DESC, id DESC",
        (g.user["id"],)).fetchall()
    return render_template("my_reports.html", reports=rows)


@bp.route("/my/claims")
def my_claims():
    rows = get_db().execute(
        "SELECT c.id, c.status, c.created_at, r.id AS found_id, r.title "
        "FROM claims c JOIN reports r ON r.id = c.found_id "
        "WHERE c.claimant_id = ? ORDER BY c.created_at DESC, c.id DESC",
        (g.user["id"],)).fetchall()
    return render_template("my_claims.html", claims=rows)


# --------------------------------------------------------------------------
# Create
# --------------------------------------------------------------------------

def _save_photo(file):
    if not file or not file.filename:
        return None
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_PHOTO_EXT:
        raise ValueError(_("Photo must be a JPG, PNG, GIF or WEBP image."))
    name = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], name))
    return name


@bp.route("/new/<kind>", methods=["GET", "POST"])
def new_report(kind):
    if kind not in ("lost", "found"):
        abort(404)
    form = request.form
    if request.method == "POST":
        errors = []
        title = form.get("title", "").strip()
        category = form.get("category", "")
        contact = form.get("contact", "").strip()
        if not title:
            errors.append(_("Please give the item a short title."))
        if category not in vocab.CATEGORY_LABELS:
            errors.append(_("Please choose a category."))
        if not contact:
            errors.append(_("Contact details are required (they stay private)."))
        photo = None
        if not errors:
            try:
                photo = _save_photo(request.files.get("photo"))
            except ValueError as e:
                errors.append(str(e))
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("new.html", kind=kind, form=form), 400

        hidden = form.get("hidden_detail", "").strip() if kind == "found" else None
        cur = get_db().execute(
            "INSERT INTO reports (user_id, kind, title, category, description,"
            " color, place, event_time, photo, contact, hidden_detail,"
            " manage_token) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (g.user["id"], kind, title[:120], category,
             form.get("description", "").strip()[:2000],
             form.get("color", "").strip()[:60], form.get("place", "").strip()[:120],
             form.get("event_time") or None, photo, contact[:200],
             hidden[:500] if hidden else None, secrets.token_urlsafe(24)))
        get_db().commit()
        flash(_("Report posted. Matching reports are listed below."), "success")
        return redirect(url_for("main.report", report_id=cur.lastrowid))
    return render_template("new.html", kind=kind,
                           form={"contact": g.user["contact"]})


# --------------------------------------------------------------------------
# Detail page + matches
# --------------------------------------------------------------------------

@bp.route("/report/<int:report_id>")
def report(report_id):
    r = _public_report(report_id)
    own = r["user_id"] == g.user["id"]
    my_claim = None
    if r["kind"] == "found" and not own:
        my_claim = get_db().execute(
            "SELECT id, status FROM claims WHERE found_id = ? AND claimant_id = ?"
            " ORDER BY id DESC LIMIT 1", (report_id, g.user["id"])).fetchone()
    return render_template("report.html", r=r, own=own, my_claim=my_claim,
                           matches=_matches_for(r))


@bp.route("/uploads/<path:name>")
def uploaded_photo(name):
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], name)


# --------------------------------------------------------------------------
# Owner management
# --------------------------------------------------------------------------

@bp.route("/report/<int:report_id>/manage", methods=["GET", "POST"])
def manage(report_id):
    r = _own_report(report_id)
    own = r["user_id"] == g.user["id"]
    db = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "status" and request.form.get("status") in STATUSES:
            db.execute("UPDATE reports SET status = ? WHERE id = ?",
                       (request.form["status"], report_id))
            flash(_("Status updated."), "success")
        elif action in ("approve", "reject") and r["kind"] == "found" and own:
            # Only the finder decides who the owner is, not an admin.
            claim_id = request.form.get("claim_id", type=int)
            new = "approved" if action == "approve" else "rejected"
            cur = db.execute(
                "UPDATE claims SET status = ? WHERE id = ? AND found_id = ? "
                "AND status = 'pending'", (new, claim_id, report_id))
            if cur.rowcount:
                if new == "approved" and r["status"] == "open":
                    db.execute("UPDATE reports SET status = 'claimed' "
                               "WHERE id = ?", (report_id,))
                flash(_("Claim approved.") if new == "approved" else _("Claim rejected."), "success")
        db.commit()
        return redirect(url_for("main.manage", report_id=report_id))

    claims = []
    if r["kind"] == "found":
        claims = [dict(c) for c in db.execute(
            "SELECT c.*, u.name AS claimant_name, u.student_number "
            "FROM claims c LEFT JOIN users u ON u.id = c.claimant_id "
            "WHERE c.found_id = ? ORDER BY c.created_at DESC", (report_id,))]
    return render_template("manage.html", r=r, claims=claims, own=own,
                           matches=_matches_for(r))


# --------------------------------------------------------------------------
# Claims: owner answers the hidden question; finder approves
# --------------------------------------------------------------------------

@bp.route("/report/<int:report_id>/claim", methods=["GET", "POST"])
def claim(report_id):
    r = _public_report(report_id)
    if r["kind"] != "found" or r["user_id"] == g.user["id"]:
        abort(404)
    db = get_db()
    has_question = db.execute(
        "SELECT hidden_detail IS NOT NULL AND hidden_detail != '' "
        "FROM reports WHERE id = ?", (report_id,)).fetchone()[0]
    if r["status"] != "open":
        flash(_("This item is no longer open for claims."), "error")
        return redirect(url_for("main.report", report_id=report_id))
    if request.method == "POST":
        answer = request.form.get("answer", "").strip()
        contact = request.form.get("contact", "").strip()
        lost_id = request.form.get("lost_id", type=int)
        if lost_id and not db.execute(
                "SELECT 1 FROM reports WHERE id = ? AND kind = 'lost' AND user_id = ?",
                (lost_id, g.user["id"])).fetchone():
            lost_id = None
        if not answer or not contact:
            flash(_("Please describe the item and leave a contact."), "error")
            return render_template("claim.html", r=r, form=request.form,
                                   has_question=has_question), 400
        if db.execute("SELECT 1 FROM claims WHERE found_id = ? AND claimant_id = ?"
                      " AND status = 'pending'", (report_id, g.user["id"])).fetchone():
            flash(_("You already have a pending claim for this item."), "error")
            return redirect(url_for("main.report", report_id=report_id))
        cur = db.execute(
            "INSERT INTO claims (found_id, lost_id, claimant_id, answer, contact,"
            " claim_token) VALUES (?,?,?,?,?,?)",
            (report_id, lost_id, g.user["id"], answer[:2000], contact[:200],
             secrets.token_urlsafe(24)))
        db.commit()
        flash(_("Claim sent. The finder will review your answer."), "success")
        return redirect(url_for("main.claim_status", claim_id=cur.lastrowid))
    return render_template("claim.html", r=r, has_question=has_question,
                           form={"contact": g.user["contact"],
                                 "lost_id": request.args.get("lost_id", "")})


@bp.route("/claim/<int:claim_id>")
def claim_status(claim_id):
    row = get_db().execute("SELECT * FROM claims WHERE id = ? AND claimant_id = ?",
                           (claim_id, g.user["id"])).fetchone()
    if row is None:
        abort(404)
    c = dict(row)
    r = _public_report(c["found_id"])
    finder_contact = None
    if c["status"] == "approved":
        finder_contact = get_db().execute(
            "SELECT contact FROM reports WHERE id = ?",
            (c["found_id"],)).fetchone()[0]
    return render_template("claim_status.html", c=c, r=r,
                           finder_contact=finder_contact)
