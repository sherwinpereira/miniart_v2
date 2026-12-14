from functools import wraps

from flask import abort
from flask_login import current_user, login_required


# Active user access required
def active_user_required(func):

    @wraps(func)
    @login_required
    def decorated_function(*args, **kwargs):

        # Check active user
        if not current_user.is_active:
            abort(403)

        return func(*args, **kwargs)

    return decorated_function

# Administrator access required
def admin_required(func):

    @wraps(func)
    @login_required
    def decorated_function(*args, **kwargs):

        # Check administrator permissions
        if not current_user.is_admin or not current_user.is_active:
            abort(403)

        return func(*args, **kwargs)

    return decorated_function
