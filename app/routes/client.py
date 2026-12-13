from flask import Blueprint, render_template


client = Blueprint('client', __name__)


# Home page
@client.route('/')
def home():
    return render_template(
        'pages/client/home.html'
    )