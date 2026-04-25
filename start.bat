@echo off
title Movie Translator Bot Launcher

echo ============================================
echo  Movie Translator Bot - Starting up...
echo ============================================
echo.

REM Kill any existing instances first
taskkill /F /IM python.exe /T >nul 2>&1
taskkill /F /IM telegram-bot-api.exe /T >nul 2>&1
ping -n 2 127.0.0.1 >nul

REM Start local Telegram Bot API server in a new window
echo [1/2] Starting Local Bot API Server on port 8081...
start "Telegram API Server" cmd /k ""C:\Users\sithu\OneDrive\Desktop\translatorbot\server\build\telegram-bot-api.exe" --api-id=38268517 --api-hash=b3912b7fb04a194811a36f2d40c9aeaf --local --dir="C:\Users\sithu\OneDrive\Desktop\translatorbot\server\data" --log="C:\Users\sithu\OneDrive\Desktop\translatorbot\server\server.log""

REM Wait for server to be ready
echo Waiting for server to start...
ping -n 6 127.0.0.1 >nul

REM Start the bot
echo [2/2] Starting Movie Translator Bot...
echo.
cd /d "C:\Users\sithu\OneDrive\Desktop\translatorbot"
python bot.py

pause
