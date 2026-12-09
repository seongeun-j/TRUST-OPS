
from config import Config
from database.health import check_database_ready
from routes.live import live_bp
from routes.monitor import monitor_bp
from routes.simulation import simulation_bp
from flask import Flask, jsonify, render_template


def create_app():

    app = Flask(__name__)
    app.config.from_object(Config)
    app.register_blueprint(live_bp)
    app.register_blueprint(monitor_bp)
    app.register_blueprint(simulation_bp)
    
    @app.get("/")
    def index():

        return render_template(
            "overview.html",
            active_page="overview",
        )

    @app.get("/incidents")
    def incidents():
        return render_template(
            "incidents.html",
            active_page="incidents",
        )

    @app.get("/records")
    def records():
        return render_template(
            "records.html",
            active_page="records",
        )
    @app.get("/simulation")
    def simulation():
        return render_template(
            "simulation.html",
            active_page="simulation",
        )

    @app.get("/health/live")
    def health_live():
        return jsonify({
            "status": "UP"
        }), 200

    @app.get("/health/ready")
    def health_ready():

        if check_database_ready():

            return jsonify({
                "status": "READY",
                "database": "UP"
            }), 200

        return jsonify({
            "status": "NOT_READY",
            "database": "DOWN"
        }), 503
    
    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=Config.APP_HOST,
        port=Config.APP_PORT,
        debug=Config.DEBUG
    )