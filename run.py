import os
from dotenv import load_dotenv
from flask import Flask

def create_app():
    load_dotenv()
    app = Flask(__name__, template_folder="app/templates")  # <-- IMPORTANT
    app.config["API_BASE_URL"] = os.getenv("API_BASE_URL", "http://127.0.0.1:5000")

    from app.routes import ui_bp
    app.register_blueprint(ui_bp)
    return app

if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5001, debug=True)
