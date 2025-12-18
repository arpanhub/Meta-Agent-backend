try:
    from google.adk.runners import InMemoryRunner
    from google.adk.agents import Agent
    
    print("Creating runner...")
    # Need a mock agent
    class MockAgent(Agent):
        def __init__(self):
            pass
            
    runner = InMemoryRunner(agent=MockAgent(), app_name="test_app")
    
    print("\n[RUNNER ATTRIBUTES]")
    for attr in dir(runner):
        if not attr.startswith("_"):
            print(f" - {attr}")
            
    if hasattr(runner, "session_service"):
        print("\n[SESSION_SERVICE ATTRIBUTES]")
        for attr in dir(runner.session_service):
            if not attr.startswith("_"):
                print(f" - {attr}")
    
except Exception as e:
    print(f"Error: {e}")
