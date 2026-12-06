import io
import re

import pytest

from lostfound import create_app


@pytest.fixture
def app(tmp_path):
    (tmp_path / "up").mkdir()
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "t.sqlite"),
                       "UPLOAD_FOLDER": str(tmp_path / "up"), "CSRF_ENABLED": False,
                       "SECRET_KEY": "test"})


def register(client, sn, name="Student", password="password123", contact=None):
    return client.post("/register", data={
        "student_number": sn, "name": name, "password": password,
        "password2": password, "contact": contact or f"{sn}@example.edu"})


@pytest.fixture
def owner(app):
    c = app.test_client()
    register(c, "20240001", "Owner")
    return c


@pytest.fixture
def finder(app):
    c = app.test_client()
    register(c, "20240002", "Finder")
    return c


def post(client, kind, **fields):
    data = {"title": "Black wallet", "category": "wallet", "description": "black wallet",
            "color": "black", "place": "library", "event_time": "2026-10-05T14:00",
            "contact": f"{kind}-person@example.edu"}
    data.update(fields)
    resp = client.post(f"/new/{kind}", data=data)
    assert resp.status_code == 302, resp.get_data(as_text=True)
    return int(re.search(r"/report/(\d+)", resp.headers["Location"]).group(1))


# ---------------- auth ----------------

def test_pages_require_login(app):
    c = app.test_client()
    for path in ("/", "/reports", "/new/lost", "/my/reports"):
        resp = c.get(path)
        assert resp.status_code == 302 and "/login" in resp.headers["Location"]
    assert c.get("/login").status_code == 200


def test_register_login_logout(app):
    c = app.test_client()
    assert register(c, "20240009", "Mina").status_code == 302
    assert "Mina(20240009)" in c.get("/").get_data(as_text=True)
    c.post("/logout")
    assert c.get("/").status_code == 302
    bad = c.post("/login", data={"student_number": "20240009", "password": "nope"})
    assert bad.status_code == 401
    ok = c.post("/login", data={"student_number": "20240009", "password": "password123"})
    assert ok.status_code == 302


def test_register_validation_and_duplicates(app):
    c = app.test_client()
    assert register(c, "abc").status_code == 400
    assert register(c, "20240003", password="short").status_code == 400
    register(c, "20240003")
    c.post("/logout")
    assert register(c, "20240003").status_code == 400


def test_password_is_hashed(app):
    register(app.test_client(), "20240004", password="s3cret-pass")
    import sqlite3
    row = sqlite3.connect(app.config["DATABASE"]).execute(
        "SELECT password_hash FROM users").fetchone()
    assert "s3cret-pass" not in row[0]


def test_login_lockout(app):
    c = app.test_client()
    register(c, "20240005")
    c.post("/logout")
    for _ in range(5):
        c.post("/login", data={"student_number": "20240005", "password": "wrong"})
    resp = c.post("/login", data={"student_number": "20240005", "password": "password123"})
    assert resp.status_code == 429


def test_open_redirect_blocked(app):
    c = app.test_client()
    register(c, "20240006")
    c.post("/logout")
    resp = c.post("/login?next=//evil.example", data={
        "student_number": "20240006", "password": "password123"})
    assert resp.headers["Location"] == "/"


def test_csrf_rejects_forged_post(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "c.sqlite"),
                      "UPLOAD_FOLDER": str(tmp_path), "SECRET_KEY": "x"})
    c = app.test_client()
    assert c.post("/login", data={"student_number": "1", "password": "x"}).status_code == 400
    html = c.get("/login").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    resp = c.post("/login", data={"student_number": "1", "password": "x", "csrf_token": token})
    assert resp.status_code == 401  # passed CSRF, failed login


# ---------------- reports ----------------

def test_create_and_browse(owner):
    post(owner, "lost")
    html = owner.get("/reports").get_data(as_text=True)
    assert "Black wallet" in html
    assert "lost-person@example.edu" not in html


def test_validation(owner):
    resp = owner.post("/new/lost", data={"title": "", "category": "x", "contact": ""})
    assert resp.status_code == 400


def test_search_and_filter(owner):
    post(owner, "lost")
    post(owner, "found", title="Blue umbrella", category="other", description="umbrella",
         color="blue", hidden_detail="x")
    assert "Blue umbrella" not in owner.get("/reports?q=wallet").get_data(as_text=True)
    assert "Black wallet" not in owner.get("/reports?kind=found").get_data(as_text=True)
    assert "Blue umbrella" in owner.get("/reports?category=other").get_data(as_text=True)


def test_matches_shown_on_lost_report_and_dashboard(owner, finder):
    lost_id = post(owner, "lost")
    post(finder, "found", title="Dark card holder", description="dark leather card holder",
         color="dark", place="Main library", event_time="2026-10-05T16:00",
         hidden_detail="secret")
    html = owner.get(f"/report/{lost_id}").get_data(as_text=True)
    assert "Dark card holder" in html and "same category" in html
    assert "Dark card holder" in owner.get("/").get_data(as_text=True)


def test_only_owner_can_manage(owner, finder):
    rid = post(owner, "lost")
    assert finder.get(f"/report/{rid}/manage").status_code == 404
    assert finder.post(f"/report/{rid}/manage", data={"action": "status",
                       "status": "returned"}).status_code == 404
    owner.post(f"/report/{rid}/manage", data={"action": "status", "status": "returned"})
    assert "returned" in owner.get(f"/report/{rid}").get_data(as_text=True)


def test_hidden_detail_and_contacts_flow(owner, finder):
    fid = post(finder, "found", hidden_detail="library card for K. Mori inside")
    public = owner.get(f"/report/{fid}").get_data(as_text=True)
    assert "K. Mori" not in public and "found-person@example.edu" not in public

    resp = owner.post(f"/report/{fid}/claim", data={
        "answer": "there is a library card for K. Mori", "contact": "owner@example.edu"})
    claim_url = resp.headers["Location"]
    assert "found-person@example.edu" not in owner.get(claim_url).get_data(as_text=True)
    assert finder.get(claim_url).status_code == 404  # claim page is the claimant's

    manage = finder.get(f"/report/{fid}/manage").get_data(as_text=True)
    assert "library card for K. Mori" in manage
    assert "owner@example.edu" not in manage
    claim_id = re.search(r'name="claim_id" value="(\d+)"', manage).group(1)

    finder.post(f"/report/{fid}/manage", data={"action": "approve", "claim_id": claim_id})
    assert "found-person@example.edu" in owner.get(claim_url).get_data(as_text=True)
    assert "owner@example.edu" in finder.get(f"/report/{fid}/manage").get_data(as_text=True)
    assert "claimed" in owner.get(f"/report/{fid}").get_data(as_text=True)


def test_cannot_claim_own_item_or_double_claim(owner, finder):
    fid = post(finder, "found", hidden_detail="a")
    assert finder.get(f"/report/{fid}/claim").status_code == 404
    owner.post(f"/report/{fid}/claim", data={"answer": "a", "contact": "x"})
    resp = owner.post(f"/report/{fid}/claim", data={"answer": "a", "contact": "x"})
    assert "/report/" in resp.headers["Location"]
    assert owner.get("/my/claims").get_data(as_text=True).count(">pending<") == 1


def test_cannot_approve_other_reports_claim(owner, finder):
    f1 = post(finder, "found", hidden_detail="a")
    f2 = post(finder, "found", hidden_detail="b")
    owner.post(f"/report/{f2}/claim", data={"answer": "b", "contact": "x@example.edu"})
    finder.post(f"/report/{f1}/manage", data={"action": "approve", "claim_id": 1})
    assert "x@example.edu" not in finder.get(f"/report/{f2}/manage").get_data(as_text=True)


def test_bad_photo_rejected(owner):
    resp = owner.post("/new/lost", data={"title": "x", "category": "keys", "contact": "c",
                                         "photo": (io.BytesIO(b"x"), "evil.html")},
                      content_type="multipart/form-data")
    assert resp.status_code == 400


# ---------------- language switch ----------------

def test_language_switch_and_korean_pages(app, owner):
    assert "Browse reports" in owner.get("/").get_data(as_text=True)
    resp = owner.get("/lang/ko?next=/reports")
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/reports")
    html = owner.get("/reports").get_data(as_text=True)
    assert "전체 신고 보기" in html and 'lang="ko"' in html
    owner.get("/lang/en")
    assert "Browse reports" in owner.get("/").get_data(as_text=True)


def test_language_switch_works_before_login_and_rejects_open_redirect(app):
    c = app.test_client()
    resp = c.get("/lang/ko?next=//evil.example")
    assert "evil" not in resp.headers["Location"]
    assert "학번" in c.get("/login").get_data(as_text=True)


def test_browser_language_default(app):
    c = app.test_client()
    html = c.get("/login", headers={"Accept-Language": "ko-KR,ko;q=0.9"}).get_data(as_text=True)
    assert "로그인" in html


def test_match_reasons_are_translated(app, owner, finder):
    lost = post(owner, "lost", event_time="2026-10-05T14:00")
    post(finder, "found", event_time="2026-10-05T16:00")
    owner.get("/lang/ko")
    html = owner.get(f"/report/{lost}").get_data(as_text=True)
    assert "같은 카테고리" in html


# ---------------- admin ----------------

def make_admin(app, sn):
    from lostfound.db import get_db
    with app.app_context():
        get_db().execute("UPDATE users SET is_admin = 1 WHERE student_number = ?", (sn,))
        get_db().commit()


def test_admin_area_hidden_from_students(app, owner):
    assert owner.get("/admin/").status_code == 404
    assert owner.get("/admin/users").status_code == 404
    assert "/admin" not in owner.get("/").get_data(as_text=True)


def test_admin_can_moderate_any_report(app, owner, finder):
    rid = post(finder, "found")
    make_admin(app, "20240001")
    html = owner.get("/admin/").get_data(as_text=True)
    assert "Black wallet" in html and "found-person@example.edu" not in html  # no contacts in list
    owner.post("/admin/", data={"report_id": rid, "action": "status", "status": "returned"})
    assert "returned" in owner.get(f"/report/{rid}").get_data(as_text=True)
    # admin may open someone else's manage page, but can't approve claims for them
    assert owner.get(f"/report/{rid}/manage").status_code == 200
    owner.post("/admin/", data={"report_id": rid, "action": "delete"})
    assert owner.get(f"/report/{rid}").status_code == 404


def test_admin_cannot_approve_claims_for_finder(app, owner, finder):
    rid = post(finder, "found", hidden_detail="sticker")
    third = app.test_client()
    register(third, "20240003", "Claimer")
    third.post(f"/report/{rid}/claim", data={"answer": "has a sticker", "contact": "c@x.edu"})
    make_admin(app, "20240001")
    from lostfound.db import get_db
    with app.app_context():
        cid = get_db().execute("SELECT id FROM claims").fetchone()[0]
    owner.post(f"/report/{rid}/manage", data={"action": "approve", "claim_id": cid})
    with app.app_context():
        assert get_db().execute("SELECT status FROM claims").fetchone()[0] == "pending"


def test_admin_role_management(app, owner, finder):
    make_admin(app, "20240001")
    from lostfound.db import get_db
    with app.app_context():
        me = get_db().execute("SELECT id FROM users WHERE student_number='20240001'").fetchone()[0]
        other = get_db().execute("SELECT id FROM users WHERE student_number='20240002'").fetchone()[0]
    owner.post("/admin/users", data={"user_id": me, "action": "revoke"})   # can't demote self
    owner.post("/admin/users", data={"user_id": other, "action": "grant"})
    with app.app_context():
        roles = [get_db().execute("SELECT is_admin FROM users WHERE id=?", (i,)).fetchone()[0]
                 for i in (me, other)]
    assert roles == [1, 1]
    assert finder.get("/admin/").status_code == 200


def test_make_admin_cli(app):
    c = app.test_client()
    register(c, "20240077", "Office")
    result = app.test_cli_runner().invoke(args=["make-admin", "20240077"])
    assert "now an admin" in result.output
    assert c.get("/admin/").status_code == 200
    bad = app.test_cli_runner().invoke(args=["make-admin", "99999999"])
    assert bad.exit_code != 0


def test_builtin_admin_login(app):
    c = app.test_client()
    resp = c.post("/login", data={"student_number": "admin", "password": "admin1#"})
    assert resp.status_code == 302
    assert c.get("/admin/").status_code == 200
    bad = app.test_client().post("/login", data={"student_number": "admin", "password": "wrong"})
    assert bad.status_code != 302


def test_builtin_admin_password_not_reset_on_restart(app):
    from werkzeug.security import generate_password_hash
    from lostfound.db import ensure_admin, get_db
    with app.app_context():
        get_db().execute("UPDATE users SET password_hash=? WHERE student_number='admin'",
                         (generate_password_hash("a-new-strong-pass"),))
        get_db().commit()
        ensure_admin("admin", "admin1#")  # what happens on the next start
    c = app.test_client()
    assert c.post("/login", data={"student_number": "admin", "password": "admin1#"}).status_code != 302
    assert c.post("/login", data={"student_number": "admin",
                                  "password": "a-new-strong-pass"}).status_code == 302


def test_banner_and_login_pictures(tmp_path):
    from types import SimpleNamespace
    from lostfound import _pictures
    fake = SimpleNamespace(root_path=str(tmp_path))
    (tmp_path / "static").mkdir()
    assert _pictures(fake)["HERO_SLIDES"] == ["hero.svg"]         # nothing added yet
    (tmp_path / "static" / "slides").mkdir()
    for name in ("2.jpg", "1.jpg", "notes.txt", "3.png"):
        (tmp_path / "static" / "slides" / name).write_bytes(b"x")
    pics = _pictures(fake)
    assert pics["HERO_SLIDES"] == ["slides/1.jpg", "slides/2.jpg", "slides/3.png"]
    assert pics["LOGIN_IMAGE"] == "slides/1.jpg"                   # falls back to first slide
    (tmp_path / "static" / "login.webp").write_bytes(b"x")
    assert _pictures(fake)["LOGIN_IMAGE"] == "login.webp"


def test_pages_render_slideshow_markup(app, owner):
    html = owner.get("/").get_data(as_text=True)
    assert 'class="slide on"' in html

