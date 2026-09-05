import sys
import os
import traceback

backend_path = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, backend_path)

print("Starting diagnostics...", flush=True)

try:
    print("Importing app.main...", flush=True)
    from app.main import app
    print("Import successful!", flush=True)
    
    print("Calling startup events manually...", flush=True)
    import asyncio
    
    # App has on_startup list
    startup_handlers = app.router.on_startup
    print(f"Found {len(startup_handlers)} startup handlers.", flush=True)
    for handler in startup_handlers:
        print(f"Running startup handler {handler.__name__ if hasattr(handler, '__name__') else str(handler)}...", flush=True)
        if asyncio.iscoroutinefunction(handler):
            asyncio.run(handler())
        else:
            handler()
        print("Startup handler completed successfully.", flush=True)
        
    print("Diagnostics completed: NO ERRORS FOUND!", flush=True)
except Exception as e:
    print("DIAGNOSTICS FAILED with exception:", flush=True)
    traceback.print_exc()
    sys.exit(1)
