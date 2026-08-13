from flask import Flask
from .db import init_db
from .routes import bp
from .process_routes import bp_process as process_bp
import os

def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config['SECRET_KEY'] = 'change-me'
    app.config['DB_PATH'] = os.path.join(app.instance_path, 'app.db')
    os.makedirs(app.instance_path, exist_ok=True)
    init_db(app)
    app.register_blueprint(bp)
    app.register_blueprint(process_bp)
    return app