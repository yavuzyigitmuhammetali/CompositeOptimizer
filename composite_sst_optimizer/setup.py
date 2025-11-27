from setuptools import setup, find_packages

setup(
    name="composite-sst-optimizer",
    version="1.0.0",
    description="Boeing-grade Composite Laminate SST Optimizer",
    author="Your Name",
    python_requires=">=3.10",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "numpy>=1.24.0,<2.0.0",
        "numba>=0.57.0",
        "PySide6>=6.5.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
            "black>=23.0.0",
            "mypy>=1.0.0",
        ]
    },
)
