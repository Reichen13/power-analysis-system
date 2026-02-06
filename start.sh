#!/bin/bash

echo "========================================"
echo "电耗分析系统 - 启动脚本"
echo "========================================"
echo ""

echo "[1/4] 检查Python环境..."
if ! command -v python3 &> /dev/null; then
    echo "错误: 未检测到Python，请先安装Python 3.8+"
    exit 1
fi
python3 --version

echo ""
echo "[2/4] 检查后端依赖..."
cd backend

if [ ! -d "venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
fi

echo "激活虚拟环境..."
source venv/bin/activate

echo "安装依赖..."
pip install -r requirements.txt -q

echo ""
echo "[3/4] 启动后端服务..."
python run.py &
BACKEND_PID=$!

cd ..

echo ""
echo "[4/4] 启动前端服务..."
cd frontend

if [ ! -d "node_modules" ]; then
    echo "检查Node.js环境..."
    if ! command -v node &> /dev/null; then
        echo "错误: 未检测到Node.js，请先安装Node.js"
        exit 1
    fi

    echo "安装前端依赖..."
    npm install
fi

echo "启动前端开发服务器..."
npm run dev &
FRONTEND_PID=$!

cd ..

echo ""
echo "========================================"
echo "启动完成！"
echo "后端服务: http://localhost:5000"
echo "前端服务: http://localhost:3000"
echo "========================================"
echo ""
echo "按 Ctrl+C 停止服务"

# 等待用户中断
wait
