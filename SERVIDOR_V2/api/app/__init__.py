import pymysql
from flask import Flask, jsonify

from .db import close_db
from .routes.agents import agents_bp
from .routes.tasks import tasks_bp


def create_app():
    app = Flask(__name__)

    app.teardown_appcontext(close_db)
    app.register_blueprint(agents_bp)
    app.register_blueprint(tasks_bp)

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({
            "ok": False,
            "error": "Endpoint no encontrado. Revisa la URL y el metodo HTTP.",
        }), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        return jsonify({
            "ok": False,
            "error": "Metodo HTTP no permitido para este endpoint.",
        }), 405

    @app.errorhandler(Exception)
    def handle_exception(e):
        if isinstance(e, pymysql.OperationalError):
            return jsonify({
                "ok": False,
                "error": "Error de conexion con la base de datos. El servidor MariaDB puede estar caido.",
                "detalle": str(e),
            }), 503
        return jsonify({
            "ok": False,
            "error": "Error interno inesperado en el servidor.",
            "detalle": str(e),
        }), 500

    return app
