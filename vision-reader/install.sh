#!/bin/bash
# vision-reader 安装脚本（Windows/Linux/macOS 通用）
# 用法：bash install.sh
# 检测 Python → 安装依赖

set -e

SKILL_DIR="$(cd "$(dirname "$0")" && pwd)"

# ============================================================
# 检测 Python
# ============================================================

PYTHON=""

if command -v python &>/dev/null; then
  PY_VERSION=$(python --version 2>&1)
  if [[ "$PY_VERSION" =~ ^Python\ 3\.([0-9]+) ]]; then
    PYTHON=python
  fi
fi

if [ -z "$PYTHON" ] && command -v python3 &>/dev/null; then
  PY_VERSION=$(python3 --version 2>&1)
  if [[ "$PY_VERSION" =~ ^Python\ 3\.([0-9]+) ]]; then
    PYTHON=python3
  fi
fi

if [ -z "$PYTHON" ]; then
  echo "未检测到 Python 3 环境"
  echo "需要安装 Python 3.9 或更高版本"
  echo "请访问 https://www.python.org/downloads/ 下载安装"
  echo "安装完成后重新运行：bash install.sh"
  exit 1
fi

# ============================================================
# 安装依赖
# ============================================================

echo "安装 Python 依赖（undetected-chromedriver, selenium, webdriver-manager）"
"$PYTHON" -m pip install undetected-chromedriver selenium webdriver-manager -q

echo ""
echo "安装完成！"
