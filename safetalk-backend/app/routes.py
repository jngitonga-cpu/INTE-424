from flask import Blueprint, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from app import mongo
from datetime import datetime
from bson import ObjectId
from flask_cors import CORS


bp = Blueprint("routes", __name__)

@bp.route("/")
def home():
    return jsonify({"message": "SafeTalk backend is running!"}), 200

@bp.route("/api/test", methods=["GET"])
def test():
    return jsonify({"status": "success", "msg": "Test route working"}), 200

# ✅ Register user
@bp.route("/api/register", methods=["POST"])
def register():
    data = request.get_json()
    nickname = data.get("nickname")
    password = data.get("password")

    if not nickname or not password:
        return jsonify({"error": "Nickname and password required"}), 400

    existing_user = mongo.db.safecollection.find_one({"nickname": nickname})
    if existing_user:
        return jsonify({"error": "Nickname already exists"}), 409

    hashed_pw = generate_password_hash(password)
    mongo.db.safecollection.insert_one({
        "nickname": nickname,
        "password": hashed_pw
    })
    return jsonify({"message": "User registered successfully!"}), 201


# ✅ Login user
@bp.route("/api/login", methods=["POST"])
def login():
    data = request.get_json()
    nickname = data.get("nickname")
    password = data.get("password")

    user = mongo.db.safecollection.find_one({"nickname": nickname})
    if not user or not check_password_hash(user["password"], password):
        return jsonify({"error": "Invalid nickname or password"}), 401

    return jsonify({"message": "Login successful", "nickname": nickname}), 200

@bp.route('/api/confessions', methods=['POST'])
def post_confession():
    try:
        data = request.get_json()
        print("🟢 Received POST request with data:", data)

        text = data.get('text')
        nickname = data.get('nickname')

        if not text:
            return jsonify({"error": "Confession text is required"}), 400

        if not nickname:
            nickname = "Anonymous"

        mongo.db.confessions.insert_one({
            "nickname": nickname,
            "text": text
        })

        print(f"✅ Saved confession by: {nickname}")
        return jsonify({"message": f"Confession posted successfully by {nickname}!"}), 201

    except Exception as e:
        print("❌ ERROR posting confession:", e)
        return jsonify({"error": "Internal server error", "details": str(e)}), 500



@bp.route('/api/confessions', methods=['GET'])
def get_confessions():
    confessions = list(mongo.db.confessions.find())
    for c in confessions:
        c["_id"] = str(c["_id"])
        c["replies"] = c.get("replies", [])
    return jsonify(confessions)

from bson import ObjectId

@bp.route('/api/confessions/<confession_id>/react', methods=['POST'])
def react_to_confession(confession_id):
    try:
        data = request.get_json()
        emoji = data.get('emoji')  # e.g. 'likes', 'hugs', 'strength', 'uplift'

        if emoji not in ['likes', 'hugs', 'strength', 'uplift']:
            return jsonify({"error": "Invalid reaction type"}), 400

        confession = mongo.db.confessions.find_one({"_id": ObjectId(confession_id)})
        if not confession:
            return jsonify({"error": "Confession not found"}), 404

        # Increment the selected reaction
        mongo.db.confessions.update_one(
            {"_id": ObjectId(confession_id)},
            {"$inc": {emoji: 1}}
        )

        return jsonify({"message": "Reaction added successfully!"}), 200

    except Exception as e:
        print("❌ ERROR adding reaction:", e)
        return jsonify({"error": str(e)}), 500


# ✅ Add reply to a confession

@bp.route("/api/confessions/<id>/reply", methods=["POST"])
def reply_to_confession(id):
    data = request.get_json()
    reply_text = data.get("text")
    nickname = data.get("nickname", "Anonymous")

    if not reply_text:
        return jsonify({"error": "Reply text required"}), 400

    mongo.db.confessions.update_one(
        {"_id": ObjectId(id)},
        {"$push": {"replies": {"nickname": nickname, "text": reply_text}}}
    )

    return jsonify({"message": "Reply added"}), 201

# 🪶 Journal routes
from datetime import datetime
from bson import ObjectId

@bp.route("/api/journal", methods=["POST"])
def add_journal_entry():
    data = request.get_json()
    nickname = data.get("nickname")
    entry_text = data.get("entry")

    if not nickname or not entry_text:
        return jsonify({"error": "Nickname and entry are required"}), 400

    journal_entry = {
        "nickname": nickname,
        "entry": entry_text,
        "created_at": datetime.utcnow()
    }

    mongo.db.journal.insert_one(journal_entry)
    return jsonify({
        "message": "Journal entry saved successfully",
        "entry": {
            "nickname": nickname,
            "entry": entry_text,
            "created_at": journal_entry["created_at"].isoformat()
        }
    }), 201


@bp.route("/api/journal/<nickname>", methods=["GET"])
def get_journal_entries(nickname):
    entries = list(mongo.db.journal.find({"nickname": nickname}).sort("created_at", -1))
    for e in entries:
        e["_id"] = str(e["_id"])
        # Convert datetime to string for frontend readability
        e["created_at"] = e["created_at"].isoformat() if "created_at" in e else None
    return jsonify(entries), 200


@bp.route("/api/journal/<entry_id>", methods=["DELETE"])
def delete_journal_entry(entry_id):
    result = mongo.db.journal.delete_one({"_id": ObjectId(entry_id)})
    if result.deleted_count == 0:
        return jsonify({"error": "Entry not found"}), 404
    return jsonify({"message": "Entry deleted successfully"}), 200


from datetime import datetime
from bson import ObjectId

# ✅ Flag a reply for admin review
@bp.route("/api/replies/<confession_id>/<int:reply_index>/report", methods=["POST"])
def report_reply(confession_id, reply_index):
    try:
        data = request.get_json()
        nickname = data.get("nickname", "Anonymous")

        # Find the specific confession
        confession = mongo.db.confessions.find_one({"_id": ObjectId(confession_id)})
        if not confession:
            return jsonify({"error": "Confession not found"}), 404

        # Ensure the reply exists
        replies = confession.get("replies", [])
        if reply_index < 0 or reply_index >= len(replies):
            return jsonify({"error": "Invalid reply index"}), 400

        reply = replies[reply_index]

        # Store report in a new collection for admin review
        mongo.db.reports.insert_one({
            "confession_id": confession_id,
            "reply_index": reply_index,
            "reply_text": reply.get("text"),
            "reply_author": reply.get("nickname", "Anonymous"),
            "reported_by": nickname,
            "timestamp": datetime.utcnow(),
            "status": "Pending Review"
        })

        print(f"🚩 Reply reported by {nickname} (confession {confession_id})")
        return jsonify({"message": "Reply reported successfully"}), 201

    except Exception as e:
        print("❌ Error reporting reply:", e)
        return jsonify({"error": "Internal server error", "details": str(e)}), 500

# ✅ Fetch all reports (for admin dashboard)
@bp.route("/api/reports", methods=["GET"])
def get_reports():
    reports = list(mongo.db.reports.find().sort("timestamp", -1))
    for r in reports:
        r["_id"] = str(r["_id"])
    return jsonify(reports), 200


# ✅ Admin deletes a flagged reply and closes report
@bp.route("/api/reports/<report_id>/delete-reply", methods=["DELETE"])
def delete_flagged_reply(report_id):
    try:
        report = mongo.db.reports.find_one({"_id": ObjectId(report_id)})
        if not report:
            return jsonify({"error": "Report not found"}), 404

        confession_id = report["confession_id"]
        reply_index = report["reply_index"]

        # Fetch confession
        confession = mongo.db.confessions.find_one({"_id": ObjectId(confession_id)})
        if not confession:
            return jsonify({"error": "Confession not found"}), 404

        replies = confession.get("replies", [])
        if reply_index < 0 or reply_index >= len(replies):
            return jsonify({"error": "Invalid reply index"}), 400

        # Remove the reply from the list
        replies.pop(reply_index)

        # Update confession in database
        mongo.db.confessions.update_one(
            {"_id": ObjectId(confession_id)},
            {"$set": {"replies": replies}}
        )

        # Mark report as resolved
        mongo.db.reports.update_one(
            {"_id": ObjectId(report_id)},
            {"$set": {"status": "Resolved - Reply Deleted"}}
        )

        return jsonify({"message": "Reply deleted and report closed"}), 200

    except Exception as e:
        print("❌ Error deleting flagged reply:", e)
        return jsonify({"error": str(e)}), 500


# ✅ Admin dismisses report without deleting reply
@bp.route("/api/reports/<report_id>/dismiss", methods=["POST"])
def dismiss_report(report_id):
    result = mongo.db.reports.update_one(
        {"_id": ObjectId(report_id)},
        {"$set": {"status": "Dismissed by Admin"}}
    )
    if result.matched_count == 0:
        return jsonify({"error": "Report not found"}), 404

    return jsonify({"message": "Report dismissed"}), 200
