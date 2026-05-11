import sys
import os
# Add the project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.rag_utils import add_to_vector_store, search_vector_store
import time

def test_rag():
    print("--- ADDING LORE ---")
    test_lore = [
        "The great mammoth was spotted near the frozen lake yesterday.",
        "The tribe chief is named Grog, son of Grok.",
        "The Oracle comes from the year 3025.",
        "Fire is the gift of the lightning spirit."
    ]
    
    for lore in test_lore:
        print(f"Carving: {lore}")
        add_to_vector_store(lore, {"test": True})
    
    print("\n--- SUMMARIZATION TEST ---")
    from app.agent import summarize_ancient_lore
    summary_result = summarize_ancient_lore()
    print(f"Summary Result: {summary_result}")
    
    print("\n--- FINAL SEMANTIC SEARCH (Testing Summary) ---")
    query = "Summarize the history"
    results = search_vector_store(query, k=1)
    if results:
        print(f"Result: {results[0]['document']} (Distance: {results[0]['distance']:.4f})")

if __name__ == "__main__":
    test_rag()
