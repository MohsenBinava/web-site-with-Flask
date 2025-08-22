import os
from datetime import datetime
from flask import Flask, render_template, request, flash, redirect, url_for, session, jsonify
from flask_wtf import FlaskForm, CSRFProtect
from wtforms import StringField, TextAreaField, SubmitField, PasswordField
from wtforms.validators import DataRequired, Email, Length, EqualTo
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Mail, Message as MailMessage
from werkzeug.utils import secure_filename

# ------------------- تنظیمات اپلیکیشن -------------------
app = Flask(__name__)
app.secret_key = "mohsen-secret-key"

# SQLite فعلا؛ بعدا می‌توانی به MySQL تغییر بدهی
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///site.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# آپلود
app.config['UPLOAD_FOLDER'] = os.path.join("static", "uploads")
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

# ایمیل (در صورت نیاز)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'mohsenprogramer1@gmail.com'
app.config['MAIL_PASSWORD'] = '137611Sf'
app.config['MAIL_DEFAULT_SENDER'] = 'mohsenprogramer1@gmail.com'

db = SQLAlchemy(app)
mail = Mail(app)
csrf = CSRFProtect(app)

# ------------------- مدل‌ها -------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

    def set_password(self, password): self.password_hash = generate_password_hash(password)
    def check_password(self, password): return check_password_hash(self.password_hash, password)

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Post(db.Model):
    __tablename__ = "post"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    views = db.Column(db.Integer, default=0)
    images = db.relationship('PostImage', backref='post', lazy=True, cascade="all, delete-orphan")
    comments = db.relationship('Comment', backref='post', lazy=True, cascade="all, delete-orphan")
    reactions = db.relationship('Reaction', backref='post', lazy=True, cascade="all, delete-orphan")

class PostImage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(200), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False)

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_name = db.Column(db.String(50), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False)

class Reaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(10), nullable=False)  # like, dislike, heart
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False)

# ------------------- فرم‌ها -------------------
class ContactForm(FlaskForm):
    name = StringField("نام", validators=[DataRequired(), Length(min=2, max=50)])
    email = StringField("ایمیل", validators=[DataRequired(), Email()])
    message = TextAreaField("پیام", validators=[DataRequired(), Length(min=10)])
    submit = SubmitField("ارسال")

class RegistrationForm(FlaskForm):
    username = StringField("نام کاربری", validators=[DataRequired(), Length(min=2, max=50)])
    email = StringField("ایمیل", validators=[DataRequired(), Email()])
    password = PasswordField("رمز عبور", validators=[DataRequired(), Length(min=6)])
    confirm = PasswordField("تکرار رمز عبور", validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField("ثبت نام")

class UserLoginForm(FlaskForm):
    email = StringField("ایمیل", validators=[DataRequired(), Email()])
    password = PasswordField("رمز عبور", validators=[DataRequired()])
    submit = SubmitField("ورود")

class AdminLoginForm(FlaskForm):
    username = StringField("نام کاربری", validators=[DataRequired()])
    password = PasswordField("رمز عبور", validators=[DataRequired()])
    submit = SubmitField("ورود")

class PostForm(FlaskForm):
    title = StringField("عنوان", validators=[DataRequired(), Length(min=2, max=100)])
    content = TextAreaField("محتوا", validators=[DataRequired(), Length(min=10)])
    submit = SubmitField("ثبت")

class CommentForm(FlaskForm):
    content = TextAreaField("نظر شما", validators=[DataRequired(), Length(min=2)])
    submit = SubmitField("ارسال نظر")

# ------------------- کمکی -------------------
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

# ------------------- مسیرهای عمومی -------------------
@app.context_processor
def inject_now():
    return {"current_year": datetime.utcnow().year}

@app.route("/")
def home():
    posts = Post.query.order_by(Post.created_at.desc()).all()
    # برای سایدبار
    most_viewed = Post.query.order_by(Post.views.desc()).limit(5).all()
    latest_posts = Post.query.order_by(Post.created_at.desc()).limit(5).all()
    return render_template("home.html", posts=posts, most_viewed=most_viewed, latest_posts=latest_posts)

@app.route("/post/<int:post_id>", methods=["GET", "POST"])
def view_post(post_id):
    post = Post.query.get_or_404(post_id)
    # افزایش بازدید
    post.views = (post.views or 0) + 1
    db.session.commit()

    form = CommentForm()
    if form.validate_on_submit():
        comment = Comment(
            user_name=session.get("username", "مهمان"),
            content=form.content.data,
            post_id=post.id
        )
        db.session.add(comment)
        db.session.commit()
        flash("نظر شما ثبت شد ✅", "success")
        return redirect(url_for("view_post", post_id=post.id))

    # شمارش واکنش‌ها
    likes = Reaction.query.filter_by(post_id=post.id, type="like").count()
    dislikes = Reaction.query.filter_by(post_id=post.id, type="dislike").count()
    hearts = Reaction.query.filter_by(post_id=post.id, type="heart").count()

    # سایدبار
    most_viewed = Post.query.order_by(Post.views.desc()).limit(5).all()
    latest_posts = Post.query.order_by(Post.created_at.desc()).limit(5).all()

    return render_template(
        "view_post.html",
        post=post, form=form,
        likes=likes, dislikes=dislikes, hearts=hearts,
        most_viewed=most_viewed, latest_posts=latest_posts
    )

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact", methods=["GET", "POST"])
def contact():
    form = ContactForm()
    if form.validate_on_submit():
        new_msg = Message(name=form.name.data, email=form.email.data, message=form.message.data)
        db.session.add(new_msg)
        db.session.commit()
        try:
            mail.send(MailMessage(
                subject=f"پیام جدید از {form.name.data}",
                recipients=['mohsenprogramer1@gmail.com'],
                body=f"نام: {form.name.data}\nایمیل: {form.email.data}\nپیام:\n{form.message.data}"
            ))
        except Exception as e:
            print("ارسال ایمیل با خطا مواجه شد:", e)
        flash("پیام شما با موفقیت ارسال شد ✅", "success")
        return redirect(url_for("home"))
    return render_template("contact.html", form=form)

# ------------------- احراز هویت کاربر -------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash("ایمیل قبلا ثبت شده ❌", "danger")
            return redirect(url_for("register"))
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash("ثبت نام با موفقیت انجام شد ✅", "success")
        return redirect(url_for("user_login"))
    return render_template("register.html", form=form)

@app.route("/login", methods=["GET", "POST"])
def user_login():
    form = UserLoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data):
            session["user_id"] = user.id
            session["username"] = user.username
            session["is_admin"] = user.is_admin
            flash(f"خوش آمدی {user.username} ✅", "success")
            return redirect(url_for("home"))
        else:
            flash("ایمیل یا رمز عبور اشتباه ❌", "danger")
    return render_template("login.html", form=form)

@app.route("/logout")
def user_logout():
    session.clear()
    flash("از حساب خود خارج شدی 👋", "info")
    return redirect(url_for("home"))

# ------------------- ادمین -------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    form = AdminLoginForm()
    if form.validate_on_submit():
        # ساده: یوزر/پسورد ثابت. بعدا می‌تونی به User.is_admin وصل کنی.
        if form.username.data == "admin" and form.password.data == "1234":
            session["admin"] = True
            flash("خوش اومدی ادمین ✅", "success")
            return redirect(url_for("admin_dashboard"))
        else:
            flash("نام کاربری یا رمز اشتباهه ❌", "danger")
    return render_template("admin_login.html", form=form)

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    flash("از پنل خارج شدی 👋", "info")
    return redirect(url_for("admin_login"))

@app.route("/admin/dashboard")
def admin_dashboard():
    if not session.get("admin"):
        flash("اول باید وارد بشی ❌", "danger")
        return redirect(url_for("admin_login"))
    posts = Post.query.order_by(Post.created_at.desc()).all()
    messages = Message.query.order_by(Message.created_at.desc()).all()
    comments_count = Comment.query.count()
    reactions_count = Reaction.query.count()
    return render_template("admin_dashboard.html",
                           posts=posts, messages=messages,
                           comments_count=comments_count, reactions_count=reactions_count)

@app.route("/admin/messages")
def view_messages():
    if not session.get("admin"):
        flash("اول باید وارد بشی ❌", "danger")
        return redirect(url_for("admin_login"))
    messages = Message.query.order_by(Message.created_at.desc()).all()
    return render_template("view_messages.html", messages=messages)

@app.route("/admin/delete_message/<int:msg_id>")
def delete_message(msg_id):
    if not session.get("admin"):
        flash("اول باید وارد بشی ❌", "danger")
        return redirect(url_for("admin_login"))
    msg = Message.query.get_or_404(msg_id)
    db.session.delete(msg)
    db.session.commit()
    flash("پیام حذف شد ✅", "success")
    return redirect(url_for("view_messages"))

@app.route("/admin/add_post", methods=["GET", "POST"])
def add_post():
    if not session.get("admin"):
        flash("اول باید وارد بشی ❌", "danger")
        return redirect(url_for("admin_login"))
    form = PostForm()
    if form.validate_on_submit():
        post = Post(title=form.title.data, content=form.content.data)
        db.session.add(post)
        db.session.commit()
        # ذخیره تصاویر
        files = request.files.getlist("images")
        for file in files:
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
                db.session.add(PostImage(filename=filename, post_id=post.id))
        db.session.commit()
        flash("پست جدید اضافه شد ✅", "success")
        return redirect(url_for("admin_dashboard"))
    return render_template("add_post.html", form=form)

@app.route("/admin/edit_post/<int:post_id>", methods=["GET", "POST"])
def edit_post(post_id):
    if not session.get("admin"):
        flash("اول باید وارد بشی ❌", "danger")
        return redirect(url_for("admin_login"))
    post = Post.query.get_or_404(post_id)
    form = PostForm(obj=post)
    if form.validate_on_submit():
        post.title = form.title.data
        post.content = form.content.data
        db.session.commit()
        # تصاویر جدید
        files = request.files.getlist("images")
        for file in files:
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
                db.session.add(PostImage(filename=filename, post_id=post.id))
        db.session.commit()
        flash("پست ویرایش شد ✅", "success")
        return redirect(url_for("admin_dashboard"))
    return render_template("edit_post.html", form=form, post=post)

@app.route("/admin/delete_post/<int:post_id>")
def delete_post(post_id):
    if not session.get("admin"):
        flash("اول باید وارد بشی ❌", "danger")
        return redirect(url_for("admin_login"))
    post = Post.query.get_or_404(post_id)
    db.session.delete(post)
    db.session.commit()
    flash("پست حذف شد ✅", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/comments")
def list_comments():
    if not session.get("admin"):
        flash("اول باید وارد بشی ❌", "danger")
        return redirect(url_for("admin_login"))
    comments = Comment.query.order_by(Comment.created_at.desc()).all()
    return render_template("list_comments.html", comments=comments)

@app.route("/admin/reactions")
def list_reactions():
    if not session.get("admin"):
        flash("اول باید وارد بشی ❌", "danger")
        return redirect(url_for("admin_login"))
    reactions = Reaction.query.order_by(Reaction.id.desc()).all()
    return render_template("list_reactions.html", reactions=reactions)

# ------------------- واکنش‌ها (AJAX) -------------------
@app.post("/react/<int:post_id>/<string:rtype>")
@csrf.exempt  # اگر خواستی CSRF را برای این endpoint برداری. در صورت نیاز می‌توانی حذف کنی و توکن بفرستی.
def react(post_id, rtype):
    if rtype not in {"like", "dislike", "heart"}:
        return jsonify({"ok": False, "error": "bad type"}), 400
    post = Post.query.get_or_404(post_id)
    reaction = Reaction(type=rtype, user_id=session.get("user_id"), post_id=post.id)
    db.session.add(reaction)
    db.session.commit()
    counts = {
        "like": Reaction.query.filter_by(post_id=post.id, type="like").count(),
        "dislike": Reaction.query.filter_by(post_id=post.id, type="dislike").count(),
        "heart": Reaction.query.filter_by(post_id=post.id, type="heart").count(),
    }
    return jsonify({"ok": True, "counts": counts})

# ------------------- اجرای برنامه -------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
