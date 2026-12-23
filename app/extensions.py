"""Shared Flask extension instances.

We create extensions here *without* binding them to a specific app.
Then `create_app()` in `app/__init__.py` attaches them using `init_app(app)`.
This pattern avoids circular imports in larger Flask projects.
"""

from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()

# Where Flask-Login redirects guests who visit protected pages.
# The "auth.login" route will be added in Phase 1.
login_manager.login_view = "auth.login"
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "warning"
