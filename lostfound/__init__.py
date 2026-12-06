import os
import secrets
from datetime import timedelta

import click
from flask import Flask

from . import db


def _secret_key(instance_path):
    """Use $SECRET_KEY, else a random key kept in instance/secret_key."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = os.path.join(instance_path, "secret_key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
        os.chmod(path, 0o600)
    with open(path) as f:
        return f.read().strip()


PHOTO_TYPES = (".jpg", ".jpeg", ".png", ".webp")


def _pictures(app):
    """Find the banner and login pictures in lostfound/static/.

    - Banner slideshow: every photo in static/slides/, in file-name order
      (e.g. 1.jpg, 2.jpg, 3.jpg). Falls back to static/hero.jpg, then the
      built-in hero.svg drawing.
    - Login page: static/login.jpg (or .png/.webp). Falls back to the
      first banner picture.
    """
    static = os.path.join(app.root_path, "static")
    slides_dir = os.path.join(static, "slides")
    slides = []
    if os.path.isdir(slides_dir):
        slides = ["slides/" + f for f in sorted(os.listdir(slides_dir))
                  if f.lower().endswith(PHOTO_TYPES) and not f.startswith(".")][:6]
    if not slides:
        slides = [next((f"hero{e}" for e in PHOTO_TYPES
                        if os.path.exists(os.path.join(static, f"hero{e}"))), "hero.svg")]
    login = next((f"login{e}" for e in PHOTO_TYPES
                  if os.path.exists(os.path.join(static, f"login{e}"))), slides[0])
    return {"HERO_SLIDES": slides, "HERO_IMAGE": slides[0], "LOGIN_IMAGE": login}


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.update(
        SECRET_KEY=_secret_key(app.instance_path),
        DATABASE=os.path.join(app.instance_path, "lostfound.sqlite"),
        UPLOAD_FOLDER=os.path.join(app.instance_path, "uploads"),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5 MB photos
        MIN_MATCH_SCORE=20,
        SITE_NAME="Campus Lost & Found",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(days=14),  # "Remember me"
        CSRF_ENABLED=True,
        # Built-in admin account, created on first start if missing.
        # Change the password before putting the site online: set the
        # ADMIN_PASSWORD environment variable, or log in and run
        # `flask --app lostfound set-password admin`.
        ADMIN_USERNAME="admin",
        ADMIN_PASSWORD=os.environ.get("ADMIN_PASSWORD", "admin1#"),
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    app.teardown_appcontext(db.close_db)
    with app.app_context():
        db.init_db()
        db.ensure_admin(app.config["ADMIN_USERNAME"], app.config["ADMIN_PASSWORD"])

    from . import KTran, admin, auth, routes
    app.register_blueprint(KTran.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(routes.bp)
    app.register_blueprint(admin.bp)

    @app.context_processor
    def site():
        return {"SITE_NAME": app.config["SITE_NAME"], **_pictures(app)}

    @app.cli.command("make-admin")
    @click.argument("student_number")
    @click.option("--remove", is_flag=True, help="Take the admin role away.")
    def make_admin_command(student_number, remove):
        """Give (or with --remove, take away) the admin role."""
        cur = db.get_db().execute("UPDATE users SET is_admin = ? WHERE student_number = ?",
                                  (0 if remove else 1, student_number))
        db.get_db().commit()
        if not cur.rowcount:
            raise click.ClickException(f"No account with student number {student_number}.")
        print(f"{student_number} is {'no longer' if remove else 'now'} an admin.")

    @app.cli.command("set-password")
    @click.argument("username")
    @click.password_option()
    def set_password_command(username, password):
        """Change an account's password (e.g. the built-in admin)."""
        from werkzeug.security import generate_password_hash
        cur = db.get_db().execute("UPDATE users SET password_hash = ? WHERE student_number = ?",
                                  (generate_password_hash(password), username))
        db.get_db().commit()
        if not cur.rowcount:
            raise click.ClickException(f"No account named {username}.")
        print(f"Password changed for {username}.")

    @app.cli.command("seed")
    def seed_command():
        """Load demo reports and a demo account."""
        from .seed import seed
        n, user = seed()
        print(f"Inserted {n} demo reports.")
        print(f"Demo login: student number {user[0]} / password {user[1]}")
        print(f"Admin: {app.config['ADMIN_USERNAME']} / {app.config['ADMIN_PASSWORD']}")

    return app
