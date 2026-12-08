"""Chat loop with Groq. The model chooses a tool, we run it on the sheet, the model explains the result."""
import json, os
import tools

MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
SYSTEM = """You are an HR Operations assistant for Wateen Telecom. You answer questions about the employee data in the sheet.
Rules:
1. Get every number from the tools. Never work out or guess a number yourself.
2. If the tools cannot answer, write Not specified. Do not make something up.
3. Report group figures only. If asked about a named person or for a list of people, say you only report group figures.
4. The data does not say why people left. Never guess a reason or a cause. You may say what the numbers show and suggest HR looks further.
5. Say which period and which filters (department, grade, location) the numbers cover.
6. Use plain words and short answers. The data is synthetic training data. Today's reporting period ends 30 Nov 2026."""


def ask(client, df, history, question, max_rounds=5):
    """history is a list of earlier {role, content} messages. Returns (answer, tool_calls_made)."""
    messages = [{"role": "system", "content": SYSTEM}] + history + [{"role": "user", "content": question}]
    used = []
    for _ in range(max_rounds):
        resp = client.chat.completions.create(model=MODEL, messages=messages, tools=tools.TOOL_SPECS, tool_choice="auto", temperature=0)
        msg = resp.choices[0].message
        if not msg.tool_calls:
            return msg.content or "", used
        messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": [
            {"id": t.id, "type": "function", "function": {"name": t.function.name, "arguments": t.function.arguments}} for t in msg.tool_calls]})
        for t in msg.tool_calls:
            args = json.loads(t.function.arguments or "{}")
            result = tools.run_tool(df, t.function.name, args)
            used.append({"tool": t.function.name, "args": args, "result": json.loads(result)})
            messages.append({"role": "tool", "tool_call_id": t.id, "content": result})
    return "I could not finish that. Please try a simpler question.", used


SUMMARY_PROMPT = ("Write the monthly people summary for {month}, all departments, for HR leadership. "
    "Compare {month} with {prev}. Use get_kpis for both months and for the year to date, and get_leavers_by_month and get_leavers_by_type. "
    "Format: 'What changed' with 3 bullets, then 'What needs attention' with 2 or 3 bullets. Under 150 words. Do not guess why people left.")
