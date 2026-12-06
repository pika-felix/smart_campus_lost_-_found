"""Accounts: register / login with student number + password, CSRF.

Passwords are this app's own, hashed with werkzeug (scrypt/pbkdf2). Users
should NOT reuse their university portal password here.
"""

import functools
import hmac
import re
import secrets
import time

from flask import (Blueprint, abort, current_app, flash, g, redirect,
                   render_template, request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db
from .KTran import _

bp = Blueprint("auth", __name__)

STUDENT_NO_RE = re.compile(r"^\d{6,12}$")
MIN_PASSWORD = 8
PUBLIC_ENDPOINTS = {"auth.login", "auth.register", "static", "ktran.set_lang"}

# Simple in-memory brute-force brake: 5 failures per student number locks
# login for 5 minutes. Good enough for one process; use Flask-Limiter or a
# DB table if you deploy with several workers.
_FAILS: dict[str, list[float]] = {}
MAX_FAILS, LOCK_SECONDS = 5, 300


def _locked(student_no):
    now = time.time()
    recent = [t for t in _FAILS.get(student_no, []) if now - t < LOCK_SECONDS]
    _FAILS[student_no] = recent
    return len(recent) >= MAX_FAILS


# --------------------------------------------------------------------------
# Session user + login gate + CSRF
# --------------------------------------------------------------------------

@bp.before_app_request
def load_user_and_guard():
    uid = session.get("user_id")
    g.user = None
    if uid is not None:
        row = get_db().execute(
            "SELECT id, student_number, name, department, contact, is_admin FROM users "
            "WHERE id = ?", (uid,)).fetchone()
        g.user = dict(row) if row else None
        if g.user is None:
            session.clear()

    if request.method == "POST" and current_app.config.get("CSRF_ENABLED", True):
        sent = request.form.get("csrf_token", "")
        if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
            abort(400, "Form expired. Go back, reload the page and try again.")

    if g.user is None and request.endpoint not in PUBLIC_ENDPOINTS:
        if request.endpoint is None:
            return None  # 404 handling
        return redirect(url_for("auth.login", next=request.full_path))
    return None


@bp.app_context_processor
def inject_csrf():
    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]
    return {"csrf_token": csrf_token}


def login_required(view):
    @functools.wraps(view)
    def wrapped(*a, **kw):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*a, **kw)
    return wrapped


def _safe_next(target):
    # Only allow local paths, never "//evil.com" or "https://...".
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("main.home")


def _start_session(user_id, remember):
    session.clear()  # new session id contents after login
    session["user_id"] = user_id
    session.permanent = bool(remember)


# --------------------------------------------------------------------------
# Views
# --------------------------------------------------------------------------

@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("main.home"))
    student_no = request.form.get("student_number", "").strip()
    if request.method == "POST":
        password = request.form.get("password", "")
        if _locked(student_no):
            flash(_("Too many failed attempts. Try again in a few minutes."), "error")
            return render_template("login.html", student_no=student_no), 429
        row = get_db().execute(
            "SELECT id, password_hash FROM users WHERE student_number = ?",
            (student_no,)).fetchone()
        if row and check_password_hash(row["password_hash"], password):
            _FAILS.pop(student_no, None)
            _start_session(row["id"], request.form.get("remember"))
            return redirect(_safe_next(request.args.get("next")))
        _FAILS.setdefault(student_no, []).append(time.time())
        flash(_("Student number or password is incorrect."), "error")
        return render_template("login.html", student_no=student_no), 401
    return render_template("login.html", student_no=student_no)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("main.home"))
    form = request.form
    if request.method == "POST":
        student_no = form.get("student_number", "").strip()
        name = form.get("name", "").strip()
        password = form.get("password", "")
        errors = []
        if not STUDENT_NO_RE.match(student_no):
            errors.append(_("Student number must be 6–12 digits."))
        if not name:
            errors.append(_("Please enter your name."))
        if len(password) < MIN_PASSWORD:
            errors.append(_("Password must be at least {n} characters.", n=MIN_PASSWORD))
        if password != form.get("password2", ""):
            errors.append(_("Passwords don't match."))
        db = get_db()
        if not errors and db.execute("SELECT 1 FROM users WHERE student_number = ?",
                                     (student_no,)).fetchone():
            errors.append(_("An account with this student number already exists."))
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("register.html", form=form), 400
        cur = db.execute(
            "INSERT INTO users (student_number, name, department, contact, "
            "password_hash) VALUES (?,?,?,?,?)",
            (student_no, name[:60], form.get("department", "").strip()[:80],
             form.get("contact", "").strip()[:200],
             generate_password_hash(password)))
        db.commit()
        _start_session(cur.lastrowid, False)
        flash(_("Welcome! Your account is ready."), "success")
        return redirect(url_for("main.home"))
    return render_template("register.html", form={})


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
