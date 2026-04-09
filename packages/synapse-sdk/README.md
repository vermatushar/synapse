# Synapse

Unified agent runtime and monitoring platform.

## Install

```bash
pip install "synapse-agents[all]"
```

## Quick Start

```python
from synapse import Agent, tool

@tool
def get_weather(location: str) -> str:
    """Get current weather for a location."""
    return f"Sunny, 72F in {location}"

agent = Agent(
    name="assistant",
    tools=[get_weather],
)

result = await agent.run("What's the weather in San Francisco?")
print(result.output)
```
