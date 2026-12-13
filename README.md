# LangGraph Course by HERE AND NOW AI

Free code for the video course: LangGraph, explained simply, then used in a real project. MIT license.

- [Video 1 of 2: the ten concepts](01-ten-concepts/): one tiny program per concept, with a comment on every line
- [Video 2 of 2: the travel desk](02-travel-desk/): Caramel AI, a multi-agent project that uses all ten concepts, with a chat page and tests

## Run it (Mac, Linux, Windows)

You need [Git](https://git-scm.com/downloads), [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Ollama](https://ollama.com/download).

```sh
git clone https://github.com/hereandnowai/langgraph-course
cd langgraph-course/01-ten-concepts
uv sync
ollama pull qwen3.5:4b
uv run 01_graph.py
```

`04_agent_loop.py` uses the local model. The files run one by one, in number order.

YouTube: https://www.youtube.com/@hereandnow_ai · Website: https://www.hereandnowai.com
