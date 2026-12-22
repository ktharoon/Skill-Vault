from setuptools import setup, find_packages

setup(
    name="skill-vault",
    version="0.1.0",
    description="Local AI Skill Orchestrator",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    author="Tharoon",
    python_requires=">=3.8",
    install_requires=[
        "fastapi>=0.100.0",
        "uvicorn>=0.23.0",
        "python-multipart>=0.0.6",
        "pydantic>=2.0.0",
    ],
    packages=find_packages(),
    entry_points={
        "console_scripts": [
            "skill-vault=vault.cli:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
)