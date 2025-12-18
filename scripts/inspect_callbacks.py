try:
    from google.adk.agents import Agent
    import inspect
    
    print("Inspecting Agent.__init__ signature:")
    sig = inspect.signature(Agent.__init__)
    
    callbacks = []
    for name, param in sig.parameters.items():
        if "callback" in name:
            callbacks.append(name)
            
    if callbacks:
        print("Found callbacks:")
        for cb in callbacks:
            print(f" - {cb}")
    else:
        print("No parameters with 'callback' in name found. Printing all params:")
        for name in sig.parameters:
            print(f" - {name}")

except Exception as e:
    print(f"Error: {e}")
