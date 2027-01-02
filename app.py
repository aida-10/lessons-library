import os
from datetime import date, datetime

from flask import Flask, flash, redirect, render_template, request, url_for
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-key")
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


def seed_sample_data():
    """Add fictional demo data if the database is empty (used on the hosted site)."""
    if Project.query.first():
        return

    themes = {
        name: Theme(name=name)
        for name in ["Communication", "Testing", "Planning", "Deployment"]
    }
    projects = {
        "Customer Portal Upgrade": Project(
            name="Customer Portal Upgrade",
            description="Fictional demo project.",
            status="Completed",
        ),
        "Mobile App Launch": Project(
            name="Mobile App Launch",
            description="Fictional demo project.",
            status="Active",
        ),
        "Data Migration": Project(
            name="Data Migration",
            description="Fictional demo project.",
            status="Completed",
        ),
    }
    samples = [
        ("Customer Portal Upgrade", "Requirements changed late in the project",
         "Went badly", 4, ["Communication", "Planning"]),
        ("Customer Portal Upgrade", "Weekly demos kept the client engaged",
         "Went well", 5, ["Communication"]),
        ("Customer Portal Upgrade", "Deployment checklist was skipped",
         "Went badly", 4, ["Testing", "Planning", "Deployment"]),
        ("Mobile App Launch", "Automated tests caught bugs early",
         "Went well", 5, ["Testing", "Planning"]),
        ("Mobile App Launch", "No time left for user testing",
         "Went badly", 5, ["Testing", "Planning"]),
        ("Mobile App Launch", "Clear release plan agreed upfront",
         "Went well", 4, ["Planning"]),
        ("Data Migration", "Rollback plan saved us during cutover",
         "Went well", 5, ["Planning", "Deployment"]),
        ("Data Migration", "Test data did not match real data",
         "Went badly", 3, ["Testing"]),
        ("Data Migration", "Client not warned about maintenance window",
         "Went badly", 3, ["Communication"]),
        ("Data Migration", "Daily stand-ups sped up decisions",
         "Went well", 2, ["Communication"]),
    ]

    db.session.add_all(list(themes.values()) + list(projects.values()))
    for project_name, title, lesson_type, impact, theme_names in samples:
        db.session.add(
            Lesson(
                title=title,
                lesson_type=lesson_type,
                impact=impact,
                project=projects[project_name],
                themes=[themes[name] for name in theme_names],
            )
        )
    db.session.commit()


with app.app_context():
    db.create_all()
    seed_sample_data()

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

LESSON_TYPES = ["Went well", "Went badly"]


def validate_lesson_form():
    """Return an error message if the lesson form is invalid, otherwise None."""
    if not request.form["title"].strip():
        return "Lesson title is required."
    if not request.form.get("project_id"):
        return "Please choose a project."
    if request.form["lesson_type"] not in LESSON_TYPES:
        return "Please choose a lesson type."
    if request.form["impact"] not in ["1", "2", "3", "4", "5"]:
        return "Impact must be between 1 and 5."
    return None


def fill_lesson_from_form(lesson):
    """Copy the submitted form values onto a lesson object."""
    lesson.title = request.form["title"].strip()
    lesson.description = request.form["description"].strip()
    lesson.lesson_type = request.form["lesson_type"]
    lesson.impact = int(request.form["impact"])
    lesson.project_id = int(request.form["project_id"])
    selected_ids = [int(theme_id) for theme_id in request.form.getlist("theme_ids")]
    lesson.themes = Theme.query.filter(Theme.id.in_(selected_ids)).all()

@app.route("/lessons")
def list_lessons():
    lessons = Lesson.query.order_by(Lesson.date_logged.desc(), Lesson.id.desc()).all()
    return render_template("lessons.html", lessons=lessons)


@app.route("/lessons/add", methods=["GET", "POST"])
def add_lesson():
    projects = Project.query.order_by(Project.name).all()
    themes = Theme.query.order_by(Theme.name).all()
    if not projects:
        flash("Add a project before logging a lesson.", "warning")
        return redirect(url_for("add_project"))
    if request.method == "POST":
        error = validate_lesson_form()
        if error:
            flash(error, "danger")
        else:
            lesson = Lesson()
            fill_lesson_from_form(lesson)
            db.session.add(lesson)
            db.session.commit()
            flash("Lesson added.", "success")
            return redirect(url_for("list_lessons"))
    return render_template(
        "lesson_form.html",
        lesson=None,
        projects=projects,
        themes=themes,
        lesson_types=LESSON_TYPES,
        heading="Log a lesson",
    )


@app.route("/lessons/<int:lesson_id>/edit", methods=["GET", "POST"])
def edit_lesson(lesson_id):
    lesson = db.get_or_404(Lesson, lesson_id)
    projects = Project.query.order_by(Project.name).all()
    themes = Theme.query.order_by(Theme.name).all()
    if request.method == "POST":
        error = validate_lesson_form()
        if error:
            flash(error, "danger")
        else:
            fill_lesson_from_form(lesson)
            db.session.commit()
            flash("Lesson updated.", "success")
            return redirect(url_for("list_lessons"))
    return render_template(
        "lesson_form.html",
        lesson=lesson,
        projects=projects,
        themes=themes,
        lesson_types=LESSON_TYPES,
        heading="Edit lesson",
    )


@app.route("/lessons/<int:lesson_id>/delete", methods=["POST"])
def delete_lesson(lesson_id):
    lesson = db.get_or_404(Lesson, lesson_id)
    db.session.delete(lesson)
    db.session.commit()
    flash("Lesson deleted.", "success")
    return redirect(url_for("list_lessons"))



@app.route("/themes")
def list_themes():
    themes = Theme.query.order_by(Theme.name).all()
    return render_template("themes.html", themes=themes)


@app.route("/themes/add", methods=["GET", "POST"])
def add_theme():
    if request.method == "POST":
        name = request.form["name"].strip()
        if not name:
            flash("Theme name is required.", "danger")
            return render_template("theme_form.html", theme=None, heading="Add theme")
        if Theme.query.filter(db.func.lower(Theme.name) == name.lower()).first():
            flash("That theme already exists.", "danger")
            return render_template("theme_form.html", theme=None, heading="Add theme")
        db.session.add(Theme(name=name))
        db.session.commit()
        flash("Theme added.", "success")
        return redirect(url_for("list_themes"))
    return render_template("theme_form.html", theme=None, heading="Add theme")


@app.route("/themes/<int:theme_id>/edit", methods=["GET", "POST"])
def edit_theme(theme_id):
    theme = db.get_or_404(Theme, theme_id)
    if request.method == "POST":
        name = request.form["name"].strip()
        if not name:
            flash("Theme name is required.", "danger")
            return render_template("theme_form.html", theme=theme, heading="Edit theme")
        duplicate = Theme.query.filter(
            db.func.lower(Theme.name) == name.lower(), Theme.id != theme.id
        ).first()
        if duplicate:
            flash("That theme already exists.", "danger")
            return render_template("theme_form.html", theme=theme, heading="Edit theme")
        theme.name = name
        db.session.commit()
        flash("Theme updated.", "success")
        return redirect(url_for("list_themes"))
    return render_template("theme_form.html", theme=theme, heading="Edit theme")


@app.route("/themes/<int:theme_id>/delete", methods=["POST"])
def delete_theme(theme_id):
    theme = db.get_or_404(Theme, theme_id)
    db.session.delete(theme)
    db.session.commit()
    flash("Theme deleted.", "success")
    return redirect(url_for("list_themes"))

@app.route("/dashboard")
def dashboard():
    """Show simple summary counts for projects, lessons and themes."""
    projects = Project.query.order_by(Project.name).all()
    themes = Theme.query.order_by(Theme.name).all()
    lessons = Lesson.query.all()

    well_count = sum(1 for lesson in lessons if lesson.lesson_type == "Went well")
    badly_count = len(lessons) - well_count

    return render_template(
        "dashboard.html",
        projects=projects,
        themes=themes,
        total_lessons=len(lessons),
        well_count=well_count,
        badly_count=badly_count,
    )

if __name__ == "__main__":
    app.run(debug=True)