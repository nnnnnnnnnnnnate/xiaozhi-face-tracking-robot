@echo off
chcp 65001 >nul
title xiaozhi 停止全部服务
echo 正在停止 xiaozhi 全部服务...

:: 按端口找 PID 并结束(8003/8000=xiaozhi-server, 8002=manager-api, 8004=MCP, 8005=声纹, 8030=知识库, 8080=视频中继, 6379=redis, 3306=mysql)
for %%P in (8000 8003 8002 8004 8005 8030 8080 6379 3306) do (
    for /f "tokens=5" %%i in ('netstat -ano ^| findstr ":%%P .*LISTENING"') do (
        taskkill /PID %%i /F >nul 2>&1 && echo [已停止] 端口 %%P (PID %%i)
    )
)
echo.
echo 全部服务已停止(如果 MySQL 数据安全关闭,建议用 mysqladmin shutdown)
echo 提示:更优雅地关闭 MySQL:
echo   %~dp0mysql\mysql-8.0.28-winx64\bin\mysqladmin.exe -uroot -p123456 shutdown
pause
