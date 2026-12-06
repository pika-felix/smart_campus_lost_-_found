"""Admin role: a campus-office account that moderates every report.

Admins can change any report's status, delete spam, open any report's
Manage page (to resolve disputes), and give or remove the admin role.
They cannot approve claims on a finder's behalf: deciding who the owner is
stays with the person holding the item.

Make the first admin from the command line:
    flask --app lostfound make-admin <student_number>
"""
import functools
import os

from flask import (Blueprint, abort, current_app, flash, g, redirect,
                   render_template, request, url_for)

from . import vocab
from .db import get_db
from .KTran import _, word

bp = Blueprint("admin", __name__, url_prefix="/admin")
STATUSES = ["open", "claimed", "returned"]


def admin_required(view):
    @functools.wraps(view)
    def wrapped(*a, **kw):
        if not g.user or not g.user["is_admin"]:
            abort(404)  # don't advertise that an admin area exists
        return view(*a, **kw)
    return wrapped


@bp.route("/", methods=["GET", "POST"])
@admin_required
def dashboard():
    db = get_db()
    if request.method == "POST":
        rid = request.form.get("report_id", type=int)
        action = request.form.get("action")
        row = db.execute("SELECT id, photo FROM reports WHERE id = ?", (rid,)).fetchone()
        if row is None:
            abort(404)
        if action == "delete":
            db.execute("DELETE FROM reports WHERE id = ?", (rid,))
            if row["photo"]:
                try:
                    os.remove(os.path.join(current_app.config["UPLOAD_FOLDER"], row["photo"]))
                except OSError:
                    pass
            flash(_("Report deleted."), "success")
        elif action == "status" and request.form.get("status") in STATUSES:
            db.execute("UPDATE reports SET status = ? WHERE id = ?",
                       (request.form["status"], rid))
            flash(_("Report #{id} status set to {status}.", id=rid,
                    status=word(request.form["status"])), "success")
        db.commit()
        return redirect(request.full_path if request.args else url_for("admin.dashboard"))

    q = request.args.get("q", "").strip()
    kind = request.args.get("kind", "")
    status = request.args.get("status", "")
    sql = ("SELECT r.id, r.kind, r.title, r.category, r.status, r.created_at, "
           "u.name AS owner_name, u.student_number AS owner_sn, "
           "(SELECT COUNT(*) FROM claims c WHERE c.found_id = r.id AND c.status='pending') AS pending "
           "FROM reports r LEFT JOIN users u ON u.id = r.user_id WHERE 1=1")
    params = []
    if kind in ("lost", "found"):
        sql += " AND r.kind = ?"
        params.append(kind)
    if status in STATUSES:
        sql += " AND r.status = ?"
        params.append(status)
    for term in q.split()[:8]:
        sql += " AND (r.title LIKE ? OR r.description LIKE ? OR u.student_number LIKE ?)"
        params += [f"%{term}%"] * 3
    sql += " ORDER BY r.created_at DESC, r.id DESC LIMIT 300"
    reports = db.execute(sql, params).fetchall()
    stats = db.execute(
        "SELECT (SELECT COUNT(*) FROM users),"
        " (SELECT COUNT(*) FROM reports WHERE status = 'open'),"
        " (SELECT COUNT(*) FROM claims WHERE status = 'pending'),"
        " (SELECT COUNT(*) FROM reports WHERE status = 'returned')").fetchone()
    return render_template("admin.html", reports=reports, stats=stats, q=q,
                           kind=kind, status=status, STATUSES=STATUSES)


@bp.route("/users", methods=["GET", "POST"])
@admin_required
def users():
    db = get_db()
    if request.method == "POST":
        uid = request.form.get("user_id", type=int)
        make = request.form.get("action") == "grant"
        user = db.execute("SELECT id, name FROM users WHERE id = ?", (uid,)).fetchone()
        if user is None:
            abort(404)
        if uid == g.user["id"] and not make:
            flash(_("You can't remove your own admin role."), "error")
        else:
            db.execute("UPDATE users SET is_admin = ? WHERE id = ?", (int(make), uid))
            db.commit()
            msg = "{name} is now an admin." if make else "{name} is no longer an admin."
            flash(_(msg, name=user["name"]), "success")
        return redirect(url_for("admin.users"))
    rows = db.execute(
        "SELECT u.id, u.student_number, u.name, u.department, u.is_admin, u.created_at,"
        " (SELECT COUNT(*) FROM reports r WHERE r.user_id = u.id) AS n_reports "
        "FROM users u ORDER BY u.is_admin DESC, u.created_at DESC").fetchall()
    return render_template("admin_users.html", users=rows)
