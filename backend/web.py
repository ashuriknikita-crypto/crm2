from flask import Blueprint, render_template, redirect, url_for, make_response, g

web_bp = Blueprint("web", __name__)


@web_bp.route("/login")
def login_page():
    return render_template("login.html")


@web_bp.route("/register")
def register_page():
    return render_template("register.html")


@web_bp.route("/logout", methods=["POST"])
def logout_page():
    resp = make_response(redirect(url_for("index")))
    resp.set_cookie("access_token", "", expires=0, samesite="Lax")
    return resp


@web_bp.route("/admin")
def admin_page():
    return render_template("admin.html")