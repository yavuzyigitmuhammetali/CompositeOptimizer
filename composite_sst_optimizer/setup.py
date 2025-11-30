"""Package setup."""
from setuptools import setup, find_packages

setup(
    name="composite-sst-optimizer",
    version="1.0.0",
    description="Boeing-grade Composite Laminate SST Optimizer",
    author="Composite SST Optimizer Team",
    python_requires=">=3.10",
    # Map 'src' directory to 'composite_sst_optimizer' package
    packages=["composite_sst_optimizer"] + ["composite_sst_optimizer." + p for p in find_packages(where="src")],
    package_dir={"composite_sst_optimizer": "src"},
    install_requires=[
        "numpy>=1.24.0",
        "numba>=0.57.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
        ],
        "ui": [
            "PySide6>=6.5.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "composite-sst-optimizer=src.cli.main:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Science/Research",
        "Topic :: Scientific/Engineering",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)
