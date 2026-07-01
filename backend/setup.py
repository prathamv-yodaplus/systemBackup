from setuptools import setup, find_packages

setup(
    name="ocr-validation-backend",
    version="0.1.0",
    description="OCR extraction and field validation pipeline for Indian identity documents",
    author="Inventurs",
    python_requires=">=3.10",
    packages=find_packages(exclude=["venv", "venv.*", "*.pyc", "__pycache__"]),
    install_requires=[
        "fastapi>=0.110.0",
        "uvicorn[standard]>=0.28.0",
        "python-multipart>=0.0.9",
        "paddlepaddle>=3.3.1",
        "paddleocr>=3.7.0",
        "paddlex>=3.7.0",
        "opencv-python-headless>=4.9.0.0",
        "numpy>=1.24.0",
        "PyMuPDF>=1.27.0",
        "Pillow>=10.0.0",
        "jdeskew>=0.3.0",
        "matplotlib>=3.7.0",
        "PyYAML>=6.0",
        "anthropic>=0.111.0",
    ],
    extras_require={
        "dev": ["ipykernel>=7.0.0"],
    },
    entry_points={
        "console_scripts": [
            "ocr-server=src.main:main",
            "ocr-evaluate=evaluate_pipeline:main",
            "ocr-generate-gt=generate_info_yaml:main",
        ],
    },
)
