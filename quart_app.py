import uvicorn
from shared.models import SessionLocal, Item
from shared.schemas import ItemCreate, ItemUpdate, ItemResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session
import json, uvicorn
from quart import Quart, request, jsonify
import json

app = Quart(__name__)

@app.after_request
def add_custom_headers(response):
    response.headers["Content-Type"] = "application/json"
    response.headers.pop('content-length', None)
    response.headers.pop('Content-Length', None)
    response.headers.pop('allow', None)
    response.headers.pop('Allow', None)
    return response

def get_db() -> Session:
    db = SessionLocal()
    try:
        return db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

@app.errorhandler(404)
@app.errorhandler(405)
@app.errorhandler(500)
async def json_errors_handler(error):
    
    error_messages = {
        404: "Not Found",
        405: "Method Not Allowed", 
        500: "Internal Server Error"
    }
    
    return jsonify({
        "detail": error_messages.get(error.code, "Unknown Error"),
    }), error.code

@app.route('/', methods=['GET', 'POST', 'OPTIONS'])
@app.route('/<item_id>', methods=['GET', 'PUT', 'DELETE', 'OPTIONS'])
async def handle_crud(item_id=None):
    db = get_db()

    try:
        if request.method == 'GET' and item_id is None:
            skip = request.args.get('skip', 0, type=int)
            limit = request.args.get('limit', 100, type=int)

            items = db.query(Item).offset(skip).limit(limit).all()
            result = [json.loads(ItemResponse.from_orm(item).json()) for item in items]
            return jsonify(result), 200

        elif request.method == 'GET' and item_id:
            item = db.query(Item).filter(Item.id == item_id).first()

            if not item:
                return jsonify({"detail": "Item not found"}), 404

            if not item_id.isdigit():
                return jsonify(
        {
                     "details": [
        {
            "input": {
                "password": "12345",
                "username": "siyamak"
            },
            "loc": [
                "name"
            ],
            "msg": "Field required",
            "type": "missing",
            "url": "https://errors.pydantic.dev/2.12/v/missing"
        }
    ],
    "error": "Validation error"
        }
                ), 400
            item_id = int(item_id)
            result = json.loads(ItemResponse.from_orm(item).json())
            return jsonify(result), 200

        elif request.method == 'POST':
            if not request.is_json:
                return jsonify(
        {
                     "details": [
        {
            "input": {
                "password": "12345",
                "username": "siyamak"
            },
            "loc": [
                "name"
            ],
            "msg": "Field required",
            "type": "missing",
            "url": "https://errors.pydantic.dev/2.12/v/missing"
        }
    ],
    "error": "Validation error"
        }
                ), 400

            data = await request.get_json()
            item_data = ItemCreate(**data)

            db_item = Item(
                name=item_data.name,
                description=item_data.description
            )

            db.add(db_item)
            db.commit()
            db.refresh(db_item)

            result = json.loads(ItemResponse.from_orm(db_item).json())
            return jsonify(result), 201

        elif request.method == 'PUT' and item_id:
            data = await request.get_json()
            if data is None:
                return jsonify(
        {
                     "details": [
        {
            "input": {
                "password": "12345",
                "username": "siyamak"
            },
            "loc": [
                "name"
            ],
            "msg": "Field required",
            "type": "missing",
            "url": "https://errors.pydantic.dev/2.12/v/missing"
        }
    ],
    "error": "Validation error"
        }
                ), 400
            item_data = ItemUpdate(**data)

            item = db.query(Item).filter(Item.id == item_id).first()
            if not item:
                return jsonify({"detail": "Item not found"}), 404

            update_data = item_data.dict(exclude_unset=True)
            for key, value in update_data.items():
                setattr(item, key, value)

            db.commit()
            db.refresh(item)

            result = json.loads(ItemResponse.from_orm(item).json())
            return jsonify(result), 200

        elif request.method == 'DELETE' and item_id:
            item = db.query(Item).filter(Item.id == item_id).first()
            if not item:
                return jsonify({"detail": "Item not found"}), 404

            db.delete(item)
            db.commit()
            return jsonify({"message": "Item deleted successfully"}), 200
        
        elif request.method == 'OPTIONS':
            return jsonify({"detail": "Method Not Allowed"}), 405

        else:
            return jsonify({"detail": "Method not allowed"}), 405

    except ValidationError as e:
        return jsonify({"error": "Validation error", "details": e.errors()}), 400
    except Exception as e:
        db.rollback()
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    uvicorn.run(app, host='0.0.0.0', port=8001)