#!/usr/bin/env python3
"""
Setup script for Portfolio Leverage Calculator
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="portfolio-leverage-calculator",
    version="1.0.0",
    author="Portfolio Leverage Team",
    author_email="team@portfolio-leverage.com",
    description="Clean architecture portfolio leverage calculator using IBeam REST API",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/portfolio-leverage/calculator",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Financial and Insurance Industry",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Office/Business :: Financial :: Investment",
    ],
    python_requires=">=3.10",
    install_requires=[
        "pandas>=2.0.0",
        "numpy>=1.24.0",
        "requests>=2.31.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
            "black>=23.0.0",
            "flake8>=6.0.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "portfolio-leverage=portfolio_leverage.main:main",
        ],
    },
) 