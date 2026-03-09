from flask import Flask, jsonify, request, render_template
from flask_sqlalchemy import SQLAlchemy
from apscheduler.schedulers.background import BackgroundScheduler
from models import db, User, UserSession, Task
from docker_manager import DockerManager
import os

def create_app():
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///platform.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SECRET_KEY'] = 'dev_secret_key'

    db.init_app(app)
    docker_mgr = DockerManager()

    # Scheduler for background cleanup
    scheduler = BackgroundScheduler()
    scheduler.add_job(func=docker_mgr.cleanup_old_containers, trigger="interval", minutes=30)
    scheduler.start()

    with app.app_context():
        db.create_all()

    @app.route('/')
    def index():
        return render_template('index.html')

    @app.route('/favicon.ico')
    def favicon():
        return '', 204

    @app.route('/session/start', methods=['POST'])
    def start_session():
        user_id = request.json.get('user_id')
        db_type = request.json.get('db_type', 'postgres')
        
        session_data = docker_mgr.start_session(user_id, db_type)
        if session_data:
            new_session = UserSession(
                user_id=user_id,
                container_id=session_data['container_id'],
                db_type=session_data['db_type'],
                port=session_data['port']
            )
            db.session.add(new_session)
            db.session.commit()
            return jsonify({
                "status": "success",
                "message": f"Started {db_type} session on port {session_data['port']}",
                "port": session_data['port']
            })
        return jsonify({"status": "error", "message": "Failed to start session"}), 500

    @app.route('/session/stop', methods=['POST'])
    def stop_session():
        user_id = request.json.get('user_id')
        active_session = UserSession.query.filter_by(user_id=user_id, is_active=True).first()
        
        if active_session:
            success = docker_mgr.stop_session(active_session.container_id)
            if success:
                active_session.is_active = False
                db.session.commit()
                return jsonify({"status": "success", "message": "Session stopped"})
        
        return jsonify({"status": "error", "message": "No active session found"}), 404

    @app.route('/status', methods=['GET'])
    def get_status():
        sessions = UserSession.query.filter_by(is_active=True).all()
        return jsonify([{
            "user_id": s.user_id,
            "db_type": s.db_type,
            "port": s.port,
            "start_time": s.start_time.isoformat()
        } for s in sessions])

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=5000)
