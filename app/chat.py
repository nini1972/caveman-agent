import sys
import os
import io

# Fix for Windows terminal encoding issues
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Add the current directory and the parent directory to sys.path
# to ensure imports work correctly regardless of how the script is called.
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.agent import oracle
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.genai import types

def main():
    print("="*50)
    print("THE CAVE ORACLE IS AWAKE")
    print("Type 'exit' to return to the tribe.")
    print("="*50)
    
    # Initialize the session service and runner
    session_service = InMemorySessionService()
    runner = Runner(agent=oracle, session_service=session_service, app_name="caveman_app")
    
    # Create a session
    user_id = "tribe_member"
    session = session_service.create_session_sync(user_id=user_id, app_name="caveman_app")
    
    while True:
        try:
            user_input = input("\nYou: ").strip()
            if not user_input:
                continue
            if user_input.lower() in ["exit", "quit", "bye"]:
                print("\nOracle: Until our paths cross again in the mists of time...")
                break
                
            print("\nOracle: ", end="", flush=True)
            
            # Wrap input in types.Content
            message = types.Content(
                role="user", 
                parts=[types.Part.from_text(text=user_input)]
            )
            
            # Run the agent through the ADK runner
            events = runner.run(
                new_message=message,
                user_id=user_id,
                session_id=session.id,
                run_config=RunConfig(streaming_mode=StreamingMode.NONE)
            )
            
            # Aggregate response text
            full_response = ""
            for event in events:
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if part.text:
                            full_response += part.text
            
            print(full_response)
            
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"\n[Error]: The spirits are restless. {e}")

if __name__ == "__main__":
    main()
