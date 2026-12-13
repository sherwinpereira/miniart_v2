from flask import Blueprint, render_template

from ..utils.decorators import active_user_required


dashboard = Blueprint('dashboard', __name__)


# Dashboard page
@dashboard.route('/dashboard')
@active_user_required
def index():
    return render_template(
        'pages/server/dashboard.html'
    )