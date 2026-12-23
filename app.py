from datetime import date, datetime

from flask import Flask, flash, redirect, render_template, request, url_for
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-before-deploying"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///lessons.db"
db = SQLAlchemy(app)

# Link table: one lesson can have many themes, one theme can have many lessons
lesson_themes = db.Table(
    "lesson_themes",
    db.Column("lesson_id", db.Integer, db.ForeignKey("lesson.id"), primary_key=True),
    db.Column("theme_id", db.Integer, db.ForeignKey("theme.id"), primary_key=True),
)


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(20), default="Active")
    lessons = db.relationship(
        "Lesson", backref="project", cascade="all, delete-orphan"
    )


class Lesson(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    lesson_type = db.Column(db.String(20), nullable=False)  # Went well / Went badly
    impact = db.Column(db.Integer, default=3)  # 1 (low) to 5 (high)
    date_logged = db.Column(db.Date, default=date.today)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    themes = db.relationship("Theme", secondary=lesson_themes, backref="lessons")


class Theme(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)


with app.app_context():
    db.create_all()


def parse_date(value):
    """Turn a form date string (YYYY-MM-DD) into a date, or None if empty."""
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d").date()


@app.route("/")
@app.route("/projects")
def list_projects():
    projects = Project.query.order_by(Project.name).all()
    return render_template("projects.html", projects=projects)


@app.route("/projects/add", methods=["GET", "POST"])
def add_project():
    if request.method == "POST":
        name = request.form["name"].strip()
        if not name:
            flash("Project name is required.", "danger")
            return render_template(
                "project_form.html", project=None, heading="Add project"
            )
        project = Project(
            name=name,
            description=request.form["description"].strip(),
            start_date=parse_date(request.form["start_date"]),
            end_date=parse_date(request.form["end_date"]),
            status=request.form["status"],
        )
        db.session.add(project)
        db.session.commit()
        flash("Project added.", "success")
        return redirect(url_for("list_projects"))
    return render_template("project_form.html", project=None, heading="Add project")


@app.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
def edit_project(project_id):
    project = db.get_or_404(Project, project_id)
    if request.method == "POST":
        name = request.form["name"].strip()
        if not name:
            flash("Project name is required.", "danger")
            return render_template(
                "project_form.html", project=project, heading="Edit project"
            )
        project.name = name
        project.description = request.form["description"].strip()
        project.start_date = parse_date(request.form["start_date"])
        project.end_date = parse_date(request.form["end_date"])
        project.status = request.form["status"]
        db.session.commit()
        flash("Project updated.", "success")
        return redirect(url_for("list_projects"))
    return render_template("project_form.html", project=project, heading="Edit project")


@app.route("/projects/<int:project_id>/delete", methods=["POST"])
def delete_project(project_id):
    project = db.get_or_404(Project, project_id)
    db.session.delete(project)
    db.session.commit()
    flash("Project deleted.", "success")
    return redirect(url_for("list_projects"))


if __name__ == "__main__":
    app.run(debug=True)