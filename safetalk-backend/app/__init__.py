from flask import Flask
from flask_pymongo import PyMongo
from flask_cors import CORS

# ✅ Initialize PyMongo globally
mongo = PyMongo()

def create_app():
    app = Flask(__name__)

    # ✅ Use your MongoDB Atlas connection string
    app.config["MONGO_URI"] = (
        "mongodb+srv://safetalkadmin:safeadmin@cluster0.opzcyxq.mongodb.net/"
        "safedatabase?retryWrites=true&w=majority&appName=Cluster0"
    )

    # ✅ Initialize PyMongo
    mongo.init_app(app)

    # ✅ Enable CORS (allow React frontend)
    CORS(app)

    # ✅ Register routes
    from app.routes import bp
    app.register_blueprint(bp)

    from . import routes 

    return app

__all__ = ["mongo", "create_app"]
