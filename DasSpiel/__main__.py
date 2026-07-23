#!/usr/bin/env python3
"""
DasSpiel — 暗影与欲望的边境
v0.1.0 MVP

CLI 单机 RPG 游戏。运行方式：
    python main.py
或：
    python -m DasSpiel
"""
import sys
import os

# Ensure the package is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from DasSpiel.systems.controller import main

if __name__ == "__main__":
    main()
