from fastapi import FastAPI, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import os
import shutil
import sqlite3
import time
import hashlib
import html

app = FastAPI()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(BASE_DIR, "school_love.sqlite3")

os.makedirs(UPLOADS_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def make_password_hash(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        gender TEXT NOT NULL,
        photo TEXT NOT NULL,
        online INTEGER NOT NULL DEFAULT 0,
        created_at INTEGER NOT NULL DEFAULT 0
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS likes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        from_user_id INTEGER NOT NULL,
        to_user_id INTEGER NOT NULL,
        is_skip INTEGER NOT NULL DEFAULT 0,
        created_at INTEGER NOT NULL DEFAULT 0,
        UNIQUE(from_user_id, to_user_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS matches(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user1_id INTEGER NOT NULL,
        user2_id INTEGER NOT NULL,
        created_at INTEGER NOT NULL DEFAULT 0,
        UNIQUE(user1_id, user2_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER NOT NULL,
        sender_name TEXT NOT NULL,
        text TEXT NOT NULL,
        created_at INTEGER NOT NULL DEFAULT 0
    )
    """)

    connection.commit()
    connection.close()


initialize_database()


def save_photo(uploaded_photo: UploadFile) -> str:
    file_name = f"{int(time.time() * 1000)}_{uploaded_photo.filename or 'photo.jpg'}"
    file_name = file_name.replace("/", "_").replace("\\", "_")
    file_path = os.path.join(UPLOADS_DIR, file_name)

    with open(file_path, "wb") as file:
        shutil.copyfileobj(uploaded_photo.file, file)

    return file_name


def get_user_by_name(name: str):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM users WHERE lower(name)=lower(?)", (name.strip(),))
    row = cursor.fetchone()
    connection.close()
    return row


def set_user_online(name: str, online: int):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("UPDATE users SET online=? WHERE lower(name)=lower(?)", (online, name.strip()))
    connection.commit()
    connection.close()


def get_match_between_users(user_a_id: int, user_b_id: int):
    user1_id, user2_id = sorted([user_a_id, user_b_id])

    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "SELECT * FROM matches WHERE user1_id=? AND user2_id=?",
        (user1_id, user2_id),
    )
    row = cursor.fetchone()
    connection.close()
    return row


def create_match_if_mutual_like(from_user_id: int, to_user_id: int):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT * FROM likes WHERE from_user_id=? AND to_user_id=? AND is_skip=0",
        (to_user_id, from_user_id),
    )
    reverse_like = cursor.fetchone()

    if reverse_like:
        user1_id, user2_id = sorted([from_user_id, to_user_id])
        cursor.execute(
            "INSERT OR IGNORE INTO matches(user1_id, user2_id, created_at) VALUES(?, ?, ?)",
            (user1_id, user2_id, int(time.time())),
        )
        connection.commit()

    connection.close()


def render_page(title: str, body: str):
    agreement_html = """
    <div style="margin-top:34px;padding:12px 14px;border:1px solid #f1c0c7;background:#fff9fa;border-radius:14px;
                text-align:left;font-size:12px;line-height:1.45;color:#6b3940;">
        <div style="font-weight:700;margin-bottom:6px;">Пользовательское соглашение</div>
        <div>Запрещено:</div>
        <ul style="margin:6px 0 8px 18px;padding:0;">
            <li>экстремизм, терроризм</li>
            <li>угрозы и насилие</li>
            <li>оскорбления</li>
        </ul>
        <div>Администрация имеет право:</div>
        <ul style="margin:6px 0 8px 18px;padding:0;">
            <li>удалять контент</li>
            <li>блокировать пользователей</li>
        </ul>
        <div>Пользователь сам несёт ответственность за свои сообщения.</div>
    </div>
    """

    return HTMLResponse(f"""
    <html>
    <head>
        <meta charset="UTF-8">
        <title>{esc(title)}</title>
    </head>
    <body style="margin:0;background:linear-gradient(180deg,#fff4f6 0%,#fffefe 100%);font-family:Arial,sans-serif;color:#222;">
        <div style="max-width:980px;margin:0 auto;padding:28px 16px 40px 16px;">
            <div style="background:white;border:2px solid #ffd0d7;border-radius:28px;padding:28px;box-shadow:0 12px 36px rgba(230,57,86,0.08);">
                <div style="text-align:center;color:#e63956;font-size:15px;font-weight:700;letter-spacing:.5px;margin-bottom:14px;">
                    ❤️ School Love
                </div>
                {body}
                {agreement_html}
            </div>
        </div>
    </body>
    </html>
    """)


@app.get("/")
def home_page():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT COUNT(*) AS total_users FROM users")
    total_users = cursor.fetchone()["total_users"]
    cursor.execute("SELECT COUNT(*) AS total_online FROM users WHERE online=1")
    total_online = cursor.fetchone()["total_online"]
    connection.close()

    body = f"""
    <div style="text-align:center;">
        <h1 style="font-size:46px;margin:8px 0 8px 0;color:#e63956;">❤️ School Love в 1699</h1>
        <div style="font-size:24px;margin-bottom:8px;">Найди взаимную симпатию</div>
        <div style="font-size:17px;color:#666;">Всего пользователей: <b>{total_users}</b> · Онлайн: <b>{total_online}</b></div>

        <div style="margin-top:30px;">
            <a href="/login" style="display:inline-block;padding:15px 28px;margin:6px;background:#2c2f38;color:white;text-decoration:none;border-radius:16px;font-size:19px;">Войти</a>
            <a href="/register" style="display:inline-block;padding:15px 28px;margin:6px;background:#e63956;color:white;text-decoration:none;border-radius:16px;font-size:19px;">Регистрация</a>
        </div>
    </div>
    """
    return render_page("School Love", body)


@app.get("/register")
def register_page():
    body = """
    <h2 style="text-align:center;font-size:36px;color:#e63956;margin:8px 0 24px 0;">Регистрация</h2>

    <form action="/register" method="post" enctype="multipart/form-data" style="max-width:460px;margin:0 auto;text-align:left;">
        <div style="font-size:15px;margin-bottom:6px;">Имя</div>
        <input name="name" placeholder="Например: Алина" style="width:100%;padding:15px;border:2px solid #ffcbd2;border-radius:16px;font-size:17px;box-sizing:border-box;"><br><br>

        <div style="font-size:15px;margin-bottom:6px;">Пароль</div>
        <input type="password" name="password" placeholder="Придумай пароль" style="width:100%;padding:15px;border:2px solid #ffcbd2;border-radius:16px;font-size:17px;box-sizing:border-box;"><br><br>

        <div style="font-size:15px;margin-bottom:6px;">Пол</div>
        <select name="gender" style="width:100%;padding:15px;border:2px solid #ffcbd2;border-radius:16px;font-size:17px;box-sizing:border-box;">
            <option value="male">Мужской пол</option>
            <option value="female">Женский пол</option>
        </select><br><br>

        <div style="font-size:15px;margin-bottom:6px;">Аватарка</div>
        <input type="file" name="photo" required style="width:100%;padding:10px;border:2px solid #ffcbd2;border-radius:16px;font-size:16px;background:white;box-sizing:border-box;"><br><br>

        <button type="submit" style="width:100%;padding:15px;background:#e63956;color:white;border:none;border-radius:16px;font-size:19px;cursor:pointer;">Создать профиль</button>
    </form>

    <div style="text-align:center;margin-top:18px;">
        <a href="/" style="color:#e63956;font-size:16px;">На главную</a>
    </div>
    """
    return render_page("Регистрация", body)


@app.post("/register")
def register_user(
    name: str = Form(...),
    password: str = Form(...),
    gender: str = Form(...),
    photo: UploadFile = File(...),
):
    clean_name = name.strip()
    clean_password = password.strip()

    if not clean_name or not clean_password:
        return render_page("Ошибка", "<h2>Имя и пароль обязательны</h2><div><a href='/register'>Назад</a></div>")

    if gender not in ("male", "female"):
        return render_page("Ошибка", "<h2>Выбери пол</h2><div><a href='/register'>Назад</a></div>")

    if get_user_by_name(clean_name):
        return render_page("Ошибка", "<h2>Такое имя уже занято</h2><div><a href='/register'>Назад</a></div>")

    photo_file_name = save_photo(photo)

    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "INSERT INTO users(name, password_hash, gender, photo, online, created_at) VALUES(?, ?, ?, ?, 1, ?)",
        (clean_name, make_password_hash(clean_password), gender, photo_file_name, int(time.time())),
    )
    connection.commit()
    connection.close()

    return RedirectResponse(url=f"/profile?name={esc(clean_name)}", status_code=303)


@app.get("/login")
def login_page():
    body = """
    <h2 style="text-align:center;font-size:36px;color:#e63956;margin:8px 0 24px 0;">Вход</h2>

    <form action="/login" method="post" style="max-width:460px;margin:0 auto;text-align:left;">
        <div style="font-size:15px;margin-bottom:6px;">Имя</div>
        <input name="name" placeholder="Введи имя" style="width:100%;padding:15px;border:2px solid #ffcbd2;border-radius:16px;font-size:17px;box-sizing:border-box;"><br><br>

        <div style="font-size:15px;margin-bottom:6px;">Пароль</div>
        <input type="password" name="password" placeholder="Введи пароль" style="width:100%;padding:15px;border:2px solid #ffcbd2;border-radius:16px;font-size:17px;box-sizing:border-box;"><br><br>

        <button type="submit" style="width:100%;padding:15px;background:#2c2f38;color:white;border:none;border-radius:16px;font-size:19px;cursor:pointer;">Войти</button>
    </form>

    <div style="text-align:center;margin-top:18px;">
        <a href="/" style="color:#e63956;font-size:16px;">На главную</a>
    </div>
    """
    return render_page("Вход", body)


@app.post("/login")
def login_user(name: str = Form(...), password: str = Form(...)):
    user = get_user_by_name(name)

    if not user or user["password_hash"] != make_password_hash(password.strip()):
        return render_page("Ошибка", "<h2>Неверное имя или пароль</h2><div><a href='/login'>Назад</a></div>")

    set_user_online(user["name"], 1)
    return RedirectResponse(url=f"/profile?name={esc(user['name'])}", status_code=303)


@app.get("/logout")
def logout_user(name: str = ""):
    if name:
        set_user_online(name, 0)
    return RedirectResponse(url="/", status_code=303)


@app.get("/profile")
def profile_page(name: str = ""):
    user = get_user_by_name(name)

    if not user:
        return render_page("Ошибка", "<h2>Профиль не найден</h2><div><a href='/'>На главную</a></div>")

    gender_text = "Мужской пол" if user["gender"] == "male" else "Женский пол"
    online_text = "🟢 Онлайн" if user["online"] == 1 else "⚪ Оффлайн"

    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT COUNT(*) AS total_online FROM users WHERE online=1")
    total_online = cursor.fetchone()["total_online"]

    cursor.execute("""
        SELECT users.*
        FROM matches
        JOIN users ON (users.id = matches.user1_id OR users.id = matches.user2_id)
        WHERE users.id != ?
          AND (matches.user1_id = ? OR matches.user2_id = ?)
        ORDER BY users.online DESC, users.name ASC
    """, (user["id"], user["id"], user["id"]))
    match_list = cursor.fetchall()
    connection.close()

    matches_html = ""
    if match_list:
        matches_html += "<div style='font-size:26px;font-weight:700;margin:30px 0 16px 0;color:#e63956;'>Твои матчи</div>"
        for match_user in match_list:
            match_online = "🟢 Онлайн" if match_user["online"] == 1 else "⚪ Оффлайн"
            matches_html += f"""
            <div style="border:2px solid #ffd0d7;background:#fffafb;border-radius:18px;padding:16px;max-width:380px;margin:12px auto;">
                <img src="/uploads/{esc(match_user['photo'])}" width="96" height="96" style="object-fit:cover;border-radius:14px;"><br><br>
                <div style="font-size:24px;font-weight:700;">{esc(match_user['name'])}</div>
                <div style="font-size:16px;color:#666;margin-top:5px;">{match_online}</div>
                <div style="margin-top:12px;">
                    <a href="/chat?me={esc(user['name'])}&with_user={esc(match_user['name'])}" style="display:inline-block;padding:11px 18px;background:#e63956;color:white;text-decoration:none;border-radius:12px;">Открыть чат</a>
                </div>
            </div>
            """
    else:
        matches_html = "<div style='margin-top:28px;font-size:17px;color:#666;'>Пока матчей нет</div>"

    body = f"""
    <div style="text-align:center;">
        <h2 style="font-size:40px;margin:8px 0 12px 0;color:#e63956;">Твой профиль</h2>

        <img src="/uploads/{esc(user['photo'])}" width="220" height="220"
             style="object-fit:cover;border-radius:24px;border:3px solid #ffd0d7;"><br><br>

        <div style="font-size:36px;font-weight:700;">{esc(user['name'])}</div>
        <div style="margin-top:6px;font-size:20px;">{gender_text}</div>
        <div style="margin-top:6px;font-size:18px;color:#2d7f45;">{online_text}</div>
        <div style="margin-top:6px;font-size:16px;color:#666;">Сейчас онлайн: <b>{total_online}</b></div>

        <div style="margin-top:28px;">
            <a href="/find?me={esc(user['name'])}" style="display:inline-block;padding:15px 24px;background:#e63956;color:white;text-decoration:none;border-radius:16px;font-size:18px;margin:6px;">Найти любовь</a>
            <a href="/settings?name={esc(user['name'])}" style="display:inline-block;padding:15px 24px;background:#2c2f38;color:white;text-decoration:none;border-radius:16px;font-size:18px;margin:6px;">Настройки профиля</a>
            <a href="/logout?name={esc(user['name'])}" style="display:inline-block;padding:15px 24px;background:#8d8d96;color:white;text-decoration:none;border-radius:16px;font-size:18px;margin:6px;">Выйти</a>
        </div>

        {matches_html}
    </div>
    """
    return render_page("Профиль", body)


@app.get("/settings")
def settings_page(name: str = ""):
    user = get_user_by_name(name)

    if not user:
        return render_page("Ошибка", "<h2>Профиль не найден</h2>")

    body = f"""
    <h2 style="text-align:center;font-size:36px;color:#e63956;margin:8px 0 24px 0;">Настройки профиля</h2>

    <form action="/settings" method="post" enctype="multipart/form-data" style="max-width:470px;margin:0 auto;text-align:left;">
        <input type="hidden" name="old_name" value="{esc(user['name'])}">

        <div style="font-size:15px;margin-bottom:6px;">Новое имя</div>
        <input name="new_name" value="{esc(user['name'])}" placeholder="Измени имя" style="width:100%;padding:15px;border:2px solid #ffcbd2;border-radius:16px;font-size:17px;box-sizing:border-box;"><br><br>

        <div style="font-size:15px;margin-bottom:6px;">Новый пароль</div>
        <input type="password" name="new_password" placeholder="Оставь пустым, если пароль менять не нужно" style="width:100%;padding:15px;border:2px solid #ffcbd2;border-radius:16px;font-size:17px;box-sizing:border-box;"><br><br>

        <div style="font-size:15px;margin-bottom:6px;">Новая аватарка</div>
        <input type="file" name="new_photo" style="width:100%;padding:10px;border:2px solid #ffcbd2;border-radius:16px;font-size:16px;background:white;box-sizing:border-box;"><br><br>

        <button type="submit" style="width:100%;padding:15px;background:#e63956;color:white;border:none;border-radius:16px;font-size:19px;cursor:pointer;">Сохранить изменения</button>
    </form>

    <div style="text-align:center;margin-top:18px;">
        <a href="/profile?name={esc(user['name'])}" style="color:#e63956;font-size:16px;">Вернуться в меню</a>
    </div>
    """
    return render_page("Настройки профиля", body)


@app.post("/settings")
def save_settings(
    old_name: str = Form(...),
    new_name: str = Form(...),
    new_password: str = Form(""),
    new_photo: UploadFile | None = File(None),
):
    user = get_user_by_name(old_name)

    if not user:
        return render_page("Ошибка", "<h2>Профиль не найден</h2>")

    final_name = new_name.strip() or user["name"]

    if final_name.lower() != user["name"].lower():
        existing = get_user_by_name(final_name)
        if existing:
            return render_page("Ошибка", f"<h2>Имя {esc(final_name)} уже занято</h2><div><a href='/settings?name={esc(old_name)}'>Назад</a></div>")

    final_password_hash = user["password_hash"]
    if new_password.strip():
        final_password_hash = make_password_hash(new_password.strip())

    final_photo = user["photo"]
    if new_photo and getattr(new_photo, "filename", ""):
        final_photo = save_photo(new_photo)

    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "UPDATE users SET name=?, password_hash=?, photo=? WHERE id=?",
        (final_name, final_password_hash, final_photo, user["id"]),
    )
    cursor.execute("UPDATE messages SET sender_name=? WHERE sender_name=?", (final_name, user["name"]))
    connection.commit()
    connection.close()

    return RedirectResponse(url=f"/profile?name={esc(final_name)}", status_code=303)


@app.get("/find")
def find_people(me: str = ""):
    me_user = get_user_by_name(me)

    if not me_user:
        return RedirectResponse("/", 303)

    target_gender = "female" if me_user["gender"] == "male" else "male"

    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
        SELECT *
        FROM users
        WHERE gender = ?
          AND id != ?
          AND id NOT IN (
              SELECT to_user_id FROM likes WHERE from_user_id = ?
          )
        ORDER BY online DESC, created_at DESC
        LIMIT 20
    """, (target_gender, me_user["id"], me_user["id"]))
    candidate_users = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) AS total_online FROM users WHERE online=1")
    total_online = cursor.fetchone()["total_online"]
    connection.close()

    cards_html = ""
    for candidate in candidate_users:
        online_badge = "🟢 Онлайн" if candidate["online"] == 1 else "⚪ Оффлайн"
        cards_html += f"""
        <div style="border:2px solid #ffd0d7;background:white;border-radius:20px;padding:18px;max-width:390px;margin:16px auto;">
            <img src="/uploads/{esc(candidate['photo'])}" width="180" height="180" style="object-fit:cover;border-radius:18px;"><br><br>
            <div style="font-size:30px;font-weight:700;">{esc(candidate['name'])}</div>
            <div style="font-size:17px;color:#666;margin-top:6px;">{online_badge}</div>

            <div style="margin-top:16px;">
                <a href="/like?me={esc(me)}&to={esc(candidate['name'])}" style="display:inline-block;padding:12px 18px;background:#e63956;color:white;text-decoration:none;border-radius:12px;font-size:17px;margin-right:8px;">❤️ Лайк</a>
                <a href="/skip?me={esc(me)}&to={esc(candidate['name'])}" style="display:inline-block;padding:12px 18px;background:#8d8d96;color:white;text-decoration:none;border-radius:12px;font-size:17px;">Пропустить</a>
            </div>
        </div>
        """

    if not cards_html:
        cards_html = "<div style='font-size:18px;color:#666;margin-top:20px;'>Пока новых пользователей нет</div>"

    body = f"""
    <div style="text-align:center;">
        <h2 style="font-size:38px;color:#e63956;margin:8px 0 10px 0;">Найти любовь</h2>
        <div style="font-size:18px;color:#666;">Сейчас онлайн: <b>{total_online}</b></div>
        <div style="font-size:16px;color:#666;margin-top:6px;">Показываются только пользователи противоположного пола</div>

        {cards_html}

        <div style="margin-top:18px;">
            <a href="/profile?name={esc(me)}" style="display:inline-block;padding:13px 22px;background:#2c2f38;color:white;text-decoration:none;border-radius:14px;font-size:17px;">Вернуться в меню</a>
        </div>
    </div>
    """
    return render_page("Найти любовь", body)


@app.get("/skip")
def skip_user(me: str = "", to: str = ""):
    me_user = get_user_by_name(me)
    to_user = get_user_by_name(to)

    if not me_user or not to_user:
        return RedirectResponse("/", 303)

    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO likes(from_user_id, to_user_id, is_skip, created_at) VALUES(?, ?, 1, ?)",
        (me_user["id"], to_user["id"], int(time.time())),
    )
    connection.commit()
    connection.close()

    return RedirectResponse(url=f"/find?me={esc(me)}", status_code=303)


@app.get("/like")
def like_user(me: str = "", to: str = ""):
    me_user = get_user_by_name(me)
    to_user = get_user_by_name(to)

    if not me_user or not to_user:
        return RedirectResponse("/", 303)

    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "INSERT OR REPLACE INTO likes(from_user_id, to_user_id, is_skip, created_at) VALUES(?, ?, 0, ?)",
        (me_user["id"], to_user["id"], int(time.time())),
    )
    connection.commit()
    connection.close()

    create_match_if_mutual_like(me_user["id"], to_user["id"])
    match = get_match_between_users(me_user["id"], to_user["id"])

    if match:
        match_text = "Эта девушка тоже тебя выбрала!" if to_user["gender"] == "female" else "Этот парень тоже тебя выбрал!"
        body = f"""
        <div style="text-align:center;">
            <h2 style="font-size:40px;color:#e63956;margin:8px 0 14px 0;">💘 Взаимность!</h2>
            <div style="font-size:21px;color:#444;margin-bottom:18px;">{match_text}</div>

            <img src="/uploads/{esc(to_user['photo'])}" width="220" height="220" style="object-fit:cover;border-radius:24px;border:3px solid #ffd0d7;"><br><br>
            <div style="font-size:34px;font-weight:700;">{esc(to_user['name'])}</div>

            <div style="margin-top:24px;">
                <a href="/chat?me={esc(me)}&with_user={esc(to)}" style="display:inline-block;padding:15px 24px;background:#e63956;color:white;text-decoration:none;border-radius:16px;font-size:18px;margin:6px;">Открыть чат</a>
                <a href="/profile?name={esc(me)}" style="display:inline-block;padding:15px 24px;background:#2c2f38;color:white;text-decoration:none;border-radius:16px;font-size:18px;margin:6px;">Вернуться в меню</a>
            </div>
        </div>
        """
        return render_page("Взаимность", body)

    return RedirectResponse(url=f"/find?me={esc(me)}", status_code=303)


@app.get("/chat")
def chat_page(me: str = "", with_user: str = ""):
    me_user = get_user_by_name(me)
    other_user = get_user_by_name(with_user)

    if not me_user or not other_user:
        return RedirectResponse("/", 303)

    match = get_match_between_users(me_user["id"], other_user["id"])
    if not match:
        return render_page("Ошибка", f"<h2>Чат доступен только после взаимного лайка</h2><div><a href='/profile?name={esc(me)}'>Назад</a></div>")

    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM messages WHERE match_id=? ORDER BY id ASC", (match["id"],))
    all_messages = cursor.fetchall()
    connection.close()

    message_blocks = ""
    if all_messages:
        for message in all_messages:
            mine = message["sender_name"] == me
            align = "right" if mine else "left"
            background = "#ffe8ed" if mine else "#ffffff"
            message_blocks += f"""
            <div style="text-align:{align};margin:12px 0;">
                <div style="display:inline-block;max-width:76%;background:{background};border:2px solid #ffd0d7;border-radius:18px;padding:12px 14px;text-align:left;">
                    <div style="font-size:13px;color:#b05767;margin-bottom:4px;"><b>{esc(message['sender_name'])}</b></div>
                    <div style="font-size:19px;line-height:1.35;">{esc(message['text'])}</div>
                </div>
            </div>
            """
    else:
        message_blocks = "<div style='font-size:18px;color:#666;margin:16px 0;'>Сообщений пока нет</div>"

    body = f"""
    <div style="text-align:center;">
        <h2 style="font-size:38px;color:#e63956;margin:8px 0 18px 0;">Чат: {esc(me)} ❤️ {esc(with_user)}</h2>

        <div style="border:3px solid #ffd0d7;border-radius:24px;background:#fffafb;padding:18px;min-height:280px;max-width:780px;margin:0 auto 20px auto;">
            {message_blocks}
        </div>

        <form action="/send" method="post" style="max-width:780px;margin:0 auto;">
            <input type="hidden" name="me" value="{esc(me)}">
            <input type="hidden" name="to" value="{esc(with_user)}">
            <input name="text" placeholder="Напиши сообщение..." style="width:68%;padding:15px;border:2px solid #ffcbd2;border-radius:16px;font-size:18px;box-sizing:border-box;">
            <button type="submit" style="padding:15px 22px;background:#e63956;color:white;border:none;border-radius:16px;font-size:18px;cursor:pointer;margin-left:8px;">Отправить</button>
        </form>

        <div style="margin-top:18px;">
            <a href="/profile?name={esc(me)}" style="display:inline-block;padding:13px 22px;background:#2c2f38;color:white;text-decoration:none;border-radius:14px;font-size:17px;">Вернуться в меню</a>
        </div>
    </div>
    """
    return render_page("Чат", body)


@app.post("/send")
def send_message(me: str = Form(...), to: str = Form(...), text: str = Form(...)):
    me_user = get_user_by_name(me)
    other_user = get_user_by_name(to)

    if not me_user or not other_user:
        return RedirectResponse("/", 303)

    match = get_match_between_users(me_user["id"], other_user["id"])
    if not match:
        return RedirectResponse(url=f"/profile?name={esc(me)}", status_code=303)

    clean_text = text.strip()
    if clean_text:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO messages(match_id, sender_name, text, created_at) VALUES(?, ?, ?, ?)",
            (match["id"], me, clean_text, int(time.time())),
        )
        connection.commit()
        connection.close()

    return RedirectResponse(url=f"/chat?me={esc(me)}&with_user={esc(to)}", status_code=303)
