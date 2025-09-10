from flask import Flask, request, jsonify
from flask_cors import CORS
import pymongo
from bson.objectid import ObjectId

app = Flask(__name__)

############################################
# Enable CORS with default options By default. 
############################################

# This allows all origins (*). If you want to limit it, you can pass extra arguments to CORS()
#CORS(app)  

#Limited CORS version:
# For any routes matching /api/..., allow requests only from http://localhost:3000.
CORS(app, resources={r"/api/*": {"origins": "http://localhost:3000"}})

# Connect to MongoDB
client = pymongo.MongoClient("mongodb://localhost:27017")
db = client["myVueApp"]  # or your chosen name

############################################
# Collections: Convert Mongo _id to string
############################################

put_counter_coll = db["put_counter"]           # for single resource "counter"
post_counters_coll = db["post_counters"]       # for multiple post counters
experiments_coll = db["experiments"]           # for experiments
users_coll = db["users"]                       # for users


############################################
# HELPER: Convert Mongo _id to string
############################################
def serialize_doc(doc):
    """Convert _id to string for JSON, remove any internal fields."""
    doc["id"] = str(doc["_id"])
    del doc["_id"]
    return doc

############################################
# ROUTES: START OF THE ROUTES
############################################

@app.route('/')
def home():
    return "Hello from Flask + MongoDB!"

############################################
# 2) PUT COUNTER ROUTES
############################################
# Single resource, store e.g. { _id: 123..., value: 5 }
# We’ll store exactly one doc in the collection.

@app.route("/api/put_counter", methods=["GET"])
def get_put_counter():
    # Expect a single doc in "put_counter" collection
    doc = put_counter_coll.find_one({})
    if not doc:
        # If none found, default to 0
        return jsonify({"value": 0})
    return jsonify({"value": doc["value"]})


@app.route("/api/put_counter", methods=["PATCH", "PUT"])
def patch_put_counter():
    data = request.json  # expecting { "value": <int> }
    if "value" not in data:
        return jsonify({"error": "No 'value' provided"}), 400

    # Upsert a single doc
    put_counter_coll.update_one(
        {},  # match any doc (we only keep 1 doc here)
        {"$set": {"value": data["value"]}},
        upsert=True
    )
    return jsonify({"message": "Counter updated"}), 200


############################################
# 3) POST COUNTERS ROUTES
############################################
# For multiple records, each with { "datetime": <iso string>, "value": <int> }

@app.route("/api/post_counters", methods=["GET"])
def get_post_counters():
    docs = list(post_counters_coll.find({}))
    # Convert each doc’s _id to "id"
    result = [serialize_doc(d) for d in docs]
    return jsonify(result), 200


@app.route("/api/post_counters", methods=["POST"])
def add_post_counter():
    data = request.json  # e.g. { "datetime": "...", "value": 5 }
    if not data.get("datetime") or "value" not in data:
        return jsonify({"error": "Need 'datetime' and 'value'"}), 400

    insert_result = post_counters_coll.insert_one(data)
    # Return the inserted doc with an id
    data["_id"] = insert_result.inserted_id
    doc = serialize_doc(data)
    return jsonify(doc), 201


@app.route("/api/post_counters/<doc_id>", methods=["DELETE"])
def delete_post_counter(doc_id):
    try:
        post_counters_coll.delete_one({"_id": ObjectId(doc_id)})
        return "", 204
    except:
        return jsonify({"error": "Invalid ID"}), 400


# Optional: Clear all route
@app.route("/api/post_counters", methods=["DELETE"])
def delete_all_post_counters():
    post_counters_coll.delete_many({})
    return jsonify({"message": "All post counters deleted"}), 200


############################################
# 4) EXPERIMENTS ROUTES
############################################
# Full CRUD: GET (all), GET (by ID), POST, PUT, DELETE

@app.route("/api/experiments", methods=["GET"])
def fetch_experiments():
    docs = list(experiments_coll.find({}))
    result = [serialize_doc(d) for d in docs]
    return jsonify(result), 200


@app.route("/api/experiments", methods=["POST"])
def create_experiment():
    data = request.json  # e.g. { "experimentName": "...", "stacks": [...] }
    if not data.get("experimentName"):
        return jsonify({"error": "experimentName is required"}), 400

    insert_result = experiments_coll.insert_one(data)
    data["_id"] = insert_result.inserted_id
    doc = serialize_doc(data)
    return jsonify(doc), 201


@app.route("/api/experiments/<exp_id>", methods=["GET"])
def get_experiment_by_id(exp_id):
    try:
        doc = experiments_coll.find_one({"_id": ObjectId(exp_id)})
        if not doc:
            return jsonify({"error": "Not found"}), 404
        return jsonify(serialize_doc(doc)), 200
    except:
        return jsonify({"error": "Invalid ID"}), 400

@app.route("/api/experiments/<exp_id>", methods=["PUT"])
def update_experiment(exp_id):
    data = request.json
    try:
        # Remove 'id' from the data to avoid storing it in Mongo
        if "id" in data:
            del data["id"]
        
        result = experiments_coll.update_one(
            {"_id": ObjectId(exp_id)},
            {"$set": data}
        )
        if result.matched_count == 0:
            return jsonify({"error": "Not found"}), 404
        return jsonify({"message": "Experiment updated"}), 200
    except:
        return jsonify({"error": "Invalid ID"}), 400

@app.route("/api/experiments/<exp_id>", methods=["DELETE"])
def delete_experiment(exp_id):
    try:
        result = experiments_coll.delete_one({"_id": ObjectId(exp_id)})
        if result.deleted_count == 0:
            return jsonify({"error": "Not found"}), 404
        return "", 204
    except:
        return jsonify({"error": "Invalid ID"}), 400


############################################
# 5) USERS ROUTES
############################################
# GET /api/users?username=...&password=...
# POST /api/users
# PATCH /api/users/<user_id>
# DELETE /api/users/<user_id>

@app.route("/api/users", methods=["GET"])
def get_users():
    # If username/password provided, do a filter
    username = request.args.get("username")
    password = request.args.get("password")

    query = {}
    if username and password:
        query = {"username": username, "password": password}

    docs = list(users_coll.find(query))
    result = [serialize_doc(d) for d in docs]
    return jsonify(result), 200


@app.route("/api/users", methods=["POST"])
def create_user():
    data = request.json  # { "username": ..., "password": ..., "role": ... }
    if not data.get("username") or not data.get("password"):
        return jsonify({"error": "username and password are required"}), 400

    insert_result = users_coll.insert_one(data)
    data["_id"] = insert_result.inserted_id
    doc = serialize_doc(data)
    return jsonify(doc), 201


@app.route("/api/users/<user_id>", methods=["PATCH"])
def update_user(user_id):
    data = request.json
    try:
        result = users_coll.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": data}
        )
        if result.matched_count == 0:
            return jsonify({"error": "User not found"}), 404
        return jsonify({"message": "User updated"}), 200
    except:
        return jsonify({"error": "Invalid ID"}), 400


@app.route("/api/users/<user_id>", methods=["DELETE"])
def delete_user(user_id):
    try:
        result = users_coll.delete_one({"_id": ObjectId(user_id)})
        if result.deleted_count == 0:
            return jsonify({"error": "User not found"}), 404
        return "", 204
    except:
        return jsonify({"error": "Invalid ID"}), 400

############################################
# 5) MAIN
############################################

if __name__ == '__main__':
    app.run(port=5500, debug=True) 