from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.cors import CORSMiddleware
from fastapi import APIRouter

from dotenv import load_dotenv

from api.chatbot import router as chatbot_router
from api.consultant_sweep import router as consultant_sweep_router
from api.forecast import router as forecast_router
from api.replay import router as replay_router

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

router = APIRouter()

app.include_router(chatbot_router, prefix="/api")
app.include_router(forecast_router, prefix="/api")
app.include_router(consultant_sweep_router, prefix="/api")
app.include_router(replay_router, prefix="/api")

@app.get("/")
async def read_root(request: Request):
    return {"message":"Server is running"}