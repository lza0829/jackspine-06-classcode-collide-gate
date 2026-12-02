from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import seed
from app.routers import api
from app.routers.类码闸 import 闸路由

app = FastAPI(title="插脊", version="0.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)


@app.on_event("startup")
def _启动():
    seed.初始化库()


app.include_router(api)
app.include_router(闸路由)
