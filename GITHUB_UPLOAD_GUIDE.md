# 将电耗分析系统上传到GitHub的完整指南

## 🔒 安全须知

**重要**: 如果您已经在其他地方分享了GitHub密码，请立即前往 https://github.com/settings/security 更改密码！

---

## 📋 准备工作

### 1. 创建Personal Access Token（推荐方法）

1. 访问 https://github.com/settings/tokens
2. 点击 "Generate new token" → "Generate new token (classic)"
3. 设置以下内容：
   - **Note**: `power-analysis-system`
   - **Expiration**: 选择过期时间（建议90天）
   - **Select scopes**: 勾选 `repo`（完整的仓库访问权限）
4. 点击 "Generate token"
5. **重要**: 复制生成的token（只显示一次，类似：`ghp_xxxxxxxxxxxx`）
6. 保存到安全的地方

---

## 🚀 上传步骤

### 第一步：初始化Git仓库

在项目根目录打开终端，执行：

```bash
cd D:\AI\power-analysis-system

# 初始化Git仓库
git init

# 添加所有文件
git add .

# 创建初始提交
git commit -m "Initial commit: 电耗分析系统 v1.0

- 完整的四层电费分析功能
- 异常检测和智能分析
- 异常处理工作流（含模板库）
- Vue3 + Flask架构
- SQLite数据库"
```

### 第二步：在GitHub上创建新仓库

1. 访问 https://github.com/new
2. 填写以下信息：
   - **Repository name**: `power-analysis-system`（或您喜欢的名称）
   - **Description**: `物业公司电费精细化管理系统 - Property Power Consumption Analysis System`
   - **Public/Private**: 根据需要选择（建议Private）
   - **不要勾选**: "Initialize this repository with a README"（我们已有README）
3. 点击 "Create repository"

### 第三步：关联远程仓库并推送

GitHub会显示一个页面，选择"push an existing repository"部分的命令：

```bash
# 添加远程仓库（替换YOUR_USERNAME为您的用户名）
git remote add origin https://github.com/YOUR_USERNAME/power-analysis-system.git

# 设置默认分支为main
git branch -M main

# 推送到GitHub（首次推送）
git push -u origin main
```

**执行 `git push` 时会提示输入凭据**：
- **Username**: chnguan@gmail.com（或您的GitHub用户名）
- **Password**: **粘贴您的Personal Access Token**（不是GitHub密码！）

---

## 📝 添加.gitignore（推荐）

在推送前，建议创建 `.gitignore` 文件排除不需要的文件：

```bash
# 在项目根目录创建 .gitignore
cat > .gitignore << 'EOF'
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
venv/
env/
.env

# Node.js
node_modules/
npm-debug.log*
yarn-debug.log*
yarn-error.log*
.pnpm-debug.log*
dist/
.cache/

# Database
*.db
*.sqlite
*.sqlite3

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# OS
.DS_Store
Thumbs.db
Desktop.ini

# Logs
*.log
logs/

# Temporary files
tmp/
temp/
*.tmp
EOF

# 重新提交
git add .gitignore
git commit -m "Add .gitignore"
git push
```

---

## 🔑 方法2: 使用SSH密钥（推荐给高级用户）

### 生成SSH密钥

```bash
# 生成SSH密钥
ssh-keygen -t ed25519 -C "chnguan@gmail.com"

# 按Enter使用默认位置
# 可以设置密码保护，也可以直接Enter跳过

# 查看公钥
cat ~/.ssh/id_ed25519.pub
```

### 添加SSH密钥到GitHub

1. 复制上一步显示的公钥（以 `ssh-ed25519` 开头）
2. 访问 https://github.com/settings/keys
3. 点击 "New SSH key"
4. Title: `Power Analysis System`
5. Key: 粘贴公钥
6. 点击 "Add SSH key"

### 使用SSH推送

```bash
# 如果已经添加了HTTPS远程仓库，先删除
git remote remove origin

# 添加SSH远程仓库
git remote add origin git@github.com:YOUR_USERNAME/power-analysis-system.git

# 推送
git push -u origin main
```

---

## 📊 推荐的仓库结构

上传后，您的GitHub仓库将包含：

```
power-analysis-system/
├── backend/              # Python Flask后端
├── frontend/             # Vue3前端
├── data/                 # 数据文件（.gitignore排除）
├── README.md             # 项目说明
├── CLAUDE.md             # 开发记录
├── .gitignore            # Git忽略文件
└── Task*.md              # 开发文档
```

---

## 🎯 后续操作

### 更新代码

每次修改后：

```bash
# 查看修改
git status

# 添加修改的文件
git add .

# 提交
git commit -m "描述本次修改的内容"

# 推送到GitHub
git push
```

### 创建README徽章（可选）

在README.md顶部添加：

```markdown
# 电耗分析系统

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![Vue](https://img.shields.io/badge/Vue-3.x-green.svg)
![Flask](https://img.shields.io/badge/Flask-3.0+-lightgrey.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)
```

---

## ❓ 常见问题

### Q1: 推送时提示 "Authentication failed"

**答**: 确保使用的是Personal Access Token，而不是GitHub密码。

### Q2: 推送时提示 "permission denied"

**答**:
1. 检查Token权限是否包含 `repo`
2. 确认仓库名称正确
3. 确认您有该仓库的写入权限

### Q3: 数据库文件要上传吗？

**答**: 不建议上传。数据库文件应该在 `.gitignore` 中排除。只上传代码和文档。

### Q4: 密钥文件要上传吗？

**答**: 绝对不要！确保 `.env`、密钥文件等敏感信息在 `.gitignore` 中排除。

---

## 📞 需要帮助？

如果遇到问题：
1. 查看GitHub官方文档：https://docs.github.com
2. 检查Git命令输出的错误信息
3. 确认网络连接正常

---

**完成时间**: 2026-02-06
**状态**: 准备就绪
