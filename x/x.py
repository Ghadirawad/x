from flask import request, make_response, render_template
import mysql.connector
import re 
import dictionary
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from functools import wraps
import json
import os
import uuid
from icecream import ic



from icecream import ic
ic.configureOutput(prefix=f'----- | ', includeContext=True)

UPLOAD_ITEM_FOLDER = './images'

##############################
allowed_languages = ["english", "danish", "spanish"]
google_spread_sheet_key = "1Hm6Z1VoX68fOlQKdbFP-dEzqIFZrRCXpB1qax9AXPtc"
default_language = "english"

def lans(key):
    with open("dictionary.json", 'r', encoding='utf-8') as file:
        data = json.load(file)
    return data[key][default_language]

##############################
def db():
    try:
        db = mysql.connector.connect(
            host="ghadir1awa.mysql.pythonanywhere-services.com",
            user="ghadir1awa",
            password="nuggetpassword",
            database="ghadir1awa$default"
        )
        # slå autocommit fra, så du selv kan styre db.commit()
        db.autocommit = False  

        # dictionary=True gør at du får rows som dicts: row["user_email"]
        cursor = db.cursor(dictionary=True)
        return db, cursor

    except Exception as e:
        print(e, flush=True)
        raise Exception("Twitter exception - Database under maintenance", 500)




##############################
def no_cache(view):
    @wraps(view)
    def no_cache_view(*args, **kwargs):
        response = make_response(view(*args, **kwargs))
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
    return no_cache_view

##############################
def allowed_avatar_file(filename):
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in {"png", "jpg", "jpeg", "gif", "webp"}
##############################
def save_avatar(file, upload_folder):
    """
    Save uploaded avatar file in upload_folder.
    Return ONLY the filename (e.g. 'a3f23d.png').
    """
    if not allowed_avatar_file(file.filename):
        raise Exception("Invalid image type", 400)

    # size check
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    max_bytes = 2 * 1024 * 1024  # 2 MB
    if file_size > max_bytes:
        raise Exception("File too large (max 2 MB)", 400)

    os.makedirs(upload_folder, exist_ok=True)

    ext = file.filename.rsplit(".", 1)[1].lower()
    avatar_filename = f"{uuid.uuid4().hex}.{ext}"
    avatar_path = os.path.join(upload_folder, avatar_filename)

    file.save(avatar_path)
    ic("Saved avatar at", avatar_path)

    return avatar_filename

##############################
def delete_avatar_file(filename, upload_folder):
    """
    Deletes avatar file from disk if it's not the default and exists.
    """
    try:
        if not filename or filename == "default_avatar.png":
            return

        path = os.path.join(upload_folder, filename)
        if os.path.exists(path):
            os.remove(path)
            ic("Deleted avatar file", path)
    except Exception as ex:
        ic("Could not delete avatar file", ex)




##############################
REGEX_EMAIL = "^(([^<>()[\]\\.,;:\s@\"]+(\.[^<>()[\]\\.,;:\s@\"]+)*)|(\".+\"))@((\[[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\])|(([a-zA-Z\-0-9]+\.)+[a-zA-Z]{2,}))$"
def validate_user_email(lan="english"):
    user_email = request.form.get("user_email", "").strip()
    if not re.match(REGEX_EMAIL, user_email):
        raise Exception(dictionary.invalid_email[lan], 400)
    return user_email



##############################
USER_USERNAME_MIN = 2
USER_USERNAME_MAX = 20
REGEX_USER_USERNAME = f"^.{{{USER_USERNAME_MIN},{USER_USERNAME_MAX}}}$"
def validate_user_username():
    user_username = request.form.get("user_username", "").strip()
    error = f"username min {USER_USERNAME_MIN} max {USER_USERNAME_MAX} characters"
    if len(user_username) < USER_USERNAME_MIN: raise Exception(error, 400)
    if len(user_username) > USER_USERNAME_MAX: raise Exception(error, 400)
    return user_username

##############################
USER_FIRST_NAME_MIN = 2
USER_FIRST_NAME_MAX = 20
REGEX_USER_FIRST_NAME = f"^.{{{USER_FIRST_NAME_MIN},{USER_FIRST_NAME_MAX}}}$"
def validate_user_first_name():
    user_first_name = request.form.get("user_first_name", "").strip()
    error = f"first name min {USER_FIRST_NAME_MIN} max {USER_FIRST_NAME_MAX} characters"
    if not re.match(REGEX_USER_FIRST_NAME, user_first_name): raise Exception(error, 400)
    return user_first_name


##############################
USER_PASSWORD_MIN = 6
USER_PASSWORD_MAX = 50
REGEX_USER_PASSWORD = f"^.{{{USER_PASSWORD_MIN},{USER_PASSWORD_MAX}}}$"
def validate_user_password(lan="english"):
    user_password = request.form.get("user_password", "").strip()
    if not re.match(REGEX_USER_PASSWORD, user_password):
        raise Exception(dictionary.invalid_password[lan], 400)
    return user_password




##############################
def validate_user_password_confirm():
    user_password = request.form.get("user_password_confirm", "").strip()
    if not re.match(REGEX_USER_PASSWORD, user_password): raise Exception("Twitter exception - Invalid confirm password", 400)
    return user_password


##############################
REGEX_UUID4 = "^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
def validate_uuid4(uuid4 = ""):
    if not uuid4:
        uuid4 = request.values.get("uuid4", "").strip()
    if not re.match(REGEX_UUID4, uuid4): raise Exception("Twitter exception - Invalid uuid4", 400)
    return uuid4


##############################
REGEX_UUID4_WITHOUT_DASHES = "^[0-9a-f]{8}[0-9a-f]{4}4[0-9a-f]{3}[89ab][0-9a-f]{3}[0-9a-f]{12}$"
def validate_uuid4_without_dashes(uuid4 = ""):
    error = "Invalid uuid4 without dashes"
    if not uuid4: raise Exception(error, 400)
    uuid4 = uuid4.strip()
    if not re.match(REGEX_UUID4_WITHOUT_DASHES, uuid4): raise Exception(error, 400)
    return uuid4

##############################
POST_MIN_LEN = 2
POST_MAX_LEN = 250
REGEX_POST = f"^.{{{POST_MIN_LEN},{POST_MAX_LEN}}}$"
def validate_post(post = ""):
    post = post.strip()
    if not re.match(REGEX_POST, post): raise Exception("x-error post", 400)
    return post

##############################
SEARCH_MIN = 1
SEARCH_MAX = 50
REGEX_SEARCH_FOR = f"^.{{{SEARCH_MIN},{SEARCH_MAX}}}$"

def validate_search_for():
    search_for = request.form.get("search_for", "").strip()
    if not re.match(REGEX_SEARCH_FOR, search_for):
        raise Exception(f"Search must be between {SEARCH_MIN} and {SEARCH_MAX} characters", 400)
    return search_for

##############################
##############################
def send_email(to_email, subject, body):
    try:
        sender_email = "ghadirawa@gmail.com"
        password = "hamt wlfj jfma fwxj"

        message = MIMEMultipart()
        message["From"] = sender_email
        message["To"] = to_email
        message["Subject"] = subject
        message.attach(MIMEText(body, "html"))

        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(sender_email, password)
            server.sendmail(sender_email, to_email, message.as_string())

        ic("EMAIL SENT TO", to_email)
        return "email sent"
    
    except Exception as ex:
        ic("EMAIL ERROR", ex)
        raise Exception("cannot send email", 500)

