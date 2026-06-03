import importlib
import os
import shutil
import subprocess
import sys

from dotenv import load_dotenv


load_dotenv()


print(f"python: {sys.version.split()[0]}")

docker = shutil.which("docker")
if docker:
    print(f"docker cli: {docker}")
    result = subprocess.run(["docker", "--version"], text=True, capture_output=True)
    print(result.stdout.strip() or result.stderr.strip())
else:
    print("docker cli: missing")

for package in ["docker", "dotenv", "litellm", "networkx", "openai", "pandas", "prettytable", "requests"]:
    try:
        importlib.import_module(package)
        print(f"import {package}: ok")
    except Exception as exc:
        print(f"import {package}: failed ({exc})")

for key in ["ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY"]:
    print(f"{key}: {'set' if os.environ.get(key) else 'not set'}")

for key in ["ANTHROPIC_BASE_URL", "OPENAI_BASE_URL", "ANTHROPIC_MODEL", "OPENAI_MODEL"]:
    value = os.environ.get(key)
    print(f"{key}: {value if value else 'not set'}")

print("offline demo model: demo-replay")
print("custom API aliases: freemodel-claude, freemodel-openai")
