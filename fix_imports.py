import os
import glob

def add_type_ignores():
    backend_dir = r"c:\Users\Gaman a rai\Autonomous-AI-Hiring-Agent\backend"
    
    # Recursively find all python files
    for root, _, files in os.walk(backend_dir):
        for file in files:
            if file.endswith(".py"):
                filepath = os.path.join(root, file)
                
                with open(filepath, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                    
                modified = False
                for i, line in enumerate(lines):
                    if line.startswith("from backend.") or line.startswith("import backend."):
                        if "# type: ignore" not in line and not line.strip().endswith("("):
                            # Make sure we don't duplicate or mess up multi-line imports (simple heuristic)
                            stripped = line.rstrip('\n\r')
                            lines[i] = f"{stripped}  # type: ignore\n"
                            modified = True
                            
                if modified:
                    with open(filepath, 'w', encoding='utf-8') as f:
                        f.writelines(lines)
                        
add_type_ignores()
print("Added # type: ignore to all backend imports.")
