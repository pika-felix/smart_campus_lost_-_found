"""Domain vocabulary used by the matcher.

Everything here is plain data so it is easy to extend for a specific campus:
add synonyms, colours or places without touching the scoring code.
"""

CATEGORIES = [
    ("electronics", "Electronics"),
    ("wallet", "Wallets & cards"),
    ("id", "ID / student card"),
    ("keys", "Keys"),
    ("bag", "Bags"),
    ("clothing", "Clothing"),
    ("books", "Books & stationery"),
    ("bottle", "Bottles & containers"),
    ("accessory", "Jewelry & accessories"),
    ("other", "Other"),
]
CATEGORY_LABELS = dict(CATEGORIES)
CATEGORY_LABELS_KO = {
    "electronics": "전자기기",
    "wallet": "지갑 · 카드",
    "id": "신분증 · 학생증",
    "keys": "열쇠",
    "bag": "가방",
    "clothing": "의류",
    "books": "책 · 문구",
    "bottle": "텀블러 · 물병",
    "accessory": "액세서리",
    "other": "기타",
}

# Pairs of categories people often confuse (a student card is often reported
# as a "wallet" item, a laptop sleeve as a "bag", ...). Score in [0, 1].
RELATED_CATEGORIES = {
    frozenset({"wallet", "id"}): 0.6,
    frozenset({"bag", "electronics"}): 0.3,
    frozenset({"bag", "clothing"}): 0.2,
    frozenset({"accessory", "clothing"}): 0.4,
    frozenset({"accessory", "electronics"}): 0.2,
    frozenset({"keys", "accessory"}): 0.3,
}

# Synonym groups: every phrase in a group maps to the same concept.
# Multi-word phrases are matched before single words.
SYNONYMS = {
    "wallet": ["wallet", "purse", "card holder", "cardholder", "card case",
               "billfold", "coin purse", "card wallet",
        "지갑", "카드지갑", "반지갑", "장지갑", "동전지갑", "카드홀더", "카드 케이스", "명함지갑"],
    "phone": ["phone", "smartphone", "iphone", "android", "mobile", "cellphone",
              "cell phone", "galaxy", "pixel",
        "휴대폰", "핸드폰", "휴대전화", "스마트폰", "폰", "아이폰", "갤럭시", "안드로이드"],
    "earbuds": ["earbuds", "earbud", "airpods", "airpod", "earphones",
                "earphone", "headphones", "headphone", "headset", "buds",
        "에어팟", "버즈", "갤럭시버즈", "이어폰", "무선이어폰", "블루투스이어폰", "헤드폰", "헤드셋"],
    "laptop": ["laptop", "notebook computer", "macbook", "chromebook",
               "thinkpad",
        "노트북", "랩탑", "맥북", "그램", "씽크패드"],
    "charger": ["charger", "charging cable", "cable", "power adapter",
                "adapter", "usb c", "lightning cable", "power bank",
                "powerbank", "battery pack",
        "충전기", "충전선", "충전 케이블", "케이블", "어댑터", "보조배터리", "배터리"],
    "tablet": ["tablet", "ipad",
        "태블릿", "아이패드", "갤럭시탭"],
    "calculator": ["calculator", "casio", "ti 84", "graphing calculator",
        "계산기", "공학용계산기", "카시오"],
    "watch": ["watch", "smartwatch", "apple watch", "wristwatch", "fitbit",
        "시계", "손목시계", "스마트워치", "애플워치", "갤럭시워치"],
    "keys": ["key", "keys", "keychain", "key ring", "keyring", "fob",
             "key fob", "lanyard",
        "열쇠", "키", "자동차키", "차키", "키링", "열쇠고리", "키홀더", "목걸이줄"],
    "student id card": ["student card", "student id", "id card", "id", "card",
               "campus card", "ic card", "badge",
        "학생증", "신분증", "카드", "사원증", "출입카드", "교통카드", "주민등록증"],
    "bag": ["bag", "backpack", "rucksack", "tote", "tote bag", "satchel",
            "handbag", "messenger bag", "pouch", "sleeve", "case",
        "가방", "백팩", "책가방", "에코백", "토트백", "숄더백", "크로스백", "파우치", "노트북파우치"],
    "jacket": ["jacket", "coat", "hoodie", "sweatshirt", "sweater", "cardigan",
               "windbreaker", "fleece", "parka", "jumper",
        "자켓", "재킷", "점퍼", "패딩", "롱패딩", "코트", "후드티", "후드", "맨투맨", "가디건", "니트", "바람막이"],
    "hat": ["hat", "cap", "beanie", "beret",
        "모자", "캡모자", "비니", "베레모"],
    "scarf": ["scarf", "muffler", "shawl",
        "목도리", "스카프", "머플러"],
    "umbrella": ["umbrella", "parasol",
        "우산", "양산", "장우산", "접이식우산"],
    "glasses": ["glasses", "spectacles", "eyeglasses", "sunglasses",
                "shades", "frames",
        "안경", "선글라스", "안경테", "안경집"],
    "bottle": ["bottle", "water bottle", "flask", "thermos", "tumbler",
               "hydro flask", "mug",
        "텀블러", "물병", "보온병", "물통", "머그컵", "컵"],
    "book": ["book", "textbook", "novel", "notebook", "binder", "journal",
             "planner", "notes",
        "책", "교재", "전공책", "공책", "노트", "다이어리", "플래너", "바인더", "필기노트"],
    "pen": ["pen", "pencil", "pencil case", "stylus", "apple pencil",
        "펜", "볼펜", "연필", "필통", "애플펜슬", "샤프"],
    "ring": ["ring", "bracelet", "necklace", "earring", "earrings",
             "jewelry", "jewellery", "pendant", "chain",
        "반지", "팔찌", "목걸이", "귀걸이", "귀고리", "주얼리", "펜던트"],
    "leather": ["leather", "faux leather", "pu leather",
        "가죽", "인조가죽"],
    "sticker": ["sticker", "stickers", "decal",
        "스티커"],
    "cover": ["cover", "phone case", "protective case", "skin",
        "케이스", "폰케이스", "휴대폰케이스", "커버"],
    "gloves": ["gloves", "glove", "mittens",
        "장갑"],
}

# Colour families. Same colour = 1.0, same family = 0.7.
COLOR_FAMILIES = {
    "black": ["black", "dark", "charcoal", "jet", "ebony", "onyx"],
    "gray": ["gray", "grey", "silver", "graphite", "space gray", "ash",
             "slate"],
    "white": ["white", "cream", "ivory", "off white", "beige"],
    "brown": ["brown", "tan", "camel", "chocolate", "khaki", "coffee"],
    "red": ["red", "maroon", "burgundy", "crimson", "wine"],
    "pink": ["pink", "rose", "rose gold", "magenta"],
    "orange": ["orange", "coral", "peach"],
    "yellow": ["yellow", "gold", "mustard"],
    "green": ["green", "olive", "mint", "lime", "forest green", "teal"],
    "blue": ["blue", "navy", "navy blue", "dark blue", "light blue", "sky blue",
             "royal blue", "turquoise"],
    "purple": ["purple", "violet", "lavender", "lilac"],
    "multi": ["multicolor", "multicolour", "patterned", "striped", "plaid",
              "floral", "transparent", "clear"],
}
# Korean colour words -> the English word they mean. They are rewritten
# before comparison, so "검정" vs "black" counts as the same colour.
KO_COLORS = {
    "검정": "black", "검정색": "black", "검은": "black", "검은색": "black",
    "까만": "black", "까만색": "black", "블랙": "black",
    "어두운": "dark", "진한": "dark", "다크": "dark",
    "회색": "gray", "그레이": "gray", "은색": "silver", "실버": "silver",
    "흰": "white", "흰색": "white", "하얀": "white", "하얀색": "white",
    "화이트": "white", "아이보리": "ivory", "베이지": "beige", "크림": "cream",
    "갈색": "brown", "브라운": "brown", "밤색": "brown", "카키": "khaki", "카멜": "camel",
    "빨간": "red", "빨강": "red", "빨간색": "red", "레드": "red",
    "와인": "wine", "와인색": "wine", "버건디": "burgundy",
    "분홍": "pink", "분홍색": "pink", "핑크": "pink", "로즈골드": "rose gold",
    "주황": "orange", "주황색": "orange", "오렌지": "orange", "코랄": "coral",
    "노란": "yellow", "노랑": "yellow", "노란색": "yellow", "옐로우": "yellow",
    "금색": "gold", "골드": "gold", "머스타드": "mustard",
    "초록": "green", "초록색": "green", "녹색": "green", "그린": "green",
    "연두": "lime", "연두색": "lime", "민트": "mint", "올리브": "olive",
    "파란": "blue", "파랑": "blue", "파란색": "blue", "블루": "blue",
    "남색": "navy", "네이비": "navy", "하늘색": "sky blue", "청록": "teal",
    "보라": "purple", "보라색": "purple", "퍼플": "purple", "라벤더": "lavender",
    "투명": "transparent", "투명한": "transparent", "줄무늬": "striped",
    "체크": "plaid", "꽃무늬": "floral",
}

# "dark" is ambiguous: it also matches navy / dark blue / dark green a bit.
DARK_TONES = {"black", "blue", "green", "brown", "gray", "purple"}

# Campus places, grouped into zones. Same place = 1.0, same zone = 0.6.
# Edit this table for your own campus.
PLACES = {
    "library": {"zone": "central", "aliases": ["library", "main library",
                                                "lib", "reading room",
                                                "study room",
        "도서관", "중앙도서관", "열람실", "스터디룸", "도서관 열람실"]},
    "student_union": {"zone": "central", "aliases": ["student union",
                                                      "union", "student center",
                                                      "student centre",
        "학생회관", "학관", "학생 회관", "학생센터"]},
    "cafeteria": {"zone": "central", "aliases": ["cafeteria", "canteen",
                                                  "dining hall", "food court",
                                                  "cafe", "coffee shop",
        "식당", "학생식당", "학식", "구내식당", "카페", "푸드코트", "커피숍"]},
    "lecture_hall_a": {"zone": "north", "aliases": ["lecture hall a",
                                                     "hall a", "building a",
                                                     "a building",
        "a동", "강의동 a", "a 강의동"]},
    "lecture_hall_b": {"zone": "north", "aliases": ["lecture hall b",
                                                     "hall b", "building b",
                                                     "b building",
        "b동", "강의동 b", "b 강의동"]},
    "engineering": {"zone": "north", "aliases": ["engineering",
                                                  "engineering building",
                                                  "eng building", "lab",
                                                  "labs", "computer lab",
        "공대", "공학관", "공과대학", "실험실", "컴퓨터실", "전산실"]},
    "science": {"zone": "north", "aliases": ["science building",
                                              "science", "chemistry",
                                              "physics", "biology",
        "과학관", "자연과학관", "이과대", "화학관", "물리관"]},
    "gym": {"zone": "south", "aliases": ["gym", "gymnasium", "sports center",
                                          "sports centre", "pool", "fitness",
        "체육관", "헬스장", "수영장", "체력단련실"]},
    "field": {"zone": "south", "aliases": ["field", "sports field",
                                            "track", "stadium", "court",
                                            "tennis court",
        "운동장", "대운동장", "트랙", "경기장", "테니스장", "농구장"]},
    "dorm": {"zone": "east", "aliases": ["dorm", "dormitory", "residence",
                                          "residence hall", "halls",
        "기숙사", "생활관", "학생생활관"]},
    "bus_stop": {"zone": "east", "aliases": ["bus stop", "bus",
                                              "shuttle", "station",
                                              "main gate", "gate",
        "버스정류장", "정류장", "셔틀", "셔틀버스", "정문", "후문", "역"]},
    "parking": {"zone": "east", "aliases": ["parking", "car park",
                                             "parking lot", "bike parking",
                                             "bicycle parking",
        "주차장", "자전거 주차장", "자전거보관소"]},
}

STOPWORDS = set("""
a an the and or of in on at to for with my i me it its is was were be been
this that these those from by near around inside outside some very small
large big little left lost found lose think maybe probably please help
someone anyone has have had there here about one two item thing has
kind sort of like just also but not no yes any color colour
""".split())

# Korean filler words (verbs/endings people use in reports). Unknown Korean
# chunks that start with one of these are ignored when comparing text.
KO_STOP_PREFIXES = (
    "잃어", "잃었", "분실", "습득", "주웠", "주움", "주운", "찾았", "찾아", "찾습",
    "있어", "있습", "있는", "있었", "없어", "같아", "같은", "놓고", "두고", "떨어",
    "했어", "했습", "합니다", "해요", "입니다", "이에요", "예요", "근처", "정도",
    "그리고", "그런데", "혹시", "부탁", "연락", "감사", "제", "저의", "내", "제가",
)
# Korean particles stripped from the end of unknown words (longest first).
KO_PARTICLES = ("에서는", "으로는", "에게서", "에서", "에게", "한테", "으로",
                "까지", "부터", "처럼", "이랑", "하고", "을", "를", "이", "가",
                "은", "는", "의", "에", "도", "와", "과", "로", "랑", "만")
