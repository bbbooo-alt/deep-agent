from deepagents import create_deep_agent
import langsmith, deepagents
print("deepagents import OK")
print("langsmith", langsmith.__version__ if hasattr(langsmith, "__version__") else "installed")
print("create_deep_agent", callable(create_deep_agent))