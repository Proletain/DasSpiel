#!/usr/bin/env python3
"""
DasSpiel — 暗影与欲望的边境 v0.1.0
运行方式: python main.py
"""
import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from DasSpiel.systems.controller import main

if __name__ == "__main__":
    main()
