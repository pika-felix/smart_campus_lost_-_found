# 🔎 Smart Campus Lost & Found

A smart campus lost and found system using text similarity to match lost and found items.

### Lost something? Let the system find it for you.

**Live Demo:** https://felix02.pythonanywhere.com

---

## 1. Motivation

At my university, lost items usually end up in a group chat or on a notice board, and finding yours means scrolling through many posts. Keyword search also fails when two people describe the same item differently, like "black wallet" and "dark leather card holder."

So I made a web service where students post lost and found items, and the system compares the reports automatically and shows the most likely matches first. I also wanted to check whether my matching is actually better than plain keyword search.

---

## 2. Main Features

- **Lost & Found Reports** – Post a lost or found item with category, description, color, place, time and an optional photo.
- **Browse & Search** – Search reports and filter by lost/found, category and status.
- **Automatic Matching** – Every lost report gets found reports ranked by a 0–100 score with a short reason.
- **Missing Info Handling** – If a report has no place or time, that check is skipped instead of counted as a mismatch.
- **Time Check** – An item can't be found before it was lost, so those reports score low.
- **Korean + English Matching** – "검은 가죽 지갑" matches "black leather wallet".
- **Safe Recovery** – The finder adds a hidden detail, the owner answers it, and contacts are shared only after the finder approves.
- **Status Tracking** – open → claimed → returned.
- **Admin Page** – The campus office can manage all reports and users.
- **Korean / English Switch** – The whole site can be used in either language.
- **Photo Slideshow** – Campus photos at the top of every page.

---

## 3. Screenshots

### Dashboard
![Dashboard](docs/screenshots/dashboard.jpg)

### Login
![Login](docs/screenshots/login.jpg)

### Browse Reports
![Browse reports](docs/screenshots/browse.jpg)

### Matching Results
![Matching results](docs/screenshots/matches.jpg)

### Report a Found Item
![Report form](docs/screenshots/report_form.jpg)

### Admin Dashboard
![Admin dashboard](docs/screenshots/admin.jpg)

### Korean Mode
![Korean mode](docs/screenshots/korean.jpg)

---

## 4. Technologies Used

| Category | Technology |
|---|---|
| Language | Python 3.10+ |
| Web framework | Flask |
| Database | SQLite |
| Frontend | HTML (Jinja templates), CSS, a little JavaScript |
| Password hashing | Werkzeug |
| Testing | pytest |

---

## 5. Installation

### Online Version

Open https://felix02.pythonanywhere.com in your browser. No installation needed.

### Local Installation

```bash
git clone https://github.com/pika-felix/smart_campus_lost_-_found.git
cd smart_campus_lost_-_found
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Add demo data (optional, run only once):

```bash
.venv/bin/flask --app lostfound seed
```

Run the website:

```bash
.venv/bin/flask --app lostfound run
```

Then open http://127.0.0.1:5000.

| Account | Login | Password |
|---|---|---|
| Admin | `admin` | `admin1#` |
| Demo student (after seed) | `2610123` | `demo123#` |

> Change the admin password before putting the site online:
> `.venv/bin/flask --app lostfound set-password admin`

---

## 6. How to Use

1. Sign up with your student number, or log in with a demo account.
2. Click **Report lost item** or **Report found item** and fill in what you know.
3. If you found something, add a hidden detail only the owner would know.
4. Open your lost report to see possible matches with scores and reasons.
5. If a found item is yours, click **This is mine — claim it** and describe it.
6. The finder checks your answer and approves it, and then you can see each other's contact.
7. After you get the item back, change the status to **returned**.
8. Use **EN / 한국어** at the bottom of the menu to switch the language.

---

## 7. Project Structure

```
smart_campus_lost_-_found/
├── lostfound/
│   ├── __init__.py
│   ├── routes.py
│   ├── matching.py
│   ├── vocab.py
│   ├── auth.py
│   ├── admin.py
│   ├── KTran.py
│   ├── db.py
│   ├── seed.py
│   ├── baseline.py
│   ├── templates/
│   └── static/
│       ├── style.css
│       ├── slides/
│       └── login.jpg
├── eval/
│   ├── dataset.json
│   └── evaluate.py
├── tests/
│   ├── test_app.py
│   └── test_matching.py
├── docs/screenshots/
├── requirements.txt
├── LICENSE
└── README.md
```

---

## 8. File Descriptions

| File | Description |
|---|---|
| `lostfound/__init__.py` | Starts the app, settings and commands |
| `lostfound/routes.py` | Main pages: dashboard, browse, reports, claims |
| `lostfound/matching.py` | Calculates the 0–100 matching score and reasons |
| `lostfound/vocab.py` | Categories, synonyms, colors and campus places (English + Korean) |
| `lostfound/auth.py` | Sign up, log in, log out and security checks |
| `lostfound/admin.py` | Admin pages for reports and users |
| `lostfound/KTran.py` | Korean / English translations |
| `lostfound/db.py` | Database tables and the admin account |
| `lostfound/seed.py` | Demo data |
| `lostfound/baseline.py` | Keyword search (BM25) for comparison |
| `eval/evaluate.py` | Compares the matcher with keyword search |
| `tests/` | Automatic tests |

---

## 9. Implementation

### Matching Score
Each lost and found pair is compared on five things and combined into a score from 0 to 100.

| Check | Weight |
|---|---:|
| Category | 25 |
| Description | 35 |
| Color | 15 |
| Place | 15 |
| Time | 10 |

The description check uses synonyms (wallet = card holder = purse) and character trigrams so small typos still match.

### Missing Information
If one report has no place or time, that check is left out and the other weights are rescaled. The page shows "not compared: place".

### Time Rule
If an item was found more than 2 hours before the reported loss time, the score is capped at 15.

### Korean Matching
Korean words are mapped to the same meaning as English words (지갑 = wallet, 검정 = black, 중앙도서관 = Main library). Korean written without spaces, like "검은지갑을", is split into known words first.

### Safe Recovery
The finder's hidden detail is never shown publicly. The owner's answer is shown only to the finder, and contact details are shared only after approval.

### Evaluation
`eval/dataset.json` has 30 lost reports and 45 found reports. For each lost report, the system ranks all found reports.

| System | Hit@1 | Hit@3 | MRR |
|---|---:|---:|---:|
| Keyword search (BM25) | 0.73 | 0.90 | 0.83 |
| Matcher: text only | 0.67 | 0.97 | 0.82 |
| Matcher: no time check | 0.97 | 1.00 | 0.98 |
| **Matcher: full** | **1.00** | **1.00** | **1.00** |

I wrote the dataset and the synonym list myself, so these results are probably better than they would be with real posts.

---

## 10. Software Testing

| Test | Result |
|---|---|
| Score is between 0 and 100 with reasons | Pass |
| Different words match (wallet ↔ card holder) | Pass |
| Missing place is skipped, not penalized | Pass |
| Found before lost scores low | Pass |
| Korean report matches English report | Pass |
| Pages require login | Pass |
| Sign up, log in, log out | Pass |
| Passwords are hashed | Pass |
| Login lockout after wrong passwords | Pass |
| Forged form requests are rejected | Pass |
| Create, browse, search and filter reports | Pass |
| Only the owner can manage a report | Pass |
| Hidden detail and contacts stay private | Pass |
| Can't claim your own item or claim twice | Pass |
| Non-image photo uploads are rejected | Pass |
| Korean / English switch | Pass |
| Admin page hidden from students | Pass |
| Admin can moderate but can't approve claims | Pass |
| Banner slideshow and login photo | Pass |

42 automatic tests, all passing. Run them with:

```bash
.venv/bin/python -m pytest -q
```

---

## 11. Limitations

- Student numbers are not verified, so anyone can sign up with any number.
- The login lockout resets when the app restarts.
- Matching depends on the word list in `vocab.py`, so new slang or item names need to be added by hand.
- The evaluation dataset is small and written by me.
- It runs on Flask's development server, not a production server.

---

## 12. Future Improvements

- Photo matching with a pretrained image model (CLIP)
- Campus map showing where items were found
- Notifications when a new match appears
- Login with the university email
- Testing with real lost and found posts

---

## 13. Open-source Libraries and Credits

| Library | License | Repository |
|---|---|---|
| Flask | BSD-3-Clause | https://github.com/pallets/flask |
| Werkzeug | BSD-3-Clause | https://github.com/pallets/werkzeug |
| Jinja2 | BSD-3-Clause | https://github.com/pallets/jinja |
| SQLite | Public Domain | https://www.sqlite.org |
| pytest | MIT | https://github.com/pytest-dev/pytest |

Each library keeps its own license.

---

## 14. References

- I used my own project from another class over the last two semesters, and modified and remodeled it for this project.
- About 80% of the design and layout was referenced from the SeoulTech student portal: https://portal.seoultech.ac.kr/portal/default/SEOULTECH/LOGIN
- Flask documentation: https://flask.palletsprojects.com/
- SQLite documentation: https://www.sqlite.org/docs.html
- Robertson, S., & Zaragoza, H. (2009). The Probabilistic Relevance Framework: BM25 and Beyond.
- Manning, C. D., Raghavan, P., & Schütze, H. (2008). Introduction to Information Retrieval. https://nlp.stanford.edu/IR-book/

---

## 15. Code Attribution

This project was made as an open-source term project. Official documentation and examples were used as references.

---

## 16. Image Credits

- Banner and login photos: downloaded from Pinterest. All rights belong to their original creators.
- Photos uploaded by users are stored only on the server running the app.

---

## 17. License

This project is licensed under the MIT License. See [LICENSE](LICENSE).

---

## 18. Author

- Lin Lett
- 24102618
- Seoul National University of Science and Technology
- Open Source Software Term Project
- 2026

---

**Lost something? Let the system find it for you.**
