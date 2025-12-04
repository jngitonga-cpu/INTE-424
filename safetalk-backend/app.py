from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)


from flask_cors import CORS
CORS(app, resources={r"/api/*": {"origins": "*"}})
