from flask import Flask, render_template, request, session, redirect, url_for, jsonify
from flask_session import Session
from werkzeug.security import generate_password_hash
from werkzeug.security import check_password_hash
import gspread
import requests
import json
import time
import uuid
import os
import x 
import dictionary
import io
import csv
import random 

from oauth2client.service_account import ServiceAccountCredentials

from icecream import ic
ic.configureOutput(prefix=f'----- | ', includeContext=True)

app = Flask(__name__)

app.config["AVATAR_UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "avatars")
AVATAR_ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
AVATAR_MAX_MB = 2


# Set the maximum file size to 10 MB
app.config['MAX_CONTENT_LENGTH'] = 1 * 1024 * 1024   # 1 MB

app.config['SESSION_TYPE'] = 'filesystem'
Session(app)
 

##############################
##############################
##############################
def _____USER_____(): pass 
##############################
##############################
##############################

@app.get("/")
def view_index():
   
    return render_template("index.html")

##############################
@app.context_processor
def global_variables():
    return dict (
        dictionary = dictionary,
        x = x
    )


##############################
@app.route("/login", methods=["GET", "POST"])
@app.route("/login/<lan>", methods=["GET", "POST"])
@x.no_cache
def login(lan = "english"):

    if lan not in x.allowed_languages: lan = "english"
    x.default_language = lan

    if request.method == "GET":
        if session.get("user", ""): return redirect(url_for("home"))
        return render_template("login.html", lan=lan)

    if request.method == "POST":
        try:
            # Validate           
            user_email = x.validate_user_email(lan)
            user_password = x.validate_user_password(lan)
            # Connect to the database
            q = "SELECT * FROM users WHERE user_email = %s"
            db, cursor = x.db()
            cursor.execute(q, (user_email,))
            user = cursor.fetchone()
            if not user: raise Exception(dictionary.user_not_found[lan], 400)

            if not check_password_hash(user["user_password"], user_password):
                raise Exception(dictionary.invalid_credentials[lan], 400)

            if user["user_verification_key"] != "":
                raise Exception(dictionary.user_not_verified[lan], 400)
            
            if user.get("user_is_blocked", 0) == 1:
                raise Exception("Your account has been blocked by an administrator", 400)


            user.pop("user_password")

            session["user"] = user
            return f"""<browser mix-redirect="/home"></browser>"""

        except Exception as ex:
            ic(ex)

            # User errors
            if ex.args[1] == 400:
                toast_error = render_template("___toast_error.html", message=ex.args[0])
                return f"""<browser mix-update="#toast">{ toast_error }</browser>""", 400

            # System or developer error
            toast_error = render_template("___toast_error.html", message="System under maintenance")
            return f"""<browser mix-bottom="#toast">{ toast_error }</browser>""", 500

        finally:
            if "cursor" in locals(): cursor.close()
            if "db" in locals(): db.close()




##############################
@app.route("/signup", methods=["GET", "POST"])
@app.route("/signup/<lan>", methods=["GET", "POST"])
def signup(lan = "english"):

    if lan not in x.allowed_languages: lan = "english"
    x.default_language = lan

    if request.method == "GET":
        return render_template("signup.html", lan=lan)

    if request.method == "POST":
        try:
            # Validate
            user_email = x.validate_user_email()
            user_password = x.validate_user_password()
            user_username = x.validate_user_username()
            user_first_name = x.validate_user_first_name()
            user_pk = uuid.uuid4().hex
            user_last_name = ""
            user_verification_key = uuid.uuid4().hex
            user_verified_at = 0
            user_is_admin = 0
            user_is_blocked = 0

            random_avatar_number = random.randint(1, 100)
            user_avatar_path = f"https://avatar.iran.liara.run/public/{random_avatar_number}"


            user_hashed_password = generate_password_hash(user_password)

            # Connect to the database
            q = "INSERT INTO users VALUES(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
            db, cursor = x.db()
            cursor.execute(q, (user_pk, user_email, user_hashed_password, user_username, 
            user_first_name, user_last_name, user_avatar_path, user_verification_key, user_verified_at, user_is_admin, user_is_blocked))
            db.commit()

            # send verification email
            email_verify_account = render_template("_email_verify_account.html", user_verification_key=user_verification_key)
            ic(email_verify_account)
            x.send_email(user_email, "Verify your account", email_verify_account)

            return f"""<mixhtml mix-redirect="{ url_for('login') }"></mixhtml>""", 200
        except Exception as ex:
            ic(ex)
            # User errors
            if ex.args[1] == 400:
                toast_error = render_template("___toast_error.html", message=ex.args[0])
                return f"""<mixhtml mix-update="#toast">{ toast_error }</mixhtml>""", 400
            
            # Database errors
            if "Duplicate entry" and user_email in str(ex): 
                toast_error = render_template("___toast_error.html", message="Email already registered")
                return f"""<mixhtml mix-update="#toast">{ toast_error }</mixhtml>""", 400
            if "Duplicate entry" and user_username in str(ex): 
                toast_error = render_template("___toast_error.html", message="Username already registered")
                return f"""<mixhtml mix-update="#toast">{ toast_error }</mixhtml>""", 400
            
            # System or developer error
            toast_error = render_template("___toast_error.html", message="System under maintenance")
            return f"""<mixhtml mix-bottom="#toast">{ toast_error }</mixhtml>""", 500

        finally:
            if "cursor" in locals(): cursor.close()
            if "db" in locals(): db.close()



##############################
@app.route("/forgot-password", methods=["GET", "POST"])
@app.route("/forgot-password/<lan>", methods=["GET", "POST"])
@x.no_cache
def forgot_password(lan="english"):
    try:
        if lan not in x.allowed_languages:
            lan = "english"
        x.default_language = lan

        # GET → vis siden
        if request.method == "GET":
            return render_template("forgot_password.html", lan=lan)

        # POST → send reset link
        if request.method == "POST":
            user_email = x.validate_user_email(lan)

            db, cursor = x.db()
            q = "SELECT user_pk FROM users WHERE user_email = %s"
            cursor.execute(q, (user_email,))
            user = cursor.fetchone()

            # Samme besked uanset om brugeren findes eller ej (security)
            if not user:
                toast_ok = render_template(
                    "___toast_ok.html",
                    message="If this email exists, a reset link has been sent"
                )
                return f"""
                    <mixhtml mix-replace="#toast">
                        {toast_ok}
                    </mixhtml>
                """

            user_pk = user["user_pk"]
            reset_pk = uuid.uuid4().hex
            reset_token = uuid.uuid4().hex + uuid.uuid4().hex  # 64 chars
            reset_created_at = int(time.time())

            q = "INSERT INTO password_resets VALUES (%s, %s, %s, %s)"
            cursor.execute(q, (reset_pk, user_pk, reset_token, reset_created_at))
            db.commit()

            # Byg linket til reset
            reset_link = url_for("reset_password", token=reset_token, _external=True)

            # HTML-body via template
            email_reset = render_template(
                "_email_reset_password.html",
                reset_link=reset_link
            )

            # 👇 VIGTIGT: sendes til user_email – ikke hardcoded, ikke din egen med mindre det er meningen
            x.send_email(user_email, "Reset your password", email_reset)

            ic("Reset password email sent to", user_email)

            toast_ok = render_template(
                "___toast_ok.html",
                message="If this email exists, a reset link has been sent"
            )
            return f"""
                <mixhtml mix-replace="#toast">
                    {toast_ok}
                </mixhtml>
            """

    except Exception as ex:
        ic("FORGOT PASSWORD ERROR", ex)
        toast_error = render_template(
            "___toast_error.html",
            message="Something went wrong, please try again"
        )
        return f"""
            <mixhtml mix-replace="#toast">
                {toast_error}
            </mixhtml>
        """, 500
    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()



##############################
@app.route("/reset-password/<token>", methods=["GET", "POST"])
@x.no_cache
def reset_password(token):
    try:
        # Basic token check
        if not token or len(token) != 64:
            return "Invalid token", 400

        db, cursor = x.db()
        q = """
            SELECT reset_user_fk, reset_created_at
            FROM password_resets
            WHERE reset_token = %s
        """
        cursor.execute(q, (token,))
        reset = cursor.fetchone()

        if not reset:
            # Token findes ikke
            return render_template("reset_password_invalid.html")

        # Tjek om token er udløbet (fx 1 time)
        now = int(time.time())
        max_age_seconds = 60 * 60
        if now - reset["reset_created_at"] > max_age_seconds:
            q_delete = "DELETE FROM password_resets WHERE reset_token = %s"
            cursor.execute(q_delete, (token,))
            db.commit()
            return render_template("reset_password_expired.html")

        # GET → vis siden med formular
        if request.method == "GET":
            return render_template("reset_password.html", token=token)

        # POST → opdater password
        if request.method == "POST":
            # Bruger din egen validator (med sprog-mapping vi lavede)
            new_password = x.validate_user_password()
            hashed_password = generate_password_hash(new_password)

            user_pk = reset["reset_user_fk"]

            # Opdater brugerens password
            q_update = "UPDATE users SET user_password = %s WHERE user_pk = %s"
            cursor.execute(q_update, (hashed_password, user_pk))

            # Slet token efter brug
            q_delete = "DELETE FROM password_resets WHERE reset_token = %s"
            cursor.execute(q_delete, (token,))

            db.commit()

            toast_ok = render_template(
                "___toast_ok.html",
                message="Your password has been updated"
            )
            return f"""
                <mixhtml mix-replace="#toast">
                    {toast_ok}
                </mixhtml>
            """

    except Exception as ex:
        ic(ex)
        toast_error = render_template(
            "___toast_error.html",
            message="Something went wrong, please try again"
        )
        return f"""
            <mixhtml mix-replace="#toast">
                {toast_error}
            </mixhtml>
        """, 500
    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()


##############################
##############################
@app.get("/home")
@x.no_cache
def home():
    try:
        user = session.get("user", "")
        if not user:
            return redirect(url_for("login"))

        db, cursor = x.db()

        # Load posts + user info
        q = """
            SELECT * FROM users
            JOIN posts ON user_pk = post_user_fk
            WHERE posts.post_is_blocked = 0
            ORDER BY RAND()
            LIMIT 5
        """
        cursor.execute(q)
        tweets = cursor.fetchall()
        ic(tweets)

        user_pk = user["user_pk"]

        # Get likes of current user for these posts
        post_pks = [t["post_pk"] for t in tweets]
        liked_post_pks = set()

        if post_pks:
            placeholders = ",".join(["%s"] * len(post_pks))
            q = f"SELECT like_post_fk FROM likes WHERE like_user_fk = %s AND like_post_fk IN ({placeholders})"
            cursor.execute(q, (user_pk, *post_pks))
            rows = cursor.fetchall()
            liked_post_pks = {row["like_post_fk"] for row in rows}

        # Attach is_liked to each tweet
        for t in tweets:
            t["is_liked"] = t["post_pk"] in liked_post_pks
            # comments_count is optional – if not set, template shows 0
            if "comments_count" not in t:
                t["comments_count"] = 0

        q = "SELECT * FROM trends ORDER BY RAND() LIMIT 3"
        cursor.execute(q)
        trends = cursor.fetchall()
        ic(trends)

        # Who to follow
        q = "SELECT * FROM users WHERE user_pk != %s ORDER BY RAND() LIMIT 3"
        cursor.execute(q, (user["user_pk"],))
        suggestions = cursor.fetchall()
        ic(suggestions)

        # Mark which suggestions are already followed
        suggestion_pks = [s["user_pk"] for s in suggestions]
        following_set = set()

        if suggestion_pks:
            placeholders = ",".join(["%s"] * len(suggestion_pks))
            q = f"""
                SELECT followee_fk
                FROM follows
                WHERE follower_fk = %s AND followee_fk IN ({placeholders})
            """
            cursor.execute(q, (user_pk, *suggestion_pks))
            rows = cursor.fetchall()
            following_set = {row["followee_fk"] for row in rows}

        for s in suggestions:
            s["is_following"] = s["user_pk"] in following_set

        return render_template("home.html", tweets=tweets, trends=trends, suggestions=suggestions, user=user)

    
    except Exception as ex:
        ic(ex)
        return "error"
    finally:
        if "cursor" in locals():
            cursor.close()
        if "db" in locals():
            db.close()


##############################
@app.route("/verify-account", methods=["GET"])
def verify_account():
    try:
        user_verification_key = x.validate_uuid4_without_dashes(request.args.get("key", ""))
        user_verified_at = int(time.time())
        db, cursor = x.db()
        q = "UPDATE users SET user_verification_key = '', user_verified_at = %s WHERE user_verification_key = %s"
        cursor.execute(q, (user_verified_at, user_verification_key))
        db.commit()
        if cursor.rowcount != 1: raise Exception("Invalid key", 400)
        return redirect( url_for('login') )
    except Exception as ex:
        ic(ex)
        if "db" in locals(): db.rollback()
        # User errors
        if ex.args[1] == 400: return ex.args[0], 400    

        # System or developer error
        return "Cannot verify user"

    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()

##############################
@app.get("/logout")
def logout():
    try:
        session.clear()
        return redirect(url_for("login"))
    except Exception as ex:
        ic(ex)
        return "error"
    finally:
        pass



##############################
@app.get("/home-comp")
def home_comp():
    try:

        user = session.get("user", "")
        if not user: return "error"
        db, cursor = x.db()
        q = "SELECT * FROM users JOIN posts ON user_pk = post_user_fk ORDER BY RAND() LIMIT 5"
        cursor.execute(q)
        tweets = cursor.fetchall()
        ic(tweets)

        html = render_template("_home_comp.html", tweets=tweets)
        return f"""<mixhtml mix-update="main">{ html }</mixhtml>"""
    except Exception as ex:
        ic(ex)
        return "error"
    finally:
        pass


##############################
@app.get("/profile")
def profile():
    try:
        user = session.get("user", "")
        if not user: return "error"
        q = "SELECT * FROM users WHERE user_pk = %s"
        db, cursor = x.db()
        cursor.execute(q, (user["user_pk"],))
        user = cursor.fetchone()
        profile_html = render_template("_profile.html", x=x, user=user)
        return f"""<browser mix-update="main">{ profile_html }</browser>"""
    except Exception as ex:
        ic(ex)
        return "error"
    finally:
        pass



##############################
@app.patch("/api-toggle-like/<post_pk>")
@x.no_cache
def api_toggle_like(post_pk):
    import uuid
    from icecream import ic

    try:
        user = session.get("user")
        if not user:
            return "unauthorized", 401

        user_pk = user["user_pk"]

        db, cursor = x.db()

        # 1) Check if like already exists
        q = "SELECT * FROM likes WHERE like_user_fk = %s AND like_post_fk = %s"
        cursor.execute(q, (user_pk, post_pk))
        like = cursor.fetchone()

        is_liked = False

        if like:
            # Unlike: remove like + decrement counter
            q = "DELETE FROM likes WHERE like_pk = %s"
            cursor.execute(q, (like["like_pk"],))

            q = "UPDATE posts SET post_total_likes = post_total_likes - 1 WHERE post_pk = %s"
            cursor.execute(q, (post_pk,))
        else:
            # Like: insert new like + increment counter
            like_pk = uuid.uuid4().hex
            q = "INSERT INTO likes VALUES (%s, %s, %s)"
            cursor.execute(q, (like_pk, user_pk, post_pk))

            q = "UPDATE posts SET post_total_likes = post_total_likes + 1 WHERE post_pk = %s"
            cursor.execute(q, (post_pk,))
            is_liked = True

        db.commit()

        # 2) Get updated like count
        q = "SELECT post_total_likes FROM posts WHERE post_pk = %s"
        cursor.execute(q, (post_pk,))
        post = cursor.fetchone()
        post_total_likes = post["post_total_likes"]

        # 3) Render updated button
        html_button = render_template(
            "___like_button.html",
            post_pk=post_pk,
            post_total_likes=post_total_likes,
            is_liked=is_liked
        )

        return f"""
            <mixhtml mix-replace="#like_btn_{post_pk}">
                {html_button}
            </mixhtml>
        """

    except Exception as ex:
        ic("LIKE ERROR", ex)
        return "error", 500

    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()



##############################
@app.route("/api-create-post", methods=["POST"])
def api_create_post():
    try:
        user = session.get("user", "")
        if not user: return "invalid user"
        user_pk = user["user_pk"]        
        post = x.validate_post(request.form.get("post", ""))
        post_pk = uuid.uuid4().hex
        post_image_path = ""
        db, cursor = x.db()
        q = """ INSERT INTO posts
        (post_pk, post_user_fk, post_message, post_total_likes, post_image_path)
        VALUES (%s, %s, %s, %s, %s)
        """
        cursor.execute(q, (post_pk, user_pk, post, 0, post_image_path))
        db.commit()
        toast_ok = render_template("___toast_ok.html", message="The world is reading your post !")
        tweet = {
            "user_first_name": user["user_first_name"],
            "user_last_name": user["user_last_name"],
            "user_username": user["user_username"],
            "user_avatar_path": user["user_avatar_path"],
            "post_message": post,
            "post_pk": post_pk,
            "post_user_fk": user_pk,
            "post_total_likes": 0,
            "is_liked": False,
            "comments_count": 0
        }

        html_post_container = render_template("___post_container.html")
        html_post = render_template("_tweet.html", tweet=tweet)
        return f"""
            <browser mix-bottom="#toast">{toast_ok}</browser>
            <browser mix-top="#posts">{html_post}</browser>
            <browser mix-replace="#post_container">{html_post_container}</browser>
        """
    except Exception as ex:
        ic(ex)
        if "db" in locals(): db.rollback()

        # User errors
        if "x-error post" in str(ex):
            toast_error = render_template("___toast_error.html", message=f"Post - {x.POST_MIN_LEN} to {x.POST_MAX_LEN} characters")
            return f"""<browser mix-bottom="#toast">{toast_error}</browser>"""

        # System or developer error
        toast_error = render_template("___toast_error.html", message="System under maintenance")
        return f"""<browser mix-bottom="#toast">{ toast_error }</browser>""", 500

    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()    



##############################
@app.route("/api-update-profile", methods=["POST"])
def api_update_profile():

    try:

        user = session.get("user", "")
        if not user: return "invalid user"

        # Validate
        user_email = x.validate_user_email()
        user_username = x.validate_user_username()
        user_first_name = x.validate_user_first_name()

        # Connect to the database
        q = "UPDATE users SET user_email = %s, user_username = %s, user_first_name = %s WHERE user_pk = %s"
        db, cursor = x.db()
        cursor.execute(q, (user_email, user_username, user_first_name, user["user_pk"]))
        db.commit()

        # Response to the browser
        toast_ok = render_template("___toast_ok.html", message="Profile updated successfully")
        return f"""
            <browser mix-bottom="#toast">{toast_ok}</browser>
            <browser mix-update="#profile_tag .name">{user_first_name}</browser>
            <browser mix-update="#profile_tag .handle">{user_username}</browser>
            
        """, 200
    except Exception as ex:
        ic(ex)
        # User errors
        if ex.args[1] == 400:
            toast_error = render_template("___toast_error.html", message=ex.args[0])
            return f"""<mixhtml mix-update="#toast">{ toast_error }</mixhtml>""", 400
        
        # Database errors
        if "Duplicate entry" and user_email in str(ex): 
            toast_error = render_template("___toast_error.html", message="Email already registered")
            return f"""<mixhtml mix-update="#toast">{ toast_error }</mixhtml>""", 400
        if "Duplicate entry" and user_username in str(ex): 
            toast_error = render_template("___toast_error.html", message="Username already registered")
            return f"""<mixhtml mix-update="#toast">{ toast_error }</mixhtml>""", 400
        
        # System or developer error
        toast_error = render_template("___toast_error.html", message="System under maintenance")
        return f"""<mixhtml mix-bottom="#toast">{ toast_error }</mixhtml>""", 500

    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()



##############################
@app.post("/api-search")
def api_search():
    try:
        # Back-end validation
        search_for = x.validate_search_for()
        part_of_query = f"%{search_for}%"

        ic(search_for)
        db, cursor = x.db()
        q = "SELECT * FROM users WHERE user_username LIKE %s"
        cursor.execute(q, (part_of_query,))
        users = cursor.fetchall()
        return jsonify(users)

    except Exception as ex:
        ic("API SEARCH ERROR", ex)
        if len(ex.args) == 2 and ex.args[1] == 400:
            return ex.args[0], 400
        return "server error", 500

    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()


##############################
##############################
@app.post("/api-update-post/<post_pk>")
def api_update_post(post_pk):
    try:
        user = session.get("user")
        if not user:
            return "unauthorized", 401

        # Get the text from the form field "post_message"
        post_message_raw = request.form.get("post_message", "")
        post_message = x.validate_post(post_message_raw)

        db, cursor = x.db()

        # Check ownership
        q = "SELECT post_user_fk FROM posts WHERE post_pk = %s"
        cursor.execute(q, (post_pk,))
        post = cursor.fetchone()
        if not post:
            return "post not found", 404

        if post["post_user_fk"] != user["user_pk"]:
            return "forbidden", 403

        # Update message
        q = "UPDATE posts SET post_message = %s WHERE post_pk = %s"
        cursor.execute(q, (post_message, post_pk))
        db.commit()

        return jsonify({
            "status": "ok",
            "post_message": post_message
        })

    except Exception as ex:
        ic("UPDATE POST ERROR", ex)
        return "error", 500

    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()


##############################
@app.route("/api-delete-post/<post_pk>", methods=["DELETE", "POST"])
def api_delete_post(post_pk):
    try:
        user = session.get("user")
        if not user:
            return "unauthorized", 401

        db, cursor = x.db()

        # Check ownership
        q = "SELECT post_user_fk FROM posts WHERE post_pk = %s"
        cursor.execute(q, (post_pk,))
        post = cursor.fetchone()
        if not post:
            return "post not found", 404

        if post["post_user_fk"] != user["user_pk"]:
            return "forbidden", 403

        # Delete related likes
        q = "DELETE FROM likes WHERE like_post_fk = %s"
        cursor.execute(q, (post_pk,))

        # (Uncomment later if you have a comments table)
        # q = "DELETE FROM comments WHERE comment_post_fk = %s"
        # cursor.execute(q, (post_pk,))

        # Finally delete the post
        q = "DELETE FROM posts WHERE post_pk = %s"
        cursor.execute(q, (post_pk,))

        db.commit()

        return "ok", 200

    except Exception as ex:
        ic("DELETE POST ERROR", ex)
        return "error", 500

    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()

##############################
##############################
@app.get("/api-get-comments/<post_pk>")
def api_get_comments(post_pk):
    try:
        user = session.get("user")
        if not user:
            return "unauthorized", 401

        db, cursor = x.db()
        q = """
            SELECT comments.*, users.user_username, users.user_first_name,
                   users.user_last_name, users.user_avatar_path
            FROM comments
            JOIN users ON comment_user_fk = user_pk
            WHERE comment_post_fk = %s
            ORDER BY comment_created_at ASC
        """
        cursor.execute(q, (post_pk,))
        comments = cursor.fetchall()

        html = render_template("_comments_block.html", comments=comments, post_pk=post_pk)
        return html

    except Exception as ex:
        ic("GET COMMENTS ERROR", ex)
        return "error", 500

    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()
##############################
@app.post("/api-create-comment/<post_pk>")
def api_create_comment(post_pk):
    try:
        user = session.get("user")
        if not user:
            return "unauthorized", 401

        comment_raw = request.form.get("comment_message", "")
        # Re-use your post validator for comments
        comment_message = x.validate_post(comment_raw)

        comment_pk = uuid.uuid4().hex
        comment_created_at = int(time.time())
        user_pk = user["user_pk"]

        db, cursor = x.db()
        q = """
            INSERT INTO comments
            (comment_pk, comment_user_fk, comment_post_fk, comment_message, comment_created_at)
            VALUES (%s, %s, %s, %s, %s)
        """
        cursor.execute(q, (comment_pk, user_pk, post_pk, comment_message, comment_created_at))
        db.commit()

        # Build a comment dict like SELECT would
        comment = {
            "comment_pk": comment_pk,
            "comment_user_fk": user_pk,
            "comment_post_fk": post_pk,
            "comment_message": comment_message,
            "comment_created_at": comment_created_at,
            "user_username": user["user_username"],
            "user_first_name": user["user_first_name"],
            "user_last_name": user["user_last_name"],
            "user_avatar_path": user["user_avatar_path"],
        }

        html = render_template("___comment.html", comment=comment)
        return html

    except Exception as ex:
        ic("CREATE COMMENT ERROR", ex)
        return "error", 500

    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()


##############################
@app.get("/get-data-from-sheet")
def get_data_from_sheet():
    try:

        # Check if the admin is running this end-point, else show error

        # flaskwebmail
        # Create a google sheet
        # share and make it visible to "anyone with the link"
        # In the link, find the ID of the sheet. Here: 1aPqzumjNp0BwvKuYPBZwel88UO-OC_c9AEMFVsCw1qU
        # Replace the ID in the 2 places bellow
        url= f"https://docs.google.com/spreadsheets/d/{x.google_spread_sheet_key}/export?format=csv&id={x.google_spread_sheet_key}"
        res=requests.get(url=url)
        # ic(res.text) # contains the csv text structure
        csv_text = res.content.decode('utf-8')
        csv_file = io.StringIO(csv_text) # Use StringIO to treat the string as a file
        
        # Initialize an empty list to store the data
        data = {}

        # Read the CSV data
        reader = csv.DictReader(csv_file)
        ic(reader)
        # Convert each row into the desired structure
        for row in reader:
            item = {
                    'english': row['english'],
                    'danish': row['danish'],
                    'spanish': row['spanish']
                
            }
            # Append the dictionary to the list
            data[row['key']] = (item)

        # Convert the data to JSON
        json_data = json.dumps(data, ensure_ascii=False, indent=4) 
        # ic(data)

        # Save data to the file
        with open("dictionary.json", 'w', encoding='utf-8') as f:
            f.write(json_data)

        return "ok"
    except Exception as ex:
        ic(ex)
        return str(ex)
    finally:
        pass


############################
@app.post("/api-update-avatar")
@x.no_cache
def api_update_avatar():
    try:
        if "user" not in session:
            return "Unauthorized", 401

        user = session["user"]
        user_pk = user["user_pk"]

        file = request.files.get("user_avatar")
        if not file or file.filename == "":
            toast_error = render_template("___toast_error.html", message="Please choose an image")
            return f"""
                <mixhtml mix-replace="#toast">
                    {toast_error}
                </mixhtml>
            """, 400

        upload_folder = app.config["AVATAR_UPLOAD_FOLDER"]

        new_avatar_filename = x.save_avatar(file, upload_folder)

        db, cursor = x.db()
        q = "UPDATE users SET user_avatar_path = %s WHERE user_pk = %s"
        cursor.execute(q, (new_avatar_filename, user_pk))
        db.commit()

        # update session user
        user["user_avatar_path"] = new_avatar_filename
        session["user"] = user

        avatar_html = render_template("_profile_avatar.html", user=user)
        toast_ok = render_template("___toast_ok.html", message="Avatar updated")

        return f"""
            <mixhtml mix-replace="#profile-avatar">
                {avatar_html}
            </mixhtml>
            <mixhtml mix-replace="#toast">
                {toast_ok}
            </mixhtml>
        """

    except Exception as ex:
        ic("AVATAR ERROR", ex)
        toast_error = render_template("___toast_error.html", message="Could not update avatar")
        return f"""
            <mixhtml mix-replace="#toast">
                {toast_error}
            </mixhtml>
        """, 500
    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()

###############################
@app.post("/api-delete-avatar")
@x.no_cache
def api_delete_avatar():
    try:
        if "user" not in session:
            return "Unauthorized", 401

        user = session["user"]
        user_pk = user["user_pk"]

        upload_folder = app.config["AVATAR_UPLOAD_FOLDER"]
        current_avatar = user.get("user_avatar_path")

        # delete file from disk (if custom)
        x.delete_avatar_file(current_avatar, upload_folder)

        # reset avatar in DB – use default avatar filename
        new_avatar_filename = "default_avatar.png"
        db, cursor = x.db()
        q = "UPDATE users SET user_avatar_path = %s WHERE user_pk = %s"
        cursor.execute(q, (new_avatar_filename, user_pk))
        db.commit()

        # update session user
        user["user_avatar_path"] = new_avatar_filename
        session["user"] = user

        # re-render avatar partial
        avatar_html = render_template("_profile_avatar.html", user=user)
        toast_ok = render_template("___toast_ok.html", message="Avatar removed")

        return f"""
            <mixhtml mix-replace="#profile-avatar">
                {avatar_html}
            </mixhtml>
            <mixhtml mix-replace="#toast">
                {toast_ok}
            </mixhtml>
        """

    except Exception as ex:
        ic("AVATAR DELETE ERROR", ex)
        toast_error = render_template("___toast_error.html", message="Could not remove avatar")
        return f"""
            <mixhtml mix-replace="#toast">
                {toast_error}
            </mixhtml>
        """, 500
    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()


##############################
@app.post("/api-toggle-follow/<followee_pk>")
def api_toggle_follow(followee_pk):
    try:
        user = session.get("user")
        if not user:
            return "unauthorized", 401

        follower_pk = user["user_pk"]

        # Cannot follow yourself
        if follower_pk == followee_pk:
            return "cannot follow yourself", 400

        db, cursor = x.db()

        # Check if already following
        q = "SELECT follow_pk FROM follows WHERE follower_fk = %s AND followee_fk = %s"
        cursor.execute(q, (follower_pk, followee_pk))
        row = cursor.fetchone()

        is_following = False

        if row:
            # Unfollow
            q = "DELETE FROM follows WHERE follow_pk = %s"
            cursor.execute(q, (row["follow_pk"],))
        else:
            # Follow
            follow_pk = uuid.uuid4().hex
            q = "INSERT INTO follows (follow_pk, follower_fk, followee_fk) VALUES (%s, %s, %s)"
            cursor.execute(q, (follow_pk, follower_pk, followee_pk))
            is_following = True

        db.commit()

        return jsonify({
            "status": "ok",
            "is_following": is_following
        })

    except Exception as ex:
        ic("FOLLOW ERROR", ex)
        return "error", 500

    finally:
        if "cursor" in locals(): cursor.close()
        if "db" in locals(): db.close()


##############################
@app.post("/delete-account")
@x.no_cache
def delete_account():
    try:
        user = session.get("user")
        if not user:
            return redirect(url_for("login"))

        user_pk = user["user_pk"]
        user_email = user["user_email"]

        db, cursor = x.db()

        # 1) Get all posts by this user
        q = "SELECT post_pk FROM posts WHERE post_user_fk = %s"
        cursor.execute(q, (user_pk,))
        posts = cursor.fetchall()
        post_pks = [p["post_pk"] for p in posts]

        if post_pks:
            placeholders = ",".join(["%s"] * len(post_pks))

            # Delete likes on those posts
            q = f"DELETE FROM likes WHERE like_post_fk IN ({placeholders})"
            cursor.execute(q, post_pks)

            # Delete comments on those posts
            try:
                q = f"DELETE FROM comments WHERE comment_post_fk IN ({placeholders})"
                cursor.execute(q, post_pks)
            except Exception as ex:
                ic("DELETE ACCOUNT: comments on posts error (safe to ignore if no table)", ex)

            # Delete the posts themselves
            q = f"DELETE FROM posts WHERE post_pk IN ({placeholders})"
            cursor.execute(q, post_pks)

        # 2) Delete likes the user made on other posts
        q = "DELETE FROM likes WHERE like_user_fk = %s"
        cursor.execute(q, (user_pk,))

        # 3) Delete comments the user wrote on other posts
        try:
            q = "DELETE FROM comments WHERE comment_user_fk = %s"
            cursor.execute(q, (user_pk,))
        except Exception as ex:
            ic("DELETE ACCOUNT: user comments error (safe to ignore if no table)", ex)

        # 4) Delete follows (as follower or followee)
        try:
            q = "DELETE FROM follows WHERE follower_fk = %s OR followee_fk = %s"
            cursor.execute(q, (user_pk, user_pk))
        except Exception as ex:
            ic("DELETE ACCOUNT: follows error (safe to ignore if no table)", ex)

        # 5) Delete password reset tokens
        try:
            q = "DELETE FROM password_resets WHERE reset_user_fk = %s"
            cursor.execute(q, (user_pk,))
        except Exception as ex:
            ic("DELETE ACCOUNT: password_resets error (safe to ignore if no table)", ex)

        # 6) Delete avatar file from disk (if custom)
        try:
            upload_folder = app.config["AVATAR_UPLOAD_FOLDER"]
            current_avatar = user.get("user_avatar_path")
            x.delete_avatar_file(current_avatar, upload_folder)
        except Exception as ex:
            ic("DELETE ACCOUNT: avatar file delete error", ex)

        # 7) Finally delete the user record
        q = "DELETE FROM users WHERE user_pk = %s"
        cursor.execute(q, (user_pk,))

        db.commit()

        # 8) Optionally send confirmation email (best-effort)
        try:
            email_html = render_template(
                "_email_account_deleted.html",
                user_first_name=user.get("user_first_name", "")
            )
            x.send_email(user_email, "Your account has been deleted", email_html)
        except Exception as ex:
            ic("DELETE ACCOUNT: email send error", ex)

        # 9) Log out user
        session.clear()

        # Redirect to login page
        return redirect(url_for("login"))

    except Exception as ex:
        ic("DELETE ACCOUNT ERROR", ex)
        if "db" in locals():
            db.rollback()
        return "Could not delete account", 500

    finally:
        if "cursor" in locals():
            cursor.close()
        if "db" in locals():
            db.close()


##############################
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    try:
        if request.method == "GET":
            # already logged in as admin?
            if session.get("admin"):
                return redirect(url_for("admin_users"))
            return render_template("admin_login.html")

        # POST
        admin_email = request.form.get("email", "").strip()
        admin_password = request.form.get("password", "")

        db, cursor = x.db()
        # find user with that email
        q = "SELECT * FROM users WHERE user_email = %s"
        cursor.execute(q, (admin_email,))
        user = cursor.fetchone()
        if not user:
            return render_template("admin_login.html", error="Invalid credentials")

        if not check_password_hash(user["user_password"], admin_password):
            return render_template("admin_login.html", error="Invalid credentials")

        # check if user is in admins table
        q = "SELECT * FROM admins WHERE admin_user_fk = %s"
        cursor.execute(q, (user["user_pk"],))
        admin_row = cursor.fetchone()
        if not admin_row:
            return render_template("admin_login.html", error="You are not an administrator")

        # ok -> save minimal admin info in session
        session["admin"] = {
            "user_pk": user["user_pk"],
            "user_email": user["user_email"],
            "user_first_name": user["user_first_name"]
        }

        return redirect(url_for("admin_users"))

    except Exception as ex:
        ic("ADMIN LOGIN ERROR", ex)
        return "Admin login error", 500
    finally:
        if "cursor" in locals():
            cursor.close()
        if "db" in locals():
            db.close()


##############################
@app.get("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin_login"))

##############################
@app.get("/admin/users")
def admin_users():
    try:
        admin = session.get("admin")
        if not admin:
            return redirect(url_for("admin_login"))

        db, cursor = x.db()
        q = """
            SELECT user_pk, user_email, user_username,
                   user_first_name, user_last_name,
                   user_is_blocked
            FROM users
            ORDER BY user_email
        """
        cursor.execute(q)
        users = cursor.fetchall()

        return render_template("admin_users.html", users=users, admin=admin)

    except Exception as ex:
        ic("ADMIN USERS ERROR", ex)
        return "Admin users error", 500
    finally:
        if "cursor" in locals():
            cursor.close()
        if "db" in locals():
            db.close()


##############################
@app.post("/admin/toggle-user-block/<user_pk>")
def admin_toggle_user_block(user_pk):
    try:
        admin = session.get("admin")
        if not admin:
            return redirect(url_for("admin_login"))

        db, cursor = x.db()

        # Get current block status + email
        q = "SELECT user_email, user_first_name, user_is_blocked FROM users WHERE user_pk = %s"
        cursor.execute(q, (user_pk,))
        user = cursor.fetchone()
        if not user:
            return redirect(url_for("admin_users"))

        new_status = 0 if user["user_is_blocked"] == 1 else 1

        q = "UPDATE users SET user_is_blocked = %s WHERE user_pk = %s"
        cursor.execute(q, (new_status, user_pk))
        db.commit()

        # send email
        try:
            if new_status == 1:
                # blocked
                email_html = render_template(
                    "_email_user_blocked.html",
                    user_first_name=user["user_first_name"]
                )
                subject = "Your account has been blocked"
            else:
                # unblocked
                email_html = render_template(
                    "_email_user_unblocked.html",
                    user_first_name=user["user_first_name"]
                )
                subject = "Your account has been unblocked"

            x.send_email(user["user_email"], subject, email_html)
        except Exception as ex:
            ic("ADMIN USER BLOCK EMAIL ERROR", ex)

        return redirect(url_for("admin_users"))

    except Exception as ex:
        ic("ADMIN TOGGLE USER BLOCK ERROR", ex)
        if "db" in locals():
            db.rollback()
        return "Admin toggle user error", 500
    finally:
        if "cursor" in locals():
            cursor.close()
        if "db" in locals():
            db.close()

##############################
@app.get("/admin/posts")
def admin_posts():
    try:
        admin = session.get("admin")
        if not admin:
            return redirect(url_for("admin_login"))

        db, cursor = x.db()
        q = """
            SELECT posts.post_pk, posts.post_message, posts.post_is_blocked,
                   users.user_email, users.user_username, users.user_first_name
            FROM posts
            JOIN users ON post_user_fk = user_pk
            ORDER BY posts.post_pk DESC
        """
        cursor.execute(q)
        posts = cursor.fetchall()

        return render_template("admin_posts.html", posts=posts, admin=admin)

    except Exception as ex:
        ic("ADMIN POSTS ERROR", ex)
        return "Admin posts error", 500
    finally:
        if "cursor" in locals():
            cursor.close()
        if "db" in locals():
            db.close()


##############################
@app.post("/admin/toggle-post-block/<post_pk>")
def admin_toggle_post_block(post_pk):
    try:
        admin = session.get("admin")
        if not admin:
            return redirect(url_for("admin_login"))

        db, cursor = x.db()

        q = """
            SELECT posts.post_is_blocked, posts.post_message,
                   users.user_email, users.user_first_name
            FROM posts
            JOIN users ON post_user_fk = user_pk
            WHERE post_pk = %s
        """
        cursor.execute(q, (post_pk,))
        row = cursor.fetchone()
        if not row:
            return redirect(url_for("admin_posts"))

        new_status = 0 if row["post_is_blocked"] == 1 else 1

        q = "UPDATE posts SET post_is_blocked = %s WHERE post_pk = %s"
        cursor.execute(q, (new_status, post_pk))
        db.commit()

        # send email
        try:
            if new_status == 1:
                email_html = render_template(
                    "_email_post_blocked.html",
                    user_first_name=row["user_first_name"],
                    post_message=row["post_message"]
                )
                subject = "One of your posts has been blocked"
            else:
                email_html = render_template(
                    "_email_post_unblocked.html",
                    user_first_name=row["user_first_name"],
                    post_message=row["post_message"]
                )
                subject = "One of your posts has been unblocked"

            x.send_email(row["user_email"], subject, email_html)
        except Exception as ex:
            ic("ADMIN POST BLOCK EMAIL ERROR", ex)

        return redirect(url_for("admin_posts"))

    except Exception as ex:
        ic("ADMIN TOGGLE POST BLOCK ERROR", ex)
        if "db" in locals():
            db.rollback()
        return "Admin toggle post error", 500
    finally:
        if "cursor" in locals():
            cursor.close()
        if "db" in locals():
            db.close()

##############################
@app.get("/user/<user_username>")
@x.no_cache
def view_user_profile(user_username):
    try:
        current_user = session.get("user")
        if not current_user:
            return redirect(url_for("login"))

        db, cursor = x.db()

        # 1) Find the profile user
        q = """
            SELECT *
            FROM users
            WHERE user_username = %s
              AND (user_is_blocked = 0 OR user_is_blocked IS NULL)
        """
        cursor.execute(q, (user_username,))
        profile_user = cursor.fetchone()

        if not profile_user:
            return "User not found", 404

        profile_user_pk = profile_user["user_pk"]
        current_user_pk = current_user["user_pk"]

        # 2) Get posts from this user (visible only)
        q = """
            SELECT *
            FROM posts
            JOIN users ON post_user_fk = user_pk
            WHERE post_user_fk = %s
              AND (post_is_blocked = 0 OR post_is_blocked IS NULL)
            ORDER BY post_pk DESC
        """
        cursor.execute(q, (profile_user_pk,))
        tweets = cursor.fetchall()

        # 3) Attach like info for current user
        post_pks = [t["post_pk"] for t in tweets]
        liked_post_pks = set()

        if post_pks:
            placeholders = ",".join(["%s"] * len(post_pks))
            q = f"""
                SELECT like_post_fk
                FROM likes
                WHERE like_user_fk = %s
                  AND like_post_fk IN ({placeholders})
            """
            cursor.execute(q, (current_user_pk, *post_pks))
            rows = cursor.fetchall()
            liked_post_pks = {row["like_post_fk"] for row in rows}

        for t in tweets:
            t["is_liked"] = t["post_pk"] in liked_post_pks
            if "comments_count" not in t:
                t["comments_count"] = 0

        # 4) Followers / following counts
        q = "SELECT COUNT(*) AS c FROM follows WHERE follower_fk = %s"
        cursor.execute(q, (profile_user_pk,))
        following_count = cursor.fetchone()["c"]

        q = "SELECT COUNT(*) AS c FROM follows WHERE followee_fk = %s"
        cursor.execute(q, (profile_user_pk,))
        followers_count = cursor.fetchone()["c"]

        # 5) Is current user following this profile?
        is_following = False
        if current_user_pk != profile_user_pk:
            q = """
                SELECT 1
                FROM follows
                WHERE follower_fk = %s AND followee_fk = %s
                LIMIT 1
            """
            cursor.execute(q, (current_user_pk, profile_user_pk))
            row = cursor.fetchone()
            is_following = bool(row)

        return render_template(
            "user_profile.html",
            profile_user=profile_user,
            tweets=tweets,
            followers_count=followers_count,
            following_count=following_count,
            is_following=is_following,
            user=current_user
        )

    except Exception as ex:
        ic("VIEW USER PROFILE ERROR", ex)
        return "error", 500
    finally:
        if "cursor" in locals():
            cursor.close()
        if "db" in locals():
            db.close()
