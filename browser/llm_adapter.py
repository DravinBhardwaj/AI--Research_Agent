from typing import Any
from langchain_core.messages import AIMessage

# Monkey-patch LangChain's AIMessage to support the .usage attribute expected by browser-use
AIMessage.usage = property(lambda self: None)


class BrowserUseLLMAdapter:
    """
    Compatibility adapter for Browser Use.

    Browser Use sets dynamic attributes (e.g. wrapping ainvoke) that
    Pydantic chat model objects may reject. This wrapper exposes a fully
    mutable plain-Python object while delegating actual LLM calls to the
    underlying model.

    Key fixes:
    - Exposes `provider` attribute (required by browser-use Agent.__init__)
    - Allows arbitrary setattr (browser-use monkey-patches ainvoke for
      token tracking via its TokenCostService)
    - Proxies all other attribute access to the underlying LLM
    """

    def __init__(self, llm: Any, provider: str, model: str):
        # Store in object __dict__ directly to avoid any __setattr__ issues
        self.__dict__["_llm"] = llm
        self.__dict__["provider"] = provider
        self.__dict__["model"] = model
        self.__dict__["model_name"] = model

    def invoke(self, *args: Any, **kwargs: Any) -> Any:
        new_args = list(args)
        if len(new_args) > 0:
            new_args[0] = self._convert_messages(new_args[0])
        if len(new_args) > 1:
            second_arg = new_args[1]
            is_pydantic = False
            try:
                from pydantic import BaseModel
                if isinstance(second_arg, type) and issubclass(second_arg, BaseModel):
                    is_pydantic = True
            except Exception:
                pass
            is_schema = hasattr(second_arg, 'model_json_schema') or hasattr(second_arg, 'schema') or is_pydantic
            is_config = isinstance(second_arg, dict) and any(k in second_arg for k in ['tags', 'metadata', 'callbacks', 'run_name', 'recursion_limit'])
            if is_schema and not is_config:
                new_args.pop(1)
        kwargs.pop("session_id", None)
        return self._llm.invoke(*new_args, **kwargs)

    async def ainvoke(self, *args: Any, **kwargs: Any) -> Any:
        new_args = list(args)
        if len(new_args) > 0:
            new_args[0] = self._convert_messages(new_args[0])
        if len(new_args) > 1:
            second_arg = new_args[1]
            is_pydantic = False
            try:
                from pydantic import BaseModel
                if isinstance(second_arg, type) and issubclass(second_arg, BaseModel):
                    is_pydantic = True
            except Exception:
                pass
            is_schema = hasattr(second_arg, 'model_json_schema') or hasattr(second_arg, 'schema') or is_pydantic
            is_config = isinstance(second_arg, dict) and any(k in second_arg for k in ['tags', 'metadata', 'callbacks', 'run_name', 'recursion_limit'])
            if is_schema and not is_config:
                new_args.pop(1)
        kwargs.pop("session_id", None)
        return await self._llm.ainvoke(*new_args, **kwargs)

    def _convert_messages(self, messages: Any) -> Any:
        if not isinstance(messages, list):
            return messages
        from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, BaseMessage
        converted = []
        for msg in messages:
            if isinstance(msg, BaseMessage):
                converted.append(msg)
                continue
            class_name = msg.__class__.__name__
            content = getattr(msg, 'content', '')
            if isinstance(content, list):
                text_parts = []
                for part in content:
                    if hasattr(part, 'text'):
                        text_parts.append(part.text)
                    elif isinstance(part, dict) and 'text' in part:
                        text_parts.append(part['text'])
                    elif isinstance(part, str):
                        text_parts.append(part)
                content = "\n".join(text_parts)
            if class_name == 'SystemMessage':
                converted.append(SystemMessage(content=content))
            elif class_name == 'HumanMessage':
                converted.append(HumanMessage(content=content))
            elif class_name == 'AIMessage':
                tool_calls = getattr(msg, 'tool_calls', [])
                converted.append(AIMessage(content=content, tool_calls=tool_calls))
            else:
                role = getattr(msg, 'role', None)
                if role == 'system':
                    converted.append(SystemMessage(content=content))
                elif role == 'user':
                    converted.append(HumanMessage(content=content))
                elif role == 'assistant':
                    tool_calls = getattr(msg, 'tool_calls', [])
                    converted.append(AIMessage(content=content, tool_calls=tool_calls))
                else:
                    converted.append(msg)
        return converted

    def bind_tools(self, *args: Any, **kwargs: Any) -> Any:
        """Proxy bind_tools to the underlying LLM (used by browser-use)."""
        bound = self._llm.bind_tools(*args, **kwargs)
        # Wrap the bound model too so browser-use can monkey-patch it
        wrapper = BrowserUseLLMAdapter(
            llm=bound,
            provider=self.provider,
            model=self.model,
        )
        return wrapper

    def with_structured_output(self, *args: Any, **kwargs: Any) -> Any:
        """Proxy with_structured_output to the underlying LLM."""
        return self._llm.with_structured_output(*args, **kwargs)

    def __setattr__(self, name: str, value: Any) -> None:
        """Allow browser-use to set arbitrary attributes (e.g. ainvoke wrapper)."""
        self.__dict__[name] = value

    def __getattr__(self, name: str) -> Any:
        """Proxy unknown attributes to the underlying LLM."""
        # __getattr__ is only called when normal lookup fails
        return getattr(self.__dict__["_llm"], name)
