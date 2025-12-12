from typing import Callable, Dict, Any

class ToolRegistry:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ToolRegistry, cls).__new__(cls)
            cls._instance.tools = {}
        return cls._instance

    def register(self, name: str = None):
        """Decorator to register a function as a tool."""
        def decorator(func: Callable):
            tool_name = name or func.__name__
            self.tools[tool_name] = func
            return func
        return decorator

    def get_tool(self, name: str) -> Callable:
        return self.tools.get(name)

    def list_tools(self) -> Dict[str, str]:
        return {name: func.__doc__ or "No description" for name, func in self.tools.items()}

# Global instance
registry = ToolRegistry()
