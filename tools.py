"""The tools the chatbot may call. They return group totals only: never a row, never a person."""
import json
import calc

TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "get_kpis",
        "description": "The five HR KPIs (resignations, turnover rate, retention rate, average tenure, early leavers) plus headcounts and leavers for one month, or for the year to date up to that month.",
        "parameters": {"type": "object", "properties": {
            "month": {"type": "string", "description": "Month like 'Nov 2026'."},
            "period": {"type": "string", "enum": ["month", "year_to_date"], "description": "month = that month only. year_to_date = 1 Jan to the end of that month."},
            "department": {"type": "string", "description": "Department name or All."},
            "grade": {"type": "string", "description": "Grade or All."},
            "location": {"type": "string", "description": "Location or All."}},
            "required": ["month"]}}},
    {"type": "function", "function": {
        "name": "get_leavers_by_month",
        "description": "Number of leavers in each month of 2026, optionally for one department, grade or location.",
        "parameters": {"type": "object", "properties": {
            "department": {"type": "string"}, "grade": {"type": "string"}, "location": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "get_leavers_by_department",
        "description": "Number of leavers per department, year to date up to the given month.",
        "parameters": {"type": "object", "properties": {
            "month": {"type": "string", "description": "Last month to include, like 'Nov 2026'."},
            "grade": {"type": "string"}, "location": {"type": "string"}}, "required": ["month"]}}},
    {"type": "function", "function": {
        "name": "get_leavers_by_type",
        "description": "Number of leavers by Leaving Type (Resignation, Termination, End of Contract, Not recorded), year to date up to the given month.",
        "parameters": {"type": "object", "properties": {
            "month": {"type": "string"}, "department": {"type": "string"}, "grade": {"type": "string"}, "location": {"type": "string"}}, "required": ["month"]}}},
    {"type": "function", "function": {
        "name": "get_definitions",
        "description": "How each KPI is defined. Use it when asked what a KPI means or how it is worked out.",
        "parameters": {"type": "object", "properties": {}}}},
]


def run_tool(df, name, args):
    try:
        if name == "get_kpis":
            s, e = calc.month_bounds(args["month"])
            if args.get("period") == "year_to_date":
                s = s.replace(month=1)
            out = calc.kpis(df, s, e, args.get("department"), args.get("grade"), args.get("location"))
            out["period"] = f"{s:%d %b %Y} to {e:%d %b %Y}"
            return json.dumps(out)
        if name == "get_leavers_by_month":
            return json.dumps(calc.leavers_by_month(df, 2026, args.get("department"), args.get("grade"), args.get("location")))
        if name == "get_leavers_by_department":
            s, e = calc.month_bounds(args["month"]); s = s.replace(month=1)
            return json.dumps(calc.leavers_by_department(df, s, e, args.get("grade"), args.get("location")))
        if name == "get_leavers_by_type":
            s, e = calc.month_bounds(args["month"]); s = s.replace(month=1)
            return json.dumps(calc.leavers_by_type(df, s, e, args.get("department"), args.get("grade"), args.get("location")))
        if name == "get_definitions":
            return json.dumps(calc.DEFINITIONS)
        return json.dumps({"error": f"Unknown tool {name}"})
    except Exception as ex:  # tell the model what went wrong instead of crashing
        return json.dumps({"error": str(ex)})
