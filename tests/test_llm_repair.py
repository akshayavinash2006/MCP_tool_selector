"""Repair of tool calls that the provider rejected as malformed (real Groq/Qwen failures)."""

from agents.llm import repair_tool_calls
from registry.core import META_TOOLS

LOADED = {"type": "function", "function": {"name": "utility__convert_currency", "parameters": {
    "type": "object", "properties": {"amount": {"type": "number"}, "from_currency": {"type": "string"}, "to_currency": {"type": "string"}},
    "required": ["amount", "from_currency", "to_currency"]}}}
TOOLS = list(META_TOOLS) + [LOADED]


def one(text):
    calls = repair_tool_calls(text, TOOLS)
    assert calls and len(calls) == 1
    return calls[0].name, calls[0].arguments


def test_space_inside_parameter_tag():
    text = '<tool_call>\n<function=load_tool>\n< parameter name="name">tasks__get_tasks_due</parameter>\n</function>\n</tool_call>'
    assert one(text) == ("load_tool", {"name": "tasks__get_tasks_due"})


def test_wrong_function_suffix():
    text = ("<tool_call>\n<function=search_function>\n<parameter=query>\nfind professor office hours / doubt clearing session schedule\n"
            "</parameter>\n</function>\n</tool_call>")
    assert one(text) == ("search_tools", {"query": "find professor office hours / doubt clearing session schedule"})


def test_json_blob_in_parameters_tag():
    text = ('<tool_call>\n<function=search_tools>\n<parameters>\n{"query": "search user\'s notes or documents for content about a topic"}\n'
            "</parameter>\n</function>\n</tool_call>")
    assert one(text) == ("search_tools", {"query": "search user's notes or documents for content about a topic"})


def test_wrong_function_and_parameter_name():
    text = "<tool_call>\n<function=load_function>\n<parameter=tool>\nutility__convert_currency\n</parameter>\n</function>\n</tool_call>"
    assert one(text) == ("load_tool", {"name": "utility__convert_currency"})


def test_typed_parameters_are_coerced():
    text = ("<tool_call><function=utility__convert_currency><parameter=amount>50</parameter>"
            "<parameter=from_currency>USD</parameter><parameter=to_currency>INR</parameter></function></tool_call>")
    assert one(text) == ("utility__convert_currency", {"amount": 50, "from_currency": "USD", "to_currency": "INR"})


def test_value_without_parameter_name():
    text = '<tool_call>\n<function=load_tool>\n< parameter="utility__get_current_weather">\n</function>\n</tool_call>'
    assert one(text) == ("load_tool", {"name": "utility__get_current_weather"})
    text = '<tool_call>\n<function=load_tool>\n<Cat name="utility__get_current_weather\n</parameter>\n</function>\n</tool_call>'
    assert one(text) == ("load_tool", {"name": "utility__get_current_weather"})


def test_mangled_meta_tool_names():
    text = "<function=loadTT>\n<parameter=name>\nnotes__search_notes\n</parameter>\n</function>"
    assert one(text) == ("load_tool", {"name": "notes__search_notes"})
    text = "<function=searchductory>\n<parameter=query>\nnotes about TCP\n</parameter>\n</function>"
    assert one(text) == ("search_tools", {"query": "notes about TCP"})


def test_unrecoverable_output_is_not_guessed():
    # name resolves to load_tool but the required argument is gone: keep the original error
    assert repair_tool_calls("<tool_call>\n<function=load Kurd>\n<", TOOLS) is None
    # nothing that looks like a call
    assert repair_tool_calls("I think I should search for tools.", TOOLS) is None
    # no unique match among the offered tools
    assert repair_tool_calls("<function=delete_everything><parameter=x>1</parameter></function>", TOOLS) is None
    # unknown name with no usable arguments
    assert repair_tool_calls("<tool_call>\n<function=note none>\n</function>\n</tool_call>", TOOLS) is None
