from flask import Flask, jsonify
from config import Config


def create_app():

    app = Flask(__name__)
    app.config.from_object(Config)

    @app.get("/")
    def index():
        return jsonify({
            "application": Config.APP_NAME,
            "status": "running",
            "message": "Security & Infrastructure Operations"
        })

    @app.get("/health/live")
    def health_live():
        return jsonify({
            "status": "UP"
        }), 200

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=Config.APP_HOST,
        port=Config.APP_PORT,
        debug=Config.DEBUG
    )