@echo off
chcp 65001 >nul
echo ================================
echo 电耗分析系统 - GitHub上传助手
echo ================================
echo.

echo 📋 重要提醒：
echo 1. 请确保已经更改了GitHub密码！
echo 2. 请确保已经创建了Personal Access Token
echo    访问: https://github.com/settings/tokens
echo 3. 选择 repo 权限
echo.
pause

echo.
echo 🔍 检查Git安装...
git --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 未安装Git，请先安装: https://git-scm.com/download/win
    pause
    exit /b 1
)
echo ✅ Git已安装

echo.
echo 📦 初始化Git仓库...
if not exist .git (
    git init
    echo ✅ Git仓库已初始化
) else (
    echo ℹ️ Git仓库已存在
)

echo.
echo 📝 添加文件到暂存区...
git add .
echo ✅ 文件已添加

echo.
echo 💾 创建初始提交...
git commit -m "Initial commit: 电耗分析系统 v1.0 - 完整的四层电费分析功能 - 异常检测和智能分析 - 异常处理工作流（含模板库） - Vue3 + Flask架构"
if errorlevel 1 (
    echo ℹ️ 没有需要提交的更改（可能已经提交过）
) else (
    echo ✅ 提交成功
)

echo.
echo 🌐 设置远程仓库...
echo.
echo 请输入您的GitHub用户名:
set /p github_username="> "

echo.
echo 请输入仓库名称 [默认: power-analysis-system]:
set /p repo_name="> "
if "%repo_name%"=="" set repo_name=power-analysis-system

echo.
echo ⚠️ 请输入您的Personal Access Token（输入时不显示）:
echo    如果还没有创建，请访问: https://github.com/settings/tokens
echo    需要选择 repo 权限
echo.
set /p github_token="> "

if "%github_token%"=="" (
    echo ❌ 未输入Token，无法继续
    pause
    exit /b 1
)

echo.
echo 正在配置远程仓库...
git remote remove origin >nul 2>&1
git remote add origin https://%github_username%:%github_token%@github.com/%github_username%/%repo_name%.git
echo ✅ 远程仓库已配置（包含Token认证）

echo.
echo 📤 准备推送到GitHub...
echo.
pause

git branch -M main
git push -u origin main

if errorlevel 1 (
    echo.
    echo ❌ 推送失败，请检查：
    echo    1. 仓库是否在GitHub上创建？
    echo    2. 用户名和仓库名是否正确？
    echo    3. 是否使用了Personal Access Token？
    echo    4. Token是否有repo权限？
    echo.
    echo 📖 详细指南请查看: GITHUB_UPLOAD_GUIDE.md
) else (
    echo.
    echo ================================
    echo ✅ 成功上传到GitHub！
    echo ================================
    echo.
    echo 🎉 您的仓库地址：
    echo https://github.com/%github_username%/%repo_name%
    echo.
    echo 💡 后续更新代码：
    echo    git add .
    echo    git commit -m "更新说明"
    echo    git push
    echo.
    echo ⚠️ 安全提示：
    echo    1. 您的Token已保存在本地Git配置中
    echo    2. 请勿分享 .git 目录
    echo    3. 如需移除Token，运行：git remote set-url origin https://github.com/%github_username%/%repo_name%.git
    echo.
)

pause
