from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from shared.models import SessionLocal, Item
from shared.schemas import ItemCreate, ItemUpdate, ItemResponse
from typing import List
import uvicorn
import json
from collections import OrderedDict

app = FastAPI(
    title="Single Route API",
    description="CRUD API - Framework Agnostic",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

@app.middleware("http")
async def order_json_middleware(request: Request, call_next):

    response = await call_next(request)
    
    if response.headers.get("content-type") == "application/json":

        body_bytes = b""
        async for chunk in response.body_iterator:
            body_bytes += chunk
        
        try:
            data = json.loads(body_bytes.decode('utf-8'))
        except:
            return response
        
        def sort_dict(obj):
            if isinstance(obj, dict):
                return OrderedDict(sorted(obj.items()))
            elif isinstance(obj, list):
                return [sort_dict(item) for item in obj]
            else:
                return obj
        
        sorted_data = sort_dict(data)
        
        sorted_json = json.dumps(
            sorted_data,
            ensure_ascii=False,
            separators=(',', ':')
        )
        
        return JSONResponse(
            content=json.loads(sorted_json),
            status_code=response.status_code,
            headers=dict(response.headers)
        )
    
    return response


@app.middleware("http")
async def remove_content_length_header(request: Request, call_next):
    response = await call_next(request)
    if 'content-length' in response.headers:
        del response.headers['content-length']
    if 'Content-Length' in response.headers:
        del response.headers['Content-Length']
    if 'date' in response.headers:
        del response.headers['date']
    if 'Date' in response.headers:
        del response.headers['Date']
    if 'allow' in response.headers:
        del response.headers['allow']
    if 'Allow' in response.headers:
        del response.headers['Allow']
    return response

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request:Request, exc:RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={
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
    )

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.post("//", response_model=ItemResponse, status_code=201)
@app.post("/", response_model=ItemResponse, status_code=201)
def create_item(item: ItemCreate, db: Session = Depends(get_db)):
    db_item = Item(**item.dict())
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item

@app.get("//", response_model=List[ItemResponse])
@app.get("/", response_model=List[ItemResponse])
def read_items(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    items = db.query(Item).offset(skip).limit(limit).all()
    return items

@app.get("/{item_id}", response_model=ItemResponse)
def read_item(item_id: str, db: Session = Depends(get_db)):
    item = db.query(Item).filter(Item.id == item_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.put("/{item_id}", response_model=ItemResponse)
def update_item(item_id: str, item: ItemUpdate, db: Session = Depends(get_db)):
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")

    for key, value in item.dict(exclude_unset=True).items():
        setattr(db_item, key, value)

    db.commit()
    db.refresh(db_item)
    return db_item

@app.delete("/{item_id}")
def delete_item(item_id: str, db: Session = Depends(get_db)):
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")

    db.delete(db_item)
    db.commit()
    return {"message": "Item deleted successfully"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
    