import os

def fix_all():
    backend_dir = r"c:\Users\Gaman a rai\Autonomous-AI-Hiring-Agent\backend"
    
    external_pkgs = ("from fastapi", "import fastapi", "from pydantic", "import pydantic", 
                     "from sqlalchemy", "import sqlalchemy", "from groq", "import groq", 
                     "from dotenv", "import dotenv", "import aiosqlite")
                     
    for root, _, files in os.walk(backend_dir):
        for file in files:
            if file.endswith(".py"):
                filepath = os.path.join(root, file)
                
                with open(filepath, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                    
                modified = False
                for i, line in enumerate(lines):
                    stripped_line = line.lstrip()
                    if any(stripped_line.startswith(pkg) for pkg in external_pkgs):
                        if "# type: ignore" not in line and not line.strip().endswith("("):
                            stripped = line.rstrip('\n\r')
                            lines[i] = f"{stripped}  # type: ignore\n"
                            modified = True
                            
                if modified:
                    with open(filepath, 'w', encoding='utf-8') as f:
                        f.writelines(lines)

fix_all()
print("Fixed external dependencies!")
