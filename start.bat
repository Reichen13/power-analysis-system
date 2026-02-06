@echo off
echo ========================================
echo 电耗分析系统 - 启动脚本
echo ========================================
echo.

echo [1/4] 检查Python环境...
python --version
if errorlevel 1 (
    echo 错误: 未检测到Python，请先安装Python 3.8+
    pause
    exit /b 1
)

echo.
echo [2/4] 检查后端依赖...
cd backend
if not exist "venv" (
    echo 创建虚拟环境...
    python -m venv venv
)

echo 激活虚拟环境...
call venv\Scripts\activate.bat

echo 安装依赖...
pip install -r requirements.txt -q

echo.
echo [3/4] 启动后端服务...
start "后端服务" cmd /k "cd /d %cd% && call venv\Scripts\activate.bat && python run.py"

cd ..

echo.
echo [4/4] 启动前端服务...
cd frontend

if not exist "node_modules" (
    echo 检查Node.js环境...
    node --version
    if errorlevel 1 (
        echo 错误: 未检测到Node.js，请先安装Node.js
        pause
        exit /b 1
    )

    echo 安装前端依赖...
    npm install
)

echo 启动前端开发服务器...
start "前端服务" cmd /k "cd /d %cd% && npm run dev"

cd ..

echo.
echo ========================================
echo 启动完成！
echo 后端服务: http://localhost:5000
echo 前端服务: http://localhost:3000
echo ========================================
echo.
echo 按任意键退出...
pause > nul
