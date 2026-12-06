"""Korean / English UI switch.

Templates call ``_('English text')``; when the visitor picked Korean the
text is looked up in ``KO`` below. Missing entries fall back to English, so
a forgotten translation never breaks a page.

The choice is stored in a ``lang`` cookie (survives login/logout). With no
cookie, a browser that prefers Korean gets Korean.
"""
import re

from flask import Blueprint, redirect, request, url_for
from flask import g as _g

from . import vocab

bp = Blueprint("ktran", __name__)
LANGS = ("en", "ko")


def get_lang() -> str:
    if "lang" in _g:
        return _g.lang
    lang = request.cookies.get("lang")
    if lang not in LANGS:
        best = request.accept_languages.best_match(["en", "ko"])
        lang = "ko" if best == "ko" else "en"
    _g.lang = lang
    return lang


def _(text: str, **kw) -> str:
    out = KO.get(text, text) if get_lang() == "ko" else text
    return out.format(**kw) if kw else out


def cat_label(key: str) -> str:
    if get_lang() == "ko":
        return vocab.CATEGORY_LABELS_KO.get(key, key)
    return vocab.CATEGORY_LABELS.get(key, key)


def word(value: str) -> str:
    """Translate a status / kind keyword (open, claimed, lost, ...)."""
    return KO_WORDS.get(value, value) if get_lang() == "ko" else value


# Match reasons are produced in English by matching.py (so the evaluation
# and tests stay language-neutral) and translated here for display.
_REASONS = [
    (r"same category \((.+)\)", lambda m: f"같은 카테고리 ({_ko_cat(m[1])})"),
    (r"related category", lambda m: "비슷한 카테고리"),
    (r"different category", lambda m: "다른 카테고리"),
    (r"similar description \((.+)\)", lambda m: f"설명이 비슷함 ({m[1]})"),
    (r"similar wording", lambda m: "표현이 비슷함"),
    (r"same color \((.+)\)", lambda m: f"같은 색상 ({m[1]})"),
    (r"similar color \((.+)\)", lambda m: f"비슷한 색상 ({m[1]})"),
    (r"both dark colors", lambda m: "둘 다 어두운 색"),
    (r"different color", lambda m: "다른 색상"),
    (r"found at the same place \((.+)\)", lambda m: f"같은 장소에서 습득 ({m[1]})"),
    (r"found nearby \((.+), same area of campus\)", lambda m: f"가까운 곳에서 습득 ({m[1]}, 같은 구역)"),
    (r"found near (.+)", lambda m: f"{m[1]} 근처에서 습득"),
    (r"found in a different part of campus", lambda m: "캠퍼스 다른 구역에서 습득"),
    (r"found before it was reported lost", lambda m: "분실 시각보다 먼저 습득됨"),
    (r"found around the time it was lost", lambda m: "분실 시각 무렵에 습득"),
    (r"found within an hour after the loss", lambda m: "분실 후 1시간 이내 습득"),
    (r"found (\d+) h after the loss", lambda m: f"분실 {m[1]}시간 후 습득"),
    (r"found (\d+) days after the loss", lambda m: f"분실 {m[1]}일 후 습득"),
    (r"not compared: (.+)", lambda m: "비교하지 않음: " + ", ".join(
        KO_WORDS.get(x.strip(), x.strip()) for x in m[1].split(","))),
    (r"not enough information to compare", lambda m: "비교할 정보가 부족함"),
]
_REASONS = [(re.compile(f"^{p}$"), f) for p, f in _REASONS]
_EN_TO_KEY = {v: k for k, v in vocab.CATEGORY_LABELS.items()}


def _ko_cat(label):
    key = _EN_TO_KEY.get(label)
    return vocab.CATEGORY_LABELS_KO.get(key, label)


@bp.app_template_filter("reason")
def reason(text: str) -> str:
    if get_lang() != "ko":
        return text
    for pat, fn in _REASONS:
        m = pat.match(text)
        if m:
            return fn(m)
    return text


@bp.app_context_processor
def inject():
    return {"_": _, "lang": get_lang(), "cat_label": cat_label, "word": word,
            "reason": reason}


@bp.route("/lang/<code>")
def set_lang(code):
    target = request.args.get("next") or url_for("main.home")
    if not target.startswith("/") or target.startswith("//"):
        target = url_for("main.home")
    resp = redirect(target)
    if code in LANGS:
        resp.set_cookie("lang", code, max_age=365 * 24 * 3600, samesite="Lax")
    return resp


KO_WORDS = {
    "open": "진행 중", "claimed": "주인 확인됨", "returned": "반환 완료",
    "lost": "분실", "found": "습득",
    "pending": "검토 중", "approved": "승인됨", "rejected": "거절됨",
    "category": "카테고리", "description": "설명", "color": "색상",
    "place": "장소", "time": "시간",
}

KO = {
    # --- layout / navigation
    "Home": "홈",
    "Menu": "메뉴",
    "My page": "마이페이지",
    "Browse reports": "전체 신고 보기",
    "Report lost item": "분실물 신고",
    "Report found item": "습득물 신고",
    "My reports": "내 신고",
    "My claims": "내 소유권 요청",
    "Admin": "관리자",
    "Log out": "로그아웃",
    "open-source student project · contact details are shared only after a finder approves a claim":
        "오픈소스 학생 프로젝트 · 연락처는 습득자가 소유권 요청을 승인한 뒤에만 공유됩니다",
    "Language": "언어",
    # --- login / register
    "Login": "로그인",
    "Sign up": "회원가입",
    "Student number": "학번",
    "Password": "비밀번호",
    "Remember me": "로그인 상태 유지",
    "ID: your student number": "아이디: 학번",
    "Password: the password you chose for this service when you signed up. It is separate from the university portal, so please don't reuse your portal password.":
        "비밀번호: 이 서비스에 가입할 때 만든 비밀번호입니다. 학교 포털과는 별개이니 포털 비밀번호를 다시 쓰지 마세요.",
    "No account yet?": "아직 계정이 없나요?",
    "Create one": "회원가입",
    "Student number*": "학번*",
    "Name*": "이름*",
    "Department (optional)": "학과 (선택)",
    "Contact email or chat ID (optional, private)": "연락용 이메일 또는 메신저 ID (선택, 비공개)",
    "New password (8+ characters)*": "새 비밀번호 (8자 이상)*",
    "Confirm password*": "비밀번호 확인*",
    "Create account": "계정 만들기",
    "Choose a new password just for this site, not your portal password.":
        "포털 비밀번호가 아닌, 이 사이트 전용 비밀번호를 새로 정하세요.",
    "Already registered?": "이미 가입했나요?",
    "Log in": "로그인",
    # --- auth messages
    "Too many failed attempts. Try again in a few minutes.": "로그인 시도가 너무 많습니다. 몇 분 뒤 다시 시도하세요.",
    "Student number or password is incorrect.": "학번 또는 비밀번호가 올바르지 않습니다.",
    "Student number must be 6–12 digits.": "학번은 6~12자리 숫자여야 합니다.",
    "Please enter your name.": "이름을 입력하세요.",
    "Password must be at least {n} characters.": "비밀번호는 {n}자 이상이어야 합니다.",
    "Passwords don't match.": "비밀번호가 일치하지 않습니다.",
    "An account with this student number already exists.": "이 학번으로 가입된 계정이 이미 있습니다.",
    "Welcome! Your account is ready.": "환영합니다! 계정이 만들어졌습니다.",
    # --- dashboard
    "Student": "학생",
    "Open lost": "분실 진행 중",
    "Open found": "습득 진행 중",
    "To review": "검토할 요청",
    "Report lost": "분실 신고",
    "Report found": "습득 신고",
    "Latest reports": "최근 신고",
    "See all": "전체 보기",
    "LOST": "분실",
    "FOUND": "습득",
    "No reports yet.": "아직 신고가 없습니다.",
    "Most reported": "많이 신고된 물건",
    "Possible matches for your lost items": "내 분실물과 일치할 수 있는 습득물",
    "Your report": "내 신고",
    "No likely match yet — we'll keep checking new found reports.":
        "아직 일치하는 습득물이 없습니다. 새 습득 신고가 올라오면 계속 비교합니다.",
    # --- browse
    "Search title, description, color, place": "제목, 설명, 색상, 장소 검색",
    "Lost & found": "분실 · 습득 전체",
    "Lost": "분실",
    "Found": "습득",
    "All categories": "모든 카테고리",
    "Any status": "모든 상태",
    "Search": "검색",
    "{n} reports": "신고 {n}건",
    "{n} report": "신고 {n}건",
    # --- detail
    "Category": "카테고리",
    "Description": "설명",
    "Color": "색상",
    "Place": "장소",
    "Lost at": "분실 시각",
    "Found at": "습득 시각",
    "Posted": "등록일",
    "Photo of {title}": "{title} 사진",
    "Manage this report": "이 신고 관리",
    "Your claim: {status}": "내 요청: {status}",
    "This is mine — claim it": "제 물건이에요 — 소유권 요청",
    "Found items that may be yours": "내 물건일 수 있는 습득물",
    "Lost reports that may match": "일치할 수 있는 분실 신고",
    "No likely matches yet. New reports are compared automatically, so check back later.":
        "아직 일치하는 신고가 없습니다. 새 신고는 자동으로 비교되니 나중에 다시 확인하세요.",
    "place unknown": "장소 모름",
    # --- new report
    "Report a lost item": "분실물 신고하기",
    "Report a found item": "습득물 신고하기",
    "Fill in what you know. Missing fields are skipped when matching, not counted against you.":
        "아는 만큼만 적어 주세요. 비어 있는 항목은 비교에서 빠질 뿐, 불리하게 계산되지 않습니다.",
    "Title*": "제목*",
    "e.g. Black leather wallet": "예: 검은 가죽 지갑",
    "Category*": "카테고리*",
    "Choose…": "선택…",
    "Brand, size, stickers, anything distinctive": "브랜드, 크기, 스티커 등 눈에 띄는 특징",
    " (but keep one detail secret — see below)": " (단, 한 가지 특징은 아래 비공개 칸에 따로 적으세요)",
    "e.g. navy blue": "예: 남색",
    "e.g. Main library, 2nd floor": "예: 중앙도서관 2층",
    "When did you lose it? (best guess)": "언제 잃어버렸나요? (대략)",
    "When did you find it?": "언제 주웠나요?",
    "Photo (optional)": "사진 (선택)",
    "Hidden detail (never shown publicly)": "비공개 확인 정보 (공개되지 않음)",
    "Something only the owner would know, e.g. 'a library card for J. Tanaka inside' or 'cracked bottom-left corner'":
        "주인만 알 만한 특징. 예: '안에 김OO 도서관 카드가 있음', '왼쪽 아래 모서리가 깨짐'",
    "People claiming the item must describe this. You review their answer before your contact is shared.":
        "소유권을 요청하는 사람은 이 내용을 설명해야 합니다. 답변을 확인한 뒤에만 내 연락처가 공유됩니다.",
    "Your contact* (private)": "내 연락처* (비공개)",
    "email or chat handle": "이메일 또는 메신저 ID",
    "Only shared after you approve a claim.": "내가 소유권 요청을 승인한 뒤에만 공유됩니다.",
    "Only shared after a finder approves your claim.": "습득자가 내 요청을 승인한 뒤에만 공유됩니다.",
    "Post report": "신고 등록",
    "Main library": "중앙도서관", "Student union": "학생회관", "Cafeteria": "학생식당",
    "Lecture hall A": "A동 강의실", "Lecture hall B": "B동 강의실",
    "Engineering building": "공학관", "Science building": "과학관", "Gym": "체육관",
    "Sports field": "운동장", "Dormitory": "기숙사", "Bus stop": "버스정류장",
    "Parking lot": "주차장",
    # --- report messages
    "Please give the item a short title.": "물건 제목을 짧게 적어 주세요.",
    "Please choose a category.": "카테고리를 선택하세요.",
    "Contact details are required (they stay private).": "연락처를 입력하세요 (공개되지 않습니다).",
    "Photo must be a JPG, PNG, GIF or WEBP image.": "사진은 JPG, PNG, GIF, WEBP 파일만 올릴 수 있습니다.",
    "Report posted. Matching reports are listed below.": "신고가 등록되었습니다. 아래에 일치할 수 있는 신고가 있습니다.",
    # --- manage
    "Manage: {title}": "관리: {title}",
    "Only you can see this": "나만 볼 수 있는 정보",
    "Only you and admins can see this": "나와 관리자만 볼 수 있는 정보",
    "You are viewing this report as an admin.": "관리자 권한으로 이 신고를 보고 있습니다.",
    "Your contact": "내 연락처",
    "Contact": "연락처",
    "Hidden detail": "비공개 확인 정보",
    "(none set)": "(없음)",
    "Status": "상태",
    "Update": "변경",
    "Claims ({n})": "소유권 요청 ({n})",
    "No one has claimed this item yet.": "아직 소유권 요청이 없습니다.",
    "linked to": "연결된 신고:",
    "lost report #{id}": "분실 신고 #{id}",
    "Their answer:": "요청자의 답변:",
    "Your hidden detail:": "내 비공개 정보:",
    "Claimant": "요청자",
    "unknown": "알 수 없음",
    "contact": "연락처",
    "Approve & share contacts": "승인하고 연락처 공유",
    "Reject": "거절",
    "Status updated.": "상태가 변경되었습니다.",
    "Claim approved.": "요청을 승인했습니다.",
    "Claim rejected.": "요청을 거절했습니다.",
    # --- claim
    "Claim: {title}": "소유권 요청: {title}",
    "The finder recorded a hidden detail about this item that isn’t shown publicly. Describe something only the owner would know: what’s inside, a mark, a name, a sticker. The finder compares your answer and decides.":
        "습득자가 공개하지 않은 확인 정보를 적어 두었습니다. 주인만 알 만한 특징(안에 든 것, 흠집, 이름, 스티커 등)을 설명하세요. 습득자가 답변을 비교해 결정합니다.",
    "Describe your item in a way that proves it’s yours (contents, marks, names). The finder reviews it before anyone’s contact is shared.":
        "내 물건임을 증명할 수 있게 설명하세요(내용물, 흠집, 이름 등). 연락처가 공유되기 전에 습득자가 확인합니다.",
    "Your proof*": "증명 내용*",
    "Your contact* (shared with the finder only if approved)": "내 연락처* (승인된 경우에만 습득자에게 공유)",
    "Send claim": "요청 보내기",
    "This item is no longer open for claims.": "이 물건은 더 이상 소유권 요청을 받지 않습니다.",
    "Please describe the item and leave a contact.": "물건 설명과 연락처를 입력하세요.",
    "You already have a pending claim for this item.": "이 물건에 대해 검토 중인 요청이 이미 있습니다.",
    "Claim sent. The finder will review your answer.": "요청을 보냈습니다. 습득자가 답변을 검토합니다.",
    # --- claim status
    "Claim status": "요청 상태",
    "Your claim for": "소유권 요청:",
    "Waiting for the finder to review your answer.": "습득자가 답변을 검토하기를 기다리는 중입니다.",
    "Approved! Contact the finder:": "승인되었습니다! 습득자 연락처:",
    "The finder didn’t think this matched. If you believe it’s yours, try again with more specific details.":
        "습득자가 일치하지 않는다고 판단했습니다. 내 물건이 맞다면 더 구체적으로 다시 요청하세요.",
    "You wrote:": "내가 쓴 내용:",
    # --- my reports / claims
    "You haven't posted anything yet.": "아직 등록한 신고가 없습니다.",
    "Report a lost item": "분실물 신고하기",
    "or": "또는",
    "a found item": "습득물 신고하기",
    "Type": "구분",
    "Item": "물건",
    "Claims": "요청",
    "{n} pending": "검토 중 {n}건",
    "Manage": "관리",
    "You haven't claimed any found items.": "아직 소유권을 요청한 습득물이 없습니다.",
    "Sent": "보낸 날짜",
    # --- admin
    "Admin dashboard": "관리자 대시보드",
    "Users": "사용자",
    "Open reports": "진행 중 신고",
    "Pending claims": "검토 중 요청",
    "Returned": "반환 완료",
    "All reports": "모든 신고",
    "Reports": "신고",
    "Owner": "작성자",
    "Actions": "작업",
    "Delete": "삭제",
    "Delete this report permanently?": "이 신고를 영구 삭제할까요?",
    "Report deleted.": "신고를 삭제했습니다.",
    "Report #{id} status set to {status}.": "신고 #{id} 상태를 {status}(으)로 변경했습니다.",
    "Name": "이름",
    "Department": "학과",
    "Joined": "가입일",
    "Role": "권한",
    "admin": "관리자",
    "student": "학생",
    "Make admin": "관리자로 지정",
    "Remove admin": "관리자 해제",
    "You can't remove your own admin role.": "자신의 관리자 권한은 해제할 수 없습니다.",
    "{name} is now an admin.": "{name} 님을 관리자로 지정했습니다.",
    "{name} is no longer an admin.": "{name} 님의 관리자 권한을 해제했습니다.",
    "Search reports": "신고 검색",
    "Filter": "필터",
    "Admins can change any report's status and delete spam. Contact details stay hidden here; open a report's Manage page only when you need to resolve a dispute.":
        "관리자는 모든 신고의 상태를 바꾸고 스팸을 삭제할 수 있습니다. 이 화면에는 연락처가 표시되지 않으며, 분쟁 해결이 필요할 때만 신고의 관리 페이지를 여세요.",
    "No reports.": "신고가 없습니다.",
}
