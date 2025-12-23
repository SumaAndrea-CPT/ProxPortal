from flask import Blueprint
from flask import render_template

app = Blueprint('default', __name__)

@app.route('/')
def home():
    return render_template('home.html')