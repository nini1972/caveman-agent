import json
import os
import sys

# Add the project root to sys.path so we can import the app package
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.rag_utils import add_to_vector_store

CAVE_WALL_FILE = os.path.join(os.path.dirname(__file__), "cave_wall.json")

def migrate():
    if not os.path.exists(CAVE_WALL_FILE):
        print("No cave_wall.json found. Nothing to migrate.")
        return

    with open(CAVE_WALL_FILE, "r") as f:
        lore = json.load(f)

    print(f"Migrating {len(lore)} entries to the vector store...")
    
    for i, entry in enumerate(lore):
        fact = entry.get("fact", "")
        timestamp = entry.get("timestamp", "")
        if fact:
            print(f"[{i+1}/{len(lore)}] Migrating: {fact[:50]}...")
            add_to_vector_store(fact, {"timestamp": timestamp})

    print("Migration complete!")

if __name__ == "__main__":
    migrate()
