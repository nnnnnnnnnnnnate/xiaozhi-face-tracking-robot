@echo off
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
title xiaozhi 全套服务一键启动
echo ============================================
echo   xiaozhi 全套服务一键启动
echo   MySQL(3306) - Redis(6379) - manager-api(8002) - xiaozhi-server(8000/8003)
echo   MCP接入点(8004) - 声纹服务(8005) - 知识库(8030) - 视频中继(8080)
echo ============================================
echo.

set DEPLOY=C:\Users\123\Documents\Dzc\xiaozhi-deploy
set LS=C:\Users\123\Documents\Dzc\xiaozhi-local-services
set MYSQL=%DEPLOY%\mysql\mysql-8.0.28-winx64
set JAVA=%DEPLOY%\jdk\jdk-21.0.12.1+1\bin\java.exe
set JAR=%DEPLOY%\upstream-repo\main\manager-api\target\xiaozhi-esp32-api.jar

:: ---- 1. MySQL ----
netstat -ano | findstr ":3306 .*LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [跳过] MySQL 已在运行
    goto REDIS_BLOCK
)
echo [启动] MySQL ...
start "MySQL" /min cmd /c "chcp 65001 >nul && %MYSQL%\bin\mysqld.exe --defaults-file=%MYSQL%\my.ini"
timeout /t 8 /nobreak >nul

:REDIS_BLOCK
:: ---- 2. Redis ----
netstat -ano | findstr ":6379 .*LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [跳过] Redis 已在运行
    goto API_BLOCK
)
echo [启动] Redis ...
start "Redis" /min "%DEPLOY%\redis\redis-server.exe" --port 6379 --save "" --appendonly no
timeout /t 3 /nobreak >nul

:API_BLOCK
:: ---- 3. manager-api ----
netstat -ano | findstr ":8002 .*LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [跳过] manager-api 已在运行
    goto AFTER_API
)
echo [启动] manager-api (Java 21)...
start "manager-api" /min cmd /c "chcp 65001 >nul && %JAVA% -jar %JAR%"
echo        等待 manager-api 就绪(约30秒)...
:WAIT8002
timeout /t 3 /nobreak >nul
netstat -ano | findstr ":8002 .*LISTENING" >nul 2>&1
if not %errorlevel%==0 goto WAIT8002
:AFTER_API

echo [OK] manager-api 就绪,管理后台: http://127.0.0.1:8002/xiaozhi/
echo.

:: ---- 4. xiaozhi-server (conda) ----
netstat -ano | findstr ":8000 .*LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [跳过] xiaozhi-server 已在运行
) else (
    echo [启动] xiaozhi-server [conda 环境 xiaozhi-server] ...
    start "xiaozhi-server" cmd /k "chcp 65001 >nul && call C:\Users\123\miniconda3\Scripts\activate.bat xiaozhi-server && cd /d C:\Users\123\Documents\Dzc\xiaozhi-server && python app.py"
)

:: ---- 5. MCP 接入点 mcp-endpoint-server (conda) ----
netstat -ano | findstr ":8004 .*LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [跳过] mcp-endpoint-server 已在运行
) else (
    echo [启动] mcp-endpoint-server [conda 环境 mcp-endpoint-server] ...
    start "mcp-endpoint-server" cmd /k "chcp 65001 >nul && call C:\Users\123\miniconda3\Scripts\activate.bat mcp-endpoint-server && cd /d %LS%\mcp-endpoint-server && python main.py"
)
timeout /t 5 /nobreak >nul

:: ---- 6. 声纹服务 voiceprint-api (conda) ----
netstat -ano | findstr ":8005 .*LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [跳过] voiceprint-api 已在运行
) else (
    echo [启动] voiceprint-api [conda 环境 voiceprint-api, 首次含模型加载约40秒] ...
    start "voiceprint-api" cmd /k "chcp 65001 >nul && call C:\Users\123\miniconda3\Scripts\activate.bat voiceprint-api && cd /d %LS%\voiceprint-api && python start_server.py"
)
timeout /t 8 /nobreak >nul

:: ---- 7. 知识库 local-rag-api (conda, RAGFlow 兼容, 8030) ----
netstat -ano | findstr ":8030 .*LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [跳过] local-rag-api 已在运行
) else (
    echo [启动] local-rag-api [conda 环境 local-rag-api] ...
    start "local-rag-api" cmd /k "chcp 65001 >nul && call C:\Users\123\miniconda3\Scripts\activate.bat local-rag-api && cd /d %LS%\local-rag-api && python main.py"
)
timeout /t 3 /nobreak >nul

:: ---- 8. 无线视频中继 video-relay (aiohttp, 8080) ----
netstat -ano | findstr ":8080 .*LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [跳过] video-relay 已在运行
) else (
    echo [启动] video-relay [conda 环境 video-relay] ...
    start "video-relay" cmd /k "chcp 65001 >nul && call C:\Users\123\miniconda3\Scripts\activate.bat video-relay && cd /d %LS%\video-relay && python main.py"
)
timeout /t 3 /nobreak >nul

echo.
echo ============================================
echo   全部服务已启动!
echo   管理后台:   http://127.0.0.1:8002/xiaozhi/
echo   WebSocket:  ws://局域网IP:8000/xiaozhi/v1/
echo   OTA:        http://局域网IP:8003/xiaozhi/ota/
echo   MCP接入点:  ws://局域网IP:8004/mcp_endpoint/mcp/
echo   声纹服务:   http://局域网IP:8005/voiceprint/
echo   知识库:     http://127.0.0.1:8030/  (RAGFlow 兼容接口)
echo   视频中继:   http://局域网IP:8080/   (无线画面,设备串口 stream 1 触发)
echo ============================================
echo   本窗口可以关闭;各服务在独立窗口运行
echo   停止服务请运行 stop-all.bat
echo ============================================
pause
