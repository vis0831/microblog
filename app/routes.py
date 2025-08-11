from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_user, logout_user, current_user, login_required
from app import db
from app.models import User, Post, Tag, Comment
from app.forms import LoginForm, SignupForm, PostForm, CommentForm
import markdown
from markupsafe import Markup
from datetime import datetime

main = Blueprint('main', __name__)

# -------------------------
# Home Page with Pagination
# -------------------------
@main.route('/')
@main.route('/page/<int:page>')
def index():
    page = request.args.get('page', 1, type=int)
    pagination = Post.query.order_by(Post.timestamp.desc()).paginate(
        page=page, per_page=5, error_out=False
    )
    posts = pagination.items
    return render_template('index.html', posts=posts, pagination=pagination)

# -------------------
# View Posts by Tag
# -------------------
@main.route('/tag/<string:tag_name>')
def tag_filter(tag_name):
    tag = Tag.query.filter_by(name=tag_name).first_or_404()
    posts = tag.posts
    for post in posts:
        post.content_html = Markup(markdown.markdown(post.content))
    return render_template('index.html', posts=posts, tag=tag)

# -------------------
# Search
# -------------------
@main.route('/search', methods=['GET'])
def search():
    query = request.args.get('q', '', type=str)
    if query:
        posts = Post.query.filter(
            (Post.title.ilike(f'%{query}%')) | (Post.content.ilike(f'%{query}%'))
        ).all()
    else:
        posts = Post.query.all()
    return render_template('index.html', posts=posts, search_query=query)

# -------------------
# Login
# -------------------
@main.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user is None or not user.check_password(form.password.data):
            flash("Invalid username or password")
            return redirect(url_for("main.login"))
        login_user(user)
        return redirect(url_for("main.index"))
    return render_template("login.html", form=form)

# -------------------
# Signup
# -------------------
@main.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    form = SignupForm()
    if form.validate_on_submit():
        existing_user = User.query.filter_by(username=form.username.data).first()
        if existing_user:
            flash("Username already taken. Please choose a different one.")
            return redirect(url_for("main.signup"))
        try:
            user = User(username=form.username.data, email=form.email.data)
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.commit()
            flash("Registration successful. Please log in.")
            return redirect(url_for("main.login"))
        except Exception as e:
            db.session.rollback()
            flash(f"Error during signup: {str(e)}")
            return redirect(url_for("main.signup"))
    return render_template("signup.html", form=form)

# -------------------
# Logout
# -------------------
@main.route("/logout")
def logout():
    logout_user()
    return redirect(url_for("main.index"))

# -------------------
# Profile
# -------------------
@main.route('/profile')
@login_required
def profile():
    user_posts = Post.query.filter_by(user_id=current_user.id).order_by(Post.timestamp.desc()).all()
    return render_template('profile.html', user=current_user, posts=user_posts)

# -------------------
# Create Post (HTML Form)
# -------------------
@main.route('/create', methods=['GET', 'POST'])
@login_required
def create_post():
    form = PostForm()
    if form.validate_on_submit():
        post = Post(title=form.title.data, content=form.content.data, author=current_user)
        tag_names = [t.strip() for t in form.tags.data.split(',')] if form.tags.data else []
        tags = []
        for name in tag_names:
            if name:
                tag = Tag.query.filter_by(name=name).first()
                if not tag:
                    tag = Tag(name=name)
                    db.session.add(tag)
                tags.append(tag)
        post.tags = tags
        db.session.add(post)
        db.session.commit()
        flash('Post created successfully!')
        return redirect(url_for('main.index'))
    return render_template('post_form.html', form=form, title='Create Post')

# -------------------
# Edit Post
# -------------------
@main.route('/edit/<int:post_id>', methods=['GET', 'POST'])
@login_required
def edit_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.author != current_user:
        flash("You can't edit this post.")
        return redirect(url_for('main.index'))
    form = PostForm(obj=post)
    if form.validate_on_submit():
        post.title = form.title.data
        post.content = form.content.data
        tag_names = [t.strip() for t in form.tags.data.split(',')] if form.tags.data else []
        tags = []
        for name in tag_names:
            if name:
                tag = Tag.query.filter_by(name=name).first()
                if not tag:
                    tag = Tag(name=name)
                    db.session.add(tag)
                tags.append(tag)
        post.tags = tags
        db.session.commit()
        flash('Post updated successfully!')
        return redirect(url_for('main.index'))
    form.tags.data = ', '.join([tag.name for tag in post.tags])
    return render_template('post_form.html', form=form, title='Edit Post')

# -------------------
# Delete Post
# -------------------
@main.route('/delete/<int:post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.author != current_user:
        flash("You can't edit this post.")
        return redirect(url_for('main.index'))
    db.session.delete(post)
    db.session.commit()
    flash('Post deleted successfully!')
    return redirect(url_for("main.index"))

# -------------------
# Post Detail with Comments
# -------------------
@main.route('/post/<int:post_id>')
def post_detail(post_id):
    post = Post.query.get_or_404(post_id)
    form = CommentForm()
    comments = post.comments.order_by(Comment.timestamp.desc()).all()
    return render_template('post_detail.html', post=post, form=form, comments=comments)


@main.route('/post/<int:post_id>/add_comment', methods=['POST'])
@login_required
def add_comment(post_id):
    post = Post.query.get_or_404(post_id)
    form = CommentForm()
    if form.validate_on_submit():
        comment = Comment(body=form.body.data, author=current_user, post=post)
        db.session.add(comment)
        db.session.commit()
        flash('Comment added successfully!')
    return redirect(url_for('main.post_detail', post_id=post_id))

# -------------------------
# REST API Endpoints (JSON)
# -------------------------
@main.route('/api/posts', methods=['GET'])
def get_posts():
    posts = Post.query.all()
    return jsonify([post.to_dict() for post in posts])

@main.route('/api/posts', methods=['POST'])
def api_create_post():
    data = request.get_json()
    if not data or not all(k in data for k in ('title', 'content')):
        return jsonify({'error': 'Missing data'}), 400
    user = User.query.first()  # TEMP: Use first user; update with auth later
    post = Post(title=data['title'], content=data['content'], author=user)
    tag_names = data.get('tags', [])
    for name in tag_names:
        tag = Tag.query.filter_by(name=name).first()
        if not tag:
            tag = Tag(name=name)
            db.session.add(tag)
        post.tags.append(tag)
    db.session.add(post)
    db.session.commit()
    return jsonify(post.to_dict()), 201

# -------------------
# Test Page
# -------------------
@main.route('/test')
def test_page():
    return render_template('test.html')